"""
图谱引擎 — 四层超图（8节点 + 7关系）。

标签体系：菜品、标签、制作流程、阶段、抽象步骤流程、抽象步骤、步骤、状态
关系体系：拥有流程、标签、包含、下一阶段、拥有抽象步骤、输入、输出、下一步
"""
import json
import re
from pathlib import Path

from neo4j import GraphDatabase
from credentials import load_config, save_neo4j_config
from neo4j.graph import Node, Path as GraphPath, Relationship


def _jsonable(value):
    if isinstance(value, Node):
        return {
            "element_id": value.element_id,
            "labels": sorted(value.labels),
            "properties": dict(value),
        }
    if isinstance(value, Relationship):
        return {
            "element_id": value.element_id,
            "type": value.type,
            "start_node": value.start_node.element_id,
            "end_node": value.end_node.element_id,
            "properties": dict(value),
        }
    if isinstance(value, GraphPath):
        return {
            "nodes": [_jsonable(node) for node in value.nodes],
            "relationships": [_jsonable(rel) for rel in value.relationships],
        }
    if isinstance(value, list):
        return [_jsonable(item) for item in value]
    if isinstance(value, tuple):
        return [_jsonable(item) for item in value]
    if isinstance(value, dict):
        return {key: _jsonable(item) for key, item in value.items()}
    return value


def _normalize_neo4j_uri(uri: str) -> str:
    # Windows 上 localhost 可能先走 IPv6 ::1，再回退 IPv4，导致每次连接多等数秒。
    return re.sub(r"://localhost(?=[:/]|$)", "://127.0.0.1", uri or "", flags=re.IGNORECASE)


class Neo4jStore:
    def __init__(self, uri: str, user: str, password: str, database: str = ""):
        self.driver = GraphDatabase.driver(
            _normalize_neo4j_uri(uri),
            auth=(user, password),
            connection_timeout=5,
            max_connection_lifetime=300,
        )
        self.database = database

    def close(self):
        self.driver.close()

    def run(self, cypher: str, params: dict | None = None) -> list[dict]:
        session_kwargs = {"database": self.database} if self.database else {}
        with self.driver.session(**session_kwargs) as s:
            return [{key: _jsonable(value) for key, value in dict(r).items()} for r in s.run(cypher, params or {})]

    def ensure_constraints(self):
        for label in ("菜品", "标签", "制作流程", "阶段", "抽象步骤流程", "抽象步骤", "步骤", "状态"):
            try:
                self.run(f"CREATE CONSTRAINT IF NOT EXISTS FOR (n:{label}) REQUIRE n.id IS UNIQUE")
            except Exception:
                pass

    def stats(self) -> dict[str, int]:
        out = {}
        for lb in ("菜品", "标签", "制作流程", "阶段", "抽象步骤流程", "抽象步骤", "步骤", "状态"):
            rows = self.run(f"MATCH (n:{lb}) RETURN count(n) AS c")
            out[lb] = rows[0]["c"] if rows else 0
        return out

    def clear_all(self):
        self.run("MATCH (n) DETACH DELETE n")

    # ── L0: 菜品管理 ────────────────────────────────────────

    def create_dish(self, dish_id: str, name: str) -> dict:
        self.run("MERGE (d:菜品 {id: $id}) SET d.name = $name", {"id": dish_id, "name": name})
        proc_id = f"proc_{dish_id}"
        self.run("""
            MERGE (d:菜品 {id: $did})
            MERGE (p:制作流程 {id: $pid})
            SET p.name = $pname
            MERGE (d)-[:拥有流程]->(p)
        """, {"did": dish_id, "pid": proc_id, "pname": f"{name}标准制作流程"})
        return {"dish_id": dish_id, "process_id": proc_id}

    def dish_graph_counts(self, dish_id: str) -> dict:
        rows = self.run("""
            MATCH (d:菜品 {id: $id})
            OPTIONAL MATCH (d)-[r1:拥有流程]->(p:制作流程)
            OPTIONAL MATCH (p)-[r2:包含]->(stg:阶段)
            OPTIONAL MATCH (stg)-[r3:拥有抽象步骤]->(tf:抽象步骤流程)
            OPTIONAL MATCH (tf)-[r4:包含]->(tr:抽象步骤)
            OPTIONAL MATCH (tr)-[r5:包含]->(st:步骤)
            OPTIONAL MATCH (st)-[r6:输入|输出]->(s:状态)
            WITH collect(DISTINCT d) + collect(DISTINCT p) + collect(DISTINCT stg) +
                 collect(DISTINCT tf) + collect(DISTINCT tr) + collect(DISTINCT st) +
                 collect(DISTINCT s) AS nodes,
                 collect(DISTINCT r1) + collect(DISTINCT r2) + collect(DISTINCT r3) +
                 collect(DISTINCT r4) + collect(DISTINCT r5) + collect(DISTINCT r6) AS rels
            RETURN size(nodes) AS nodes, size(rels) AS relationships
        """, {"id": dish_id})
        if not rows:
            return {"nodes": 0, "relationships": 0}
        return {
            "nodes": rows[0].get("nodes", 0) or 0,
            "relationships": rows[0].get("relationships", 0) or 0,
        }

    def delete_dish(self, dish_id: str) -> dict:
        before = self.dish_graph_counts(dish_id)
        if before["nodes"] == 0:
            return {"status": "not_found", "dish_id": dish_id, "deleted_nodes": 0, "deleted_relationships": 0}
        self.run("""
            MATCH (d:菜品 {id: $id})
            OPTIONAL MATCH (d)-[:拥有流程]->(p:制作流程)
            OPTIONAL MATCH (p)-[:包含]->(stg:阶段)
            OPTIONAL MATCH (stg)-[:拥有抽象步骤]->(tf:抽象步骤流程)
            OPTIONAL MATCH (tf)-[:包含]->(tr:抽象步骤)
            OPTIONAL MATCH (tr)-[:包含]->(st:步骤)
            OPTIONAL MATCH (st)-[:输入|:输出]->(s:状态)
            DETACH DELETE d, p, stg, tf, tr, st, s
        """, {"id": dish_id})
        return {
            "status": "ok",
            "dish_id": dish_id,
            "deleted_nodes": before["nodes"],
            "deleted_relationships": before["relationships"],
        }

    def list_dishes(self) -> list[dict]:
        return self.run("""
            MATCH (d:菜品)
            OPTIONAL MATCH (d)-[:标签]->(t:标签)
            RETURN d.id AS id, d.name AS name,
                   collect({dimension: t.dimension, value: t.value}) AS tags
        """)

    def search_dishes(self, query: str) -> list[dict]:
        return self.run("""
            MATCH (d:菜品)
            WHERE d.name CONTAINS $q OR d.id CONTAINS $q
            RETURN DISTINCT d.id AS id, d.name AS name LIMIT 20
        """, {"q": query})

    def dish_exists(self, dish_id: str) -> bool:
        rows = self.run("MATCH (d:菜品 {id: $id}) RETURN count(d) AS c", {"id": dish_id})
        return rows[0]["c"] > 0 if rows else False

    # ── L1: 标签 ────────────────────────────────────────────

    def read_tags(self, dish_id: str) -> list[dict]:
        return self.run("""
            MATCH (d:菜品 {id: $id})-[r:标签]->(t:标签)
            RETURN t.id AS id, t.dimension AS dimension, t.value AS value
        """, {"id": dish_id})

    def write_tags(self, dish_id: str, tags: list[dict]):
        """tags: [{dimension, value}, ...]"""
        for t in tags:
            dim = t.get("dimension", "")
            val = t.get("value", "")
            if not dim or not val:
                continue
            tid = f"tag_{dim}_{val}"
            self.run("""
                MATCH (d:菜品 {id: $did})
                MERGE (t:标签 {id: $tid})
                SET t.dimension = $dim, t.value = $val
                MERGE (d)-[:标签]->(t)
            """, {"did": dish_id, "tid": tid, "dim": dim, "val": val})

    # ── L2: 阶段（四阶段） ──────────────────────────────────

    def read_phases(self, dish_id: str) -> list[dict]:
        return self.run("""
            MATCH (d:菜品 {id: $id})-[:拥有流程]->(p:制作流程)-[:包含]->(stg:阶段)
            RETURN stg.id AS id, stg.name AS name, stg.ord AS ord, stg.description AS description
            ORDER BY stg.ord
        """, {"id": dish_id})

    def write_phases(self, dish_id: str, phases: list[dict]):
        """phases: [{name, ord, description}, ...]"""
        proc_id = f"proc_{dish_id}"
        prev_id = None
        for ph in phases:
            sid = f"stage_{ph.get('ord', 0):02d}_{dish_id}"
            self.run("""
                MERGE (stg:阶段 {id: $sid})
                SET stg.name = $name, stg.ord = $ord, stg.description = $desc
                WITH stg
                MATCH (p:制作流程 {id: $pid})
                MERGE (p)-[:包含]->(stg)
            """, {"sid": sid, "name": ph.get("name", ""), "ord": ph.get("ord", 0),
                  "desc": ph.get("description", ""), "pid": proc_id})
            # 阶段链
            if prev_id:
                self.run("""
                    MATCH (a:阶段 {id: $a}), (b:阶段 {id: $b})
                    MERGE (a)-[:下一阶段]->(b)
                """, {"a": prev_id, "b": sid})
            # 创建 抽象步骤流程 桥接节点
            tfid = f"tf_{sid}_{dish_id}"
            self.run("""
                MATCH (stg:阶段 {id: $sid})
                MERGE (tf:抽象步骤流程 {id: $tfid})
                SET tf.name = $tfname
                MERGE (stg)-[:拥有抽象步骤]->(tf)
            """, {"sid": sid, "tfid": tfid, "tfname": f"{ph.get('name', '')}抽象步骤流程"})
            prev_id = sid

    # ── L3: 抽象步骤 ────────────────────────────────────────

    def read_abstracts(self, dish_id: str) -> list[dict]:
        return self.run("""
            MATCH (d:菜品 {id: $id})-[:拥有流程]->(p:制作流程)-[:包含]->(stg:阶段)
                  -[:拥有抽象步骤]->(tf:抽象步骤流程)-[:包含]->(tr:抽象步骤)
            RETURN stg.name AS phase, stg.ord AS ord, tr.id AS id, tr.name AS name
            ORDER BY stg.ord
        """, {"id": dish_id})

    def write_abstracts(self, dish_id: str, phase_ord: int, abstracts: list[dict]):
        """abstracts: [{name}, ...]"""
        sid = f"stage_{phase_ord:02d}_{dish_id}"
        tfid = f"tf_{sid}_{dish_id}"
        for i, ab in enumerate(abstracts):
            trid = f"tr_{sid}_{i:02d}"
            self.run("""
                MATCH (tf:抽象步骤流程 {id: $tfid})
                MERGE (tr:抽象步骤 {id: $trid})
                SET tr.name = $name
                MERGE (tf)-[:包含]->(tr)
            """, {"tfid": tfid, "trid": trid, "name": ab.get("name", "")})

    # ── L4: 步骤 + 状态链 ──────────────────────────────────

    def read_steps(self, dish_id: str) -> list[dict]:
        return self.run("""
            MATCH (d:菜品 {id: $id})-[:拥有流程]->(p:制作流程)-[:包含]->(stg:阶段)
                  -[:拥有抽象步骤]->(tf:抽象步骤流程)-[:包含]->(tr:抽象步骤)
                  -[:包含]->(st:步骤)
            OPTIONAL MATCH (st)-[:输入]->(si:状态)
            OPTIONAL MATCH (st)-[:输出]->(so:状态)
            RETURN stg.name AS phase, stg.ord AS ord, tr.name AS abstract, tr.id AS trid,
                   st.id AS step_id, st.name AS step_name, st.actions AS actions, st.times AS times,
                   si.id AS input_id, si.name AS input_name, so.id AS output_id, so.name AS output_name
            ORDER BY stg.ord, tr.id, st.id
        """, {"id": dish_id})

    def write_steps(self, dish_id: str, abstract_id: str, steps: list[dict]):
        """steps: [{step_id, name, actions, times, depends_on, input_state: {name, category, source, produced_in}, output_state: {...}}, ...]"""
        # 第一遍：创建所有步骤节点和状态节点
        step_id_map = {}  # step_id字符串 -> 实际生成的节点ID

        for i, st in enumerate(steps):
            user_step_id = st.get("step_id", f"s{i:02d}")  # AI提供的step_id
            actual_step_id = f"{abstract_id}_{user_step_id}"  # 实际节点ID
            step_id_map[user_step_id] = actual_step_id

            inp = st.get("input_state", {})
            out = st.get("output_state", {})

            # 状态节点
            for sinfo, prefix in [(inp, "in"), (out, "out")]:
                if sinfo:
                    sid = sinfo.get("id", f"{actual_step_id}_{prefix}")
                    self.run("""
                        MERGE (s:状态 {id: $sid})
                        SET s.name = $name, s.category = $cat, s.source = $src, s.produced_in = $prod
                    """, {"sid": sid, "name": sinfo.get("name", ""),
                          "cat": sinfo.get("category", "ingredient"),
                          "src": sinfo.get("source", ""),
                          "prod": sinfo.get("produced_in", "")})

            # 步骤节点（不依赖状态是否存在，先保证节点和包含关系落地）
            self.run("""
                MATCH (tr:抽象步骤 {id: $trid})
                MERGE (st:步骤 {id: $stid})
                SET st.name = $name, st.actions = $actions, st.times = $times
                MERGE (tr)-[:包含]->(st)
            """, {"trid": abstract_id, "stid": actual_step_id,
                  "name": st.get("name", ""), "actions": st.get("actions", []),
                  "times": st.get("times", [])})

            # 输入/输出关系分别独立写入，避免一个缺失连带另一个也丢失
            if inp:
                self.run("""
                    MATCH (st:步骤 {id: $stid}), (si:状态 {id: $iid})
                    MERGE (st)-[:输入]->(si)
                """, {"stid": actual_step_id, "iid": inp.get("id", f"{actual_step_id}_in")})
            if out:
                self.run("""
                    MATCH (st:步骤 {id: $stid}), (so:状态 {id: $oid})
                    MERGE (st)-[:输出]->(so)
                """, {"stid": actual_step_id, "oid": out.get("id", f"{actual_step_id}_out")})

        # 第二遍：根据depends_on建立顺序边
        for st in steps:
            user_step_id = st.get("step_id", "")
            depends_on = st.get("depends_on", [])  # 依赖的step_id列表

            if not depends_on or not user_step_id:
                continue

            current_id = step_id_map.get(user_step_id)
            if not current_id:
                continue

            for dep_id in depends_on:
                prev_id = step_id_map.get(dep_id)
                if prev_id:
                    self.run("""
                        MATCH (a:步骤 {id: $a}), (b:步骤 {id: $b})
                        MERGE (a)-[:下一步]->(b)
                    """, {"a": prev_id, "b": current_id})

    # ── 查询方法 ─────────────────────────────────────────────

    def get_dish_graph(self, dish_id: str) -> dict:
        nodes, edges = [], []
        dish_rows = self.run("MATCH (d:菜品 {id: $id}) RETURN d.id AS id, d.name AS name", {"id": dish_id})
        if not dish_rows:
            return {"error": f"菜品 {dish_id} 不存在"}

        # 直接使用查询返回的字段
        d = dish_rows[0]
        nodes.append({"id": d["id"], "label": d.get("name", d["id"]), "group": "菜品"})

        # 标签
        for row in self.read_tags(dish_id):
            nodes.append({"id": row["id"], "label": f"{row['dimension']}:{row['value']}", "group": "标签"})
            edges.append({"source": dish_id, "target": row["id"], "relation": "标签"})

        # 流程 → 阶段
        proc_id = f"proc_{dish_id}"
        nodes.append({"id": proc_id, "label": "制作流程", "group": "制作流程"})
        edges.append({"source": dish_id, "target": proc_id, "relation": "拥有流程"})

        for ph in self.read_phases(dish_id):
            nodes.append({"id": ph["id"], "label": ph["name"], "group": "阶段"})
            edges.append({"source": proc_id, "target": ph["id"], "relation": "包含"})

            tfid = f"tf_{ph['id']}_{dish_id}"
            nodes.append({"id": tfid, "label": f"{ph['name']}抽象步骤流程", "group": "抽象步骤流程"})
            edges.append({"source": ph["id"], "target": tfid, "relation": "拥有抽象步骤"})

            # 抽象步骤
            for ab in self.run("""
                MATCH (tf:抽象步骤流程 {id: $tfid})-[:包含]->(tr:抽象步骤)
                RETURN tr.id AS id, tr.name AS name
            """, {"tfid": tfid}):
                nodes.append({"id": ab["id"], "label": ab["name"], "group": "抽象步骤"})
                edges.append({"source": tfid, "target": ab["id"], "relation": "包含"})

                # 步骤 + 状态
                for st_row in self.run("""
                    MATCH (tr:抽象步骤 {id: $trid})-[:包含]->(st:步骤)
                    OPTIONAL MATCH (st)-[:输入]->(si:状态)
                    OPTIONAL MATCH (st)-[:输出]->(so:状态)
                    RETURN st.id AS stid, st.name AS stname,
                           si.id AS iid, si.name AS iname, so.id AS oid, so.name AS oname
                """, {"trid": ab["id"]}):
                    nodes.append({"id": st_row["stid"], "label": st_row["stname"], "group": "步骤"})
                    edges.append({"source": ab["id"], "target": st_row["stid"], "relation": "包含"})
                    if st_row["iid"]:
                        nodes.append({"id": st_row["iid"], "label": st_row["iname"], "group": "状态"})
                        edges.append({"source": st_row["stid"], "target": st_row["iid"], "relation": "输入"})
                    if st_row["oid"]:
                        nodes.append({"id": st_row["oid"], "label": st_row["oname"], "group": "状态"})
                        edges.append({"source": st_row["stid"], "target": st_row["oid"], "relation": "输出"})

        # 查询步骤间的"下一步"边
        next_step_edges = self.run("""
            MATCH (d:菜品 {id: $did})-[:拥有流程]->(:制作流程)-[:包含]->(:阶段)
                  -[:拥有抽象步骤]->(:抽象步骤流程)-[:包含]->(:抽象步骤)
                  -[:包含]->(s1:步骤)-[:下一步]->(s2:步骤)
            RETURN s1.id AS source, s2.id AS target
        """, {"did": dish_id})

        for edge in next_step_edges:
            edges.append({"source": edge["source"], "target": edge["target"], "relation": "下一步"})

        # 去重节点
        seen = set()
        unique_nodes = []
        for n in nodes:
            if n["id"] not in seen:
                seen.add(n["id"])
                unique_nodes.append(n)

        return {"dish_id": dish_id, "nodes": unique_nodes, "edges": edges}

    def get_step_chain(self, dish_id: str) -> list[dict]:
        return self.run("""
            MATCH (d:菜品 {id: $id})-[:拥有流程]->(p:制作流程)-[:包含]->(stg:阶段)
                  -[:拥有抽象步骤]->(tf:抽象步骤流程)-[:包含]->(tr:抽象步骤)
                  -[:包含]->(st:步骤)
            OPTIONAL MATCH (st)-[:输入]->(si:状态)
            OPTIONAL MATCH (st)-[:输出]->(so:状态)
            RETURN stg.name AS phase, stg.ord AS ord, tr.name AS abstract,
                   st.id AS step_id, st.name AS step_name, st.actions AS actions, st.times AS times,
                   si.name AS input_state, so.name AS output_state
            ORDER BY stg.ord, tr.id, st.id
        """, {"id": dish_id})

    def find_similar_steps(self, keyword: str, limit: int = 20) -> list[dict]:
        return self.run("""
            MATCH (d:菜品)-[:拥有流程]->(p:制作流程)-[:包含]->(stg:阶段)
                  -[:拥有抽象步骤]->(tf:抽象步骤流程)-[:包含]->(tr:抽象步骤)
                  -[:包含]->(st:步骤)
            WHERE st.name CONTAINS $kw OR ANY(a IN st.actions WHERE a CONTAINS $kw)
            RETURN d.name AS dish, stg.name AS phase, tr.name AS abstract,
                   st.name AS step_name, st.actions AS actions
            LIMIT $lim
        """, {"kw": keyword, "lim": limit})

    def trace_ingredient(self, dish_id: str, ingredient: str) -> list[dict]:
        return self.run("""
            MATCH (d:菜品 {id: $did})-[:拥有流程]->(p:制作流程)-[:包含]->(stg:阶段)
                  -[:拥有抽象步骤]->(tf:抽象步骤流程)-[:包含]->(tr:抽象步骤)
                  -[:包含]->(st:步骤)
            OPTIONAL MATCH (st)-[:输入]->(si:状态)
            OPTIONAL MATCH (st)-[:输出]->(so:状态)
            WHERE si.name CONTAINS $ing OR so.name CONTAINS $ing
                  OR st.name CONTAINS $ing
            RETURN stg.name AS phase, st.name AS step_name,
                   si.name AS input_state, so.name AS output_state
            ORDER BY stg.ord
        """, {"did": dish_id, "ing": ingredient})

    def compare_dishes(self, id1: str, id2: str) -> dict:
        def dish_summary(did):
            return {
                "phases": self.read_phases(did),
                "steps": self.run("""
                    MATCH (d:菜品 {id: $did})-[:拥有流程]->(p:制作流程)-[:包含]->(stg:阶段)
                          -[:拥有抽象步骤]->(tf:抽象步骤流程)-[:包含]->(tr:抽象步骤)
                          -[:包含]->(st:步骤)
                    RETURN stg.name AS phase, tr.name AS abstract, st.name AS step_name,
                           st.actions AS actions
                    ORDER BY stg.ord
                """, {"did": did}),
            }
        return {id1: dish_summary(id1), id2: dish_summary(id2)}

    def query_cypher(self, cypher: str, params: dict | None = None) -> list[dict]:
        return self.run(cypher, params)


def get_store() -> Neo4jStore:
    cfg = load_config()
    neo = cfg["neo4j"]
    return Neo4jStore(neo["uri"], neo["user"], neo["password"], neo.get("database", ""))


def check_neo4j_connection(
    uri: str,
    user: str,
    password: str,
    database: str = "",
    timeout: float = 5.0,
) -> dict:
    if not uri or not user:
        return {"ok": False, "message": "缺少 uri 或 user"}

    driver = GraphDatabase.driver(
        uri,
        auth=(user, password),
        connection_timeout=timeout,
    )
    try:
        driver.verify_connectivity()
        session_kwargs = {"database": database} if database else {}
        with driver.session(**session_kwargs) as session:
            record = session.run("RETURN 1 AS ok").single()
        if not record or record.get("ok") != 1:
            return {"ok": False, "message": "连接已建立，但测试查询未返回预期结果"}
        return {
            "ok": True,
            "message": "图数据库检查已通过",
            "uri": uri,
            "database": database or "default",
        }
    except Exception as exc:
        return {
            "ok": False,
            "message": "图数据库检查未通过",
            "error": str(exc),
            "uri": uri,
            "database": database or "default",
        }
    finally:
        driver.close()


def switch_neo4j_connection(
    uri: str,
    user: str,
    password: str,
    database: str = "",
    timeout: float = 5.0,
) -> dict:
    result = check_neo4j_connection(uri, user, password, database, timeout)
    if not result.get("ok"):
        result["switched"] = False
        return result

    save_neo4j_config(uri, user, password, database)
    result["switched"] = True
    result["message"] = "图数据库已切换"
    return result
