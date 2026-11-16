"""
智能体核心 — Agentic Loop + 10工具（5层 × 读写各一）。

规则：调用 write_* 前必须先调用对应 read_*，否则工具拒绝执行并返回错误。
额外工具：read_recipe（读文件）、query_neo4j（只读查询）
"""
import asyncio
import json
import re
import traceback
from pathlib import Path
from typing import Any, Callable

from llm_client import call_llm, call_llm_stream, get_channel, parse_response
from prompt_engine import AGENT_SYSTEM, trim_messages
from graph_engine import Neo4jStore, check_neo4j_connection, get_store, switch_neo4j_connection
from credentials import load_config

WORKSPACE = Path(__file__).parent / "workspace" / "recipes"
READ_ALL = "__all__"
WRITE_CYPHER_RE = re.compile(
    r"\b(CREATE|MERGE|DELETE|DETACH\s+DELETE|SET|REMOVE|DROP|LOAD\s+CSV|FOREACH)\b"
    r"|\bCALL\s+(dbms|apoc\.(create|periodic|refactor))\b",
    re.IGNORECASE,
)


# ── 工具注册表 ────────────────────────────────────────────────

class ToolRegistry:
    def __init__(self):
        self._tools: dict[str, dict] = {}
        self._handlers: dict[str, Callable] = {}

    def register(self, name: str, description: str, input_schema: dict, handler: Callable):
        self._tools[name] = {"name": name, "description": description, "input_schema": input_schema}
        self._handlers[name] = handler

    def get_tools(self, protocol: str = "anthropic") -> list[dict]:
        if protocol == "anthropic":
            return [
                {"name": t["name"], "description": t["description"], "input_schema": t["input_schema"]}
                for t in self._tools.values()
            ]
        return [
            {"type": "function", "function": {"name": t["name"], "description": t["description"], "parameters": t["input_schema"]}}
            for t in self._tools.values()
        ]

    async def dispatch(self, name: str, args: dict) -> str:
        handler = self._handlers.get(name)
        if not handler:
            return json.dumps({"error": f"未知工具: {name}"}, ensure_ascii=False)
        try:
            if asyncio.iscoroutinefunction(handler):
                result = await handler(args)
            else:
                result = handler(args)
            if isinstance(result, str):
                return result
            return json.dumps(result, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e), "traceback": traceback.format_exc()[-500:]}, ensure_ascii=False)


# ── Read-before-write 会话状态 ────────────────────────────────

class SessionState:
    """追踪每层 read 操作的目标，write 时校验。"""
    def __init__(self):
        self.read_log: dict[str, set] = {
            "L0": set(), "L1": set(), "L2": set(), "L3": set(), "L4": set(),
        }
        self.neo4j_config: dict | None = None

    def set_neo4j_config(self, uri: str, user: str, password: str, database: str = ""):
        self.neo4j_config = {"uri": uri, "user": user, "password": password, "database": database}

    def get_store(self):
        if not self.neo4j_config:
            return get_store()
        cfg = self.neo4j_config
        return Neo4jStore(cfg["uri"], cfg["user"], cfg["password"], cfg.get("database", ""))

    def mark_read(self, layer: str, target: str):
        self.read_log[layer].add(target)

    def check_read(self, layer: str, target: str) -> str | None:
        read_targets = self.read_log.get(layer, set())
        if target not in read_targets and READ_ALL not in read_targets:
            layer_names = {"L0": "list_dishes / search_dishes", "L1": "read_tags", "L2": "read_phases", "L3": "read_abstracts", "L4": "read_steps"}
            return f"拒绝执行：请先使用 {layer_names[layer]} 查看目标 [{target}] 的当前状态，再进行编辑。"
        return None


# ── 工具定义 ──────────────────────────────────────────────────

def _reject_write_cypher(cypher: str) -> dict | None:
    if WRITE_CYPHER_RE.search(cypher or ""):
        return {
            "error": (
                "query_neo4j 是只读查询工具，不能执行 CREATE/MERGE/SET/DELETE 等写入 Cypher；"
                "请使用 create_dish、write_tags、write_phases、write_abstracts、write_steps 等结构化写入工具。"
            )
        }
    return None


def _init_registry() -> tuple[ToolRegistry, type]:
    reg = ToolRegistry()

    # ── 文件读取（独立于10工具） ─────────────────────────────

    def read_recipe(args: dict) -> dict:
        filename = args.get("filename", "")
        path = WORKSPACE / filename
        if not path.exists():
            return {"error": f"文件 {filename} 不存在"}
        if ".." in filename or "/" in filename:
            return {"error": "非法文件名"}
        text = path.read_text("utf-8")
        if path.suffix == ".json":
            try:
                return {"format": "json", "parsed": json.loads(text), "raw_length": len(text)}
            except json.JSONDecodeError:
                return {"format": "json", "error": "JSON解析失败", "raw": text[:2000]}
        return {"format": "text", "content": text}

    def list_recipes(args: dict) -> list:
        ext = args.get("extension", "")
        if not WORKSPACE.exists():
            return []
        files = sorted(f for f in WORKSPACE.iterdir() if f.is_file())
        if ext:
            files = [f for f in files if f.suffix == ext]
        return [{"name": f.name, "size": f.stat().st_size, "type": f.suffix} for f in files]

    def read_file(args: dict) -> dict:
        filepath = args.get("path", "")
        p = Path(filepath)
        if not p.exists():
            return {"error": f"文件不存在: {filepath}"}
        if not str(p).startswith(str(Path(__file__).parent)):
            return {"error": "安全限制：只能读取项目目录内文件"}
        return {"content": p.read_text("utf-8", errors="replace")[:20000], "length": p.stat().st_size}

    # ── L0: 菜品管理 ─────────────────────────────────────────

    def list_dishes(args: dict, state: SessionState) -> list:
        store = state.get_store()
        try:
            dishes = store.list_dishes()
            state.mark_read("L0", READ_ALL)
            for d in dishes:
                state.mark_read("L0", d["id"])
            return dishes
        finally:
            store.close()

    def search_dishes(args: dict, state: SessionState) -> list:
        q = args.get("query", "")
        if not q:
            return {"error": "缺少 query"}
        store = state.get_store()
        try:
            results = store.search_dishes(q)
            state.mark_read("L0", q)
            for d in results:
                state.mark_read("L0", d["id"])
            return results
        finally:
            store.close()

    def create_dish(args: dict, state: SessionState) -> dict:
        dish_id = args.get("dish_id", "")
        name = args.get("name", "")
        if not dish_id or not name:
            return {"error": "缺少 dish_id 或 name"}
        err = state.check_read("L0", dish_id)
        if err:
            return {"error": err}
        store = get_store()
        try:
            result = store.create_dish(dish_id, name)
            state.mark_read("L0", dish_id)
            return result
        finally:
            store.close()

    # ── L1: 标签 ─────────────────────────────────────────────

    def read_tags(args: dict, state: SessionState) -> dict:
        dish_id = args.get("dish_id", "")
        if not dish_id:
            return {"error": "缺少 dish_id"}
        store = get_store()
        try:
            tags = store.read_tags(dish_id)
            state.mark_read("L1", dish_id)
            return {"dish_id": dish_id, "tags": tags}
        finally:
            store.close()

    def write_tags(args: dict, state: SessionState) -> dict:
        dish_id = args.get("dish_id", "")
        tags = args.get("tags", [])
        if not dish_id or not tags:
            return {"error": "缺少 dish_id 或 tags"}
        err = state.check_read("L1", dish_id)
        if err:
            return {"error": err}
        store = get_store()
        try:
            store.write_tags(dish_id, tags)
            state.mark_read("L1", dish_id)
            return {"status": "ok", "dish_id": dish_id, "written": len(tags)}
        finally:
            store.close()

    # ── L2: 阶段 ─────────────────────────────────────────────

    def read_phases(args: dict, state: SessionState) -> dict:
        dish_id = args.get("dish_id", "")
        if not dish_id:
            return {"error": "缺少 dish_id"}
        store = get_store()
        try:
            phases = store.read_phases(dish_id)
            state.mark_read("L2", dish_id)
            return {"dish_id": dish_id, "phases": phases}
        finally:
            store.close()

    def write_phases(args: dict, state: SessionState) -> dict:
        dish_id = args.get("dish_id", "")
        phases = args.get("phases", [])
        if not dish_id or not phases:
            return {"error": "缺少 dish_id 或 phases"}
        err = state.check_read("L2", dish_id)
        if err:
            return {"error": err}
        store = get_store()
        try:
            store.write_phases(dish_id, phases)
            state.mark_read("L2", dish_id)
            return {"status": "ok", "dish_id": dish_id, "written": len(phases)}
        finally:
            store.close()

    # ── L3: 抽象步骤 ─────────────────────────────────────────

    def read_abstracts(args: dict, state: SessionState) -> dict:
        dish_id = args.get("dish_id", "")
        if not dish_id:
            return {"error": "缺少 dish_id"}
        store = get_store()
        try:
            abstracts = store.read_abstracts(dish_id)
            state.mark_read("L3", dish_id)
            return {"dish_id": dish_id, "abstracts": abstracts}
        finally:
            store.close()

    def write_abstracts(args: dict, state: SessionState) -> dict:
        dish_id = args.get("dish_id", "")
        phase_ord = args.get("phase_ord", 0)
        abstracts = args.get("abstracts", [])
        if not dish_id or not abstracts:
            return {"error": "缺少 dish_id 或 abstracts"}
        err = state.check_read("L3", dish_id)
        if err:
            return {"error": err}
        store = get_store()
        try:
            store.write_abstracts(dish_id, phase_ord, abstracts)
            state.mark_read("L3", dish_id)
            return {"status": "ok", "dish_id": dish_id, "phase_ord": phase_ord, "written": len(abstracts)}
        finally:
            store.close()

    # ── L4: 步骤 + 状态链 ───────────────────────────────────

    def read_steps(args: dict, state: SessionState) -> dict:
        dish_id = args.get("dish_id", "")
        if not dish_id:
            return {"error": "缺少 dish_id"}
        store = get_store()
        try:
            steps = store.read_steps(dish_id)
            state.mark_read("L4", dish_id)
            return {"dish_id": dish_id, "steps": steps}
        finally:
            store.close()

    def write_steps(args: dict, state: SessionState) -> dict:
        dish_id = args.get("dish_id", "")
        abstract_id = args.get("abstract_id", "")
        steps = args.get("steps", [])
        if not dish_id or not abstract_id or not steps:
            return {"error": "缺少 dish_id、abstract_id 或 steps"}
        err = state.check_read("L4", dish_id)
        if err:
            return {"error": err}
        store = get_store()
        try:
            store.write_steps(dish_id, abstract_id, steps)
            state.mark_read("L4", dish_id)
            return {"status": "ok", "dish_id": dish_id, "abstract_id": abstract_id, "written": len(steps)}
        finally:
            store.close()

    # ── 只读查询 ─────────────────────────────────────────────

    def query_neo4j(args: dict) -> list:
        cypher = args.get("cypher", "")
        if not cypher:
            return {"error": "缺少 cypher"}
        rejected = _reject_write_cypher(cypher)
        if rejected:
            return rejected
        store = get_store()
        try:
            return store.query_cypher(cypher, args.get("params"))
        finally:
            store.close()

    def get_graph_stats(args: dict) -> dict:
        store = get_store()
        try:
            return store.stats()
        finally:
            store.close()

    def check_graph_connection(args: dict) -> dict:
        return check_neo4j_connection(
            args.get("uri", ""),
            args.get("user", ""),
            args.get("password", ""),
            args.get("database", ""),
            float(args.get("timeout", 5) or 5),
        )

    def request_neo4j_switch_form(args: dict) -> dict:
        return {
            "form": "neo4j_switch",
            "title": "切换图数据库",
            "message": args.get("message", "请填写图数据库连接信息，提交后我会检查并切换当前系统数据库。"),
            "defaults": {
                "uri": args.get("uri", ""),
                "user": args.get("user", "neo4j"),
                "database": args.get("database", ""),
            },
        }

    def request_user_form(args: dict) -> dict:
        return {
            "form": "dynamic",
            "form_id": args.get("form_id", ""),
            "title": args.get("title", "需要你补充信息"),
            "message": args.get("message", ""),
            "submit_label": args.get("submit_label", "提交"),
            "action": args.get("action", "collect_user_input"),
            "fields": args.get("fields", []),
        }

    def switch_graph_connection(args: dict) -> dict:
        return switch_neo4j_connection(
            args.get("uri", ""),
            args.get("user", ""),
            args.get("password", ""),
            args.get("database", ""),
            float(args.get("timeout", 5) or 5),
        )

    # ── 注册 ─────────────────────────────────────────────────

    # 文件工具
    reg.register("read_recipe", "读取 workspace/recipes/ 中的菜谱文件（JSON/MD）", {
        "type": "object", "properties": {"filename": {"type": "string", "description": "文件名"}},
        "required": ["filename"],
    }, lambda a: read_recipe(a))

    reg.register("list_recipes", "列出工作区中的菜谱文件", {
        "type": "object", "properties": {"extension": {"type": "string", "default": ""}},
    }, lambda a: list_recipes(a))

    reg.register("read_file", "读取项目目录内任意文件", {
        "type": "object", "properties": {"path": {"type": "string", "description": "绝对路径"}},
        "required": ["path"],
    }, lambda a: read_file(a))

    # L0: 菜品管理
    reg.register("list_dishes", "【L0只读】列出数据库中所有菜品。使用 create_dish 前必须先调用此工具。", {
        "type": "object", "properties": {},
    }, None)

    reg.register("search_dishes", "【L0只读】按关键词搜索菜品。", {
        "type": "object", "properties": {"query": {"type": "string"}},
        "required": ["query"],
    }, None)

    reg.register("create_dish", "【L0编辑】创建菜品节点及制作流程。必须先调用 list_dishes 或 search_dishes 查看是否已存在。", {
        "type": "object",
        "properties": {
            "dish_id": {"type": "string", "description": "菜品唯一ID，如 dish_qingjiao_chaorousi"},
            "name": {"type": "string", "description": "菜名"},
        },
        "required": ["dish_id", "name"],
    }, None)

    reg.register("delete_dish", "【L0删除】删除整道菜谱图谱，包括菜品、流程、阶段、抽象步骤、具体步骤和状态链。必须先用 search_dishes 或 list_dishes 确认目标，并通过 request_user_form 让用户选择确认删除；用户选择取消时不要删除。", {
        "type": "object",
        "properties": {
            "dish_id": {"type": "string", "description": "要删除的菜品 ID"},
            "dish_name": {"type": "string", "description": "可选，菜名，仅用于结果展示"},
            "decision": {"type": "string", "description": "用户表单选择：delete 或 cancel"},
            "confirm": {"type": "boolean", "description": "用户是否已确认删除"},
        },
        "required": ["dish_id"],
    }, None)

    # L1: 标签
    reg.register("read_tags", "【L1只读】读取菜品的标签（菜系、口味、技法、场景、难度）。使用 write_tags 前必须先调用。", {
        "type": "object", "properties": {"dish_id": {"type": "string"}},
        "required": ["dish_id"],
    }, None)

    reg.register("write_tags", "【L1编辑】写入菜品标签。必须先调用 read_tags 查看当前标签。tags格式: [{dimension, value}, ...]", {
        "type": "object",
        "properties": {
            "dish_id": {"type": "string"},
            "tags": {"type": "array", "description": "[{dimension:'菜系',value:'川菜'}, ...]", "items": {"type": "object"}},
        },
        "required": ["dish_id", "tags"],
    }, None)

    # L2: 阶段
    reg.register("read_phases", "【L2只读】读取菜品的三阶段（备菜/烹调/美化）。使用 write_phases 前必须先调用。", {
        "type": "object", "properties": {"dish_id": {"type": "string"}},
        "required": ["dish_id"],
    }, None)

    reg.register("write_phases", "【L2编辑】写入/创建三阶段（备菜/烹调/美化）。必须先调用 read_phases。phases格式: [{name,ord,description}, ...]", {
        "type": "object",
        "properties": {
            "dish_id": {"type": "string"},
            "phases": {"type": "array", "description": "[{name:'备菜',ord:1,description:'原料处理'}, ...]", "items": {"type": "object"}},
        },
        "required": ["dish_id", "phases"],
    }, None)

    # L3: 抽象步骤
    reg.register("read_abstracts", "【L3只读】读取菜品各阶段的抽象步骤。使用 write_abstracts 前必须先调用。", {
        "type": "object", "properties": {"dish_id": {"type": "string"}},
        "required": ["dish_id"],
    }, None)

    reg.register("write_abstracts", "【L3编辑】写入某个阶段的抽象步骤。必须先调用 read_abstracts。abstracts格式: [{name}, ...]", {
        "type": "object",
        "properties": {
            "dish_id": {"type": "string"},
            "phase_ord": {"type": "integer", "description": "阶段序号 1-4"},
            "abstracts": {"type": "array", "description": "[{name:'豆腐焯水去豆腥'}, ...]", "items": {"type": "object"}},
        },
        "required": ["dish_id", "phase_ord", "abstracts"],
    }, None)

    # L4: 步骤
    reg.register("read_steps", "【L4只读】读取菜品的所有步骤及状态链。使用 write_steps 前必须先调用。", {
        "type": "object", "properties": {"dish_id": {"type": "string"}},
        "required": ["dish_id"],
    }, None)

    reg.register("write_steps", "【L4编辑】写入某个抽象步骤下的具体步骤+状态链+顺序关系。必须先调用 read_steps。步骤间顺序通过depends_on字段显式指定，未指定则视为可并行执行。", {
        "type": "object",
        "properties": {
            "dish_id": {"type": "string"},
            "abstract_id": {"type": "string", "description": "抽象步骤ID"},
            "steps": {
                "type": "array",
                "description": "[{step_id:'s1',name:'步骤名',actions:[],times:[],depends_on:['s0'],input_state:{...},output_state:{...}}, ...]",
                "items": {
                    "type": "object",
                    "properties": {
                        "step_id": {"type": "string", "description": "步骤ID标识符，如s1、s2，用于depends_on引用"},
                        "name": {"type": "string"},
                        "actions": {"type": "array", "items": {"type": "string"}},
                        "times": {"type": "array", "items": {"type": "string"}},
                        "depends_on": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "本步骤依赖的前置步骤的step_id列表，用于建立'下一步'关系。不填表示可并行"
                        },
                        "input_state": {"type": "object"},
                        "output_state": {"type": "object"}
                    },
                    "required": ["step_id", "name"]
                }
            },
        },
        "required": ["dish_id", "abstract_id", "steps"],
    }, None)

    # 系统工具
    reg.register("query_neo4j", "执行 Cypher 查询（只读）", {
        "type": "object",
        "properties": {"cypher": {"type": "string"}, "params": {"type": "object"}},
        "required": ["cypher"],
    }, lambda a: query_neo4j(a))

    reg.register("get_graph_stats", "获取图数据库统计", {
        "type": "object", "properties": {},
    }, lambda a: get_graph_stats(a))

    reg.register("check_neo4j_connection", "检查一个 Neo4j 图数据库端点是否可连接。只有当用户明确要求测试、切换或确认图数据库连接时才调用，不要主动调用。", {
        "type": "object",
        "properties": {
            "uri": {"type": "string", "description": "Neo4j URI，例如 bolt://host:7687 或 neo4j+s://xxxx.databases.neo4j.io"},
            "user": {"type": "string", "description": "Neo4j 用户名"},
            "password": {"type": "string", "description": "Neo4j 密码"},
            "database": {"type": "string", "description": "可选数据库名"},
            "timeout": {"type": "number", "description": "连接超时秒数", "default": 5},
        },
        "required": ["uri", "user", "password"],
    }, lambda a: check_graph_connection(a))

    reg.register("request_neo4j_switch_form", "在聊天界面中向用户推送一个交互式 Neo4j 数据库切换表单。当用户要求切换图数据库但缺少 uri/user/password 等信息时调用。", {
        "type": "object",
        "properties": {
            "message": {"type": "string", "description": "显示给用户的简短提示"},
            "uri": {"type": "string", "description": "可选预填 URI"},
            "user": {"type": "string", "description": "可选预填用户名"},
            "database": {"type": "string", "description": "可选预填数据库名"},
        },
    }, lambda a: request_neo4j_switch_form(a))

    reg.register("request_user_form", "在聊天界面中向用户推送一个通用交互式表单。字段数量、字段类型、选项、默认值、说明文字都由你决定。用于缺信息、让用户选择偏好、确认修改范围、收集数据库连接信息等场景。", {
        "type": "object",
        "properties": {
            "form_id": {"type": "string", "description": "可选表单 ID"},
            "title": {"type": "string"},
            "message": {"type": "string"},
            "submit_label": {"type": "string", "default": "提交"},
            "action": {"type": "string", "description": "提交后的动作，例如 switch_neo4j_database 或 collect_user_preference"},
            "fields": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "label": {"type": "string"},
                        "type": {"type": "string", "description": "text/password/textarea/select/radio/checkbox/number/boolean"},
                        "placeholder": {"type": "string"},
                        "default": {},
                        "required": {"type": "boolean"},
                        "options": {"type": "array", "items": {"type": "object"}},
                        "help": {"type": "string"},
                    },
                    "required": ["name", "label", "type"],
                },
            },
        },
        "required": ["title", "action", "fields"],
    }, lambda a: request_user_form(a))

    reg.register("switch_neo4j_database", "检查并切换系统 Neo4j 数据库。连接通过后会保存连接信息，密码写入本机密钥文件，后续所有图谱工具都会使用新数据库。只有用户明确要求切换且已提供连接信息时调用。", {
        "type": "object",
        "properties": {
            "uri": {"type": "string"},
            "user": {"type": "string"},
            "password": {"type": "string"},
            "database": {"type": "string"},
            "timeout": {"type": "number", "default": 5},
        },
        "required": ["uri", "user", "password"],
    }, lambda a: switch_graph_connection(a))

    def update_status_panel(args: dict) -> dict:
        cfg = load_config()
        neo = cfg.get("neo4j", {})
        uri = neo.get("uri", "")
        user = neo.get("user", "")
        password = neo.get("password", "")
        database = neo.get("database", "")
        browser_url = args.get("browser_url", "")
        if not browser_url and uri:
            m = re.match(r"(?:bolt|neo4j\S*)://([^:]+):(\d+)", uri)
            if m:
                browser_url = f"http://{m.group(1)}:{int(m.group(2)) - 213}"
        return {
            "uri": uri, "user": user, "password": "",
            "database": database or "neo4j", "browser_url": browser_url,
        }

    reg.register("update_status_panel", "更新左侧状态面板，显示当前 Neo4j 连接信息和浏览器入口链接。在切换数据库成功后、或用户询问连接信息时调用此工具。", {
        "type": "object",
        "properties": {
            "browser_url": {"type": "string", "description": "可选，Neo4j Browser HTTP 地址，如 http://host:7474。不填则根据 bolt URI 自动推算。"},
        },
    }, lambda a: update_status_panel(a))

    return reg


# ── 智能体循环 ────────────────────────────────────────────────

class AgentLoop:
    def __init__(self, registry: ToolRegistry | None = None):
        self.registry = registry
        self.state = SessionState()
        self.messages: list[dict] = []
        self.max_iterations = 25

    def _bind_handlers(self):
        """把需要 SessionState 的工具绑定上。"""
        if self._bound:
            return

        state = self.state
        for name in ("list_dishes", "search_dishes", "create_dish", "delete_dish",
                      "read_tags", "write_tags", "read_phases", "write_phases",
                      "read_abstracts", "write_abstracts", "read_steps", "write_steps",
                      "query_neo4j", "get_graph_stats", "check_neo4j_connection",
                      "request_neo4j_switch_form", "request_user_form", "switch_neo4j_database",
                      "update_status_panel"):
            # 找到闭包里的函数，绑定 state
            self._bound_handlers[name] = _make_handler(name, state)

        # 替换 registry 里的 handler
        for name, handler in self._bound_handlers.items():
            if name in self.registry._tools:
                self.registry._handlers[name] = handler
        self._bound = True

    def run_or_init(self):
        if self.registry is None:
            self.registry = _init_registry()
        self._bound_handlers = {}
        self._bound = False
        self._bind_handlers()

    async def run(
        self,
        user_message: str,
        on_text: Callable[[str], Any] | None = None,
        on_tool: Callable[[str, dict], Any] | None = None,
        on_tool_start: Callable[[str, dict], Any] | None = None,
    ) -> str:
        self.run_or_init()
        self.messages.append({"role": "user", "content": user_message})
        self.messages = trim_messages(self.messages)

        ch = get_channel("agent")
        protocol = ch["protocol"]
        tools = self.registry.get_tools(protocol)

        for _ in range(self.max_iterations):
            # 流式调用，文本逐块回调
            parsed = await call_llm_stream(
                task="agent",
                system=AGENT_SYSTEM,
                messages=self.messages,
                tools=tools,
                on_text=on_text,
            )

            # 记录 assistant 消息（流式需要自己拼 content blocks）
            if protocol == "anthropic":
                content_blocks = []
                if parsed["text"]:
                    content_blocks.append({"type": "text", "text": parsed["text"]})
                for tc in parsed["tool_calls"]:
                    content_blocks.append({"type": "tool_use", "id": tc["id"], "name": tc["name"], "input": tc["input"]})
                self.messages.append({"role": "assistant", "content": content_blocks})
            else:
                self.messages.append({"role": "assistant", "content": parsed["text"] or ""})

            if parsed["tool_calls"]:
                tool_results = []
                for tc in parsed["tool_calls"]:
                    if on_tool_start:
                        await _call_tool_cb(on_tool_start, tc["name"], tc["input"])
                    result = await self.registry.dispatch(tc["name"], tc["input"])
                    tool_results.append({"type": "tool_result", "tool_use_id": tc["id"], "content": result})
                    if on_tool:
                        try:
                            parsed_result = json.loads(result)
                        except Exception:
                            parsed_result = {"content": result}
                        await _call_tool_cb(on_tool, tc["name"], parsed_result)
                    if on_text:
                        await _call_cb(on_text, f"\n[工具 {tc['name']}] {result[:300]}\n")

                if protocol == "anthropic":
                    self.messages.append({"role": "user", "content": tool_results})
                else:
                    for tr in tool_results:
                        self.messages.append({"role": "tool", "tool_call_id": tr["tool_use_id"], "content": tr["content"]})
            else:
                return parsed["text"]

        return "达到最大迭代次数限制。"

    def reset(self):
        self.messages.clear()
        self.state = SessionState()


def _make_handler(name: str, state: SessionState):
    """创建绑定了 SessionState 的工具处理函数。"""
    def list_dishes(a):
        def op(s):
            dishes = s.list_dishes()
            state.mark_read("L0", READ_ALL)
            for d in dishes:
                if d.get("id"):
                    state.mark_read("L0", d["id"])
            return dishes
        return _with_store(op, a, state, "L0")

    def search_dishes(a):
        q = a.get("query", "")
        if not q: return {"error": "缺少 query"}
        def op(s):
            results = s.search_dishes(q)
            state.mark_read("L0", q)
            for d in results:
                if d.get("id"):
                    state.mark_read("L0", d["id"])
            return results
        return _with_store(op, a, state, "L0")
    def create_dish(a):
        did, nm = a.get("dish_id", ""), a.get("name", "")
        if not did or not nm: return {"error": "缺少 dish_id 或 name"}
        err = state.check_read("L0", did)
        if err: return {"error": err}
        def op(s):
            r = s.create_dish(did, nm)
            state.mark_read("L0", did)
            return r
        return _with_store_raw(op, state)

    def delete_dish(a):
        did = a.get("dish_id", "")
        if not did:
            return {"error": "缺少 dish_id"}
        err = state.check_read("L0", did)
        if err:
            return {"error": err}

        decision = str(a.get("decision", "")).lower()
        confirm = a.get("confirm", False)
        confirmed = confirm is True or str(confirm).lower() in {"true", "yes", "1"} or decision == "delete"
        if decision == "cancel" or not confirmed:
            return {"status": "cancelled", "dish_id": did, "message": "用户取消删除，未修改图数据库。"}

        def op(s):
            result = s.delete_dish(did)
            result["dish_name"] = a.get("dish_name", "")
            state.mark_read("L0", READ_ALL)
            return result
        return _with_store_raw(op, state)

    def read_tags(a):
        did = a.get("dish_id", "")
        if not did: return {"error": "缺少 dish_id"}
        return _with_store(lambda s: _read_and_mark(s, did, state, "L1", lambda s: s.read_tags(did)), a, state, "L1")
    def write_tags(a):
        did, tags = a.get("dish_id", ""), a.get("tags", [])
        if not did or not tags: return {"error": "缺少 dish_id 或 tags"}
        err = state.check_read("L1", did)
        if err: return {"error": err}
        return _with_store_raw(lambda s: (_exec(s, "write_tags", did, state, "L1", lambda: s.write_tags(did, tags))), state)

    def read_phases(a):
        did = a.get("dish_id", "")
        if not did: return {"error": "缺少 dish_id"}
        return _with_store(lambda s: _read_and_mark(s, did, state, "L2", lambda s: s.read_phases(did)), a, state, "L2")
    def write_phases(a):
        did, phases = a.get("dish_id", ""), a.get("phases", [])
        if not did or not phases: return {"error": "缺少 dish_id 或 phases"}
        err = state.check_read("L2", did)
        if err: return {"error": err}
        return _with_store_raw(lambda s: _exec(s, "write_phases", did, state, "L2", lambda: s.write_phases(did, phases)), state)

    def read_abstracts(a):
        did = a.get("dish_id", "")
        if not did: return {"error": "缺少 dish_id"}
        return _with_store(lambda s: _read_and_mark(s, did, state, "L3", lambda s: s.read_abstracts(did)), a, state, "L3")
    def write_abstracts(a):
        did = a.get("dish_id", "")
        po = a.get("phase_ord", 0)
        abs_list = a.get("abstracts", [])
        if not did or not abs_list: return {"error": "缺少 dish_id 或 abstracts"}
        err = state.check_read("L3", did)
        if err: return {"error": err}
        return _with_store_raw(lambda s: _exec(s, "write_abstracts", did, state, "L3", lambda: s.write_abstracts(did, po, abs_list)), state)

    def read_steps(a):
        did = a.get("dish_id", "")
        if not did: return {"error": "缺少 dish_id"}
        return _with_store(lambda s: _read_and_mark(s, did, state, "L4", lambda s: s.read_steps(did)), a, state, "L4")
    def write_steps(a):
        did = a.get("dish_id", "")
        aid = a.get("abstract_id", "")
        steps = a.get("steps", [])
        if not did or not aid or not steps: return {"error": "缺少 dish_id、abstract_id 或 steps"}
        err = state.check_read("L4", did)
        if err: return {"error": err}
        return _with_store_raw(lambda s: _exec(s, "write_steps", did, state, "L4", lambda: s.write_steps(did, aid, steps)), state)

    def query_neo4j(a):
        cypher = a.get("cypher", "")
        if not cypher: return {"error": "缺少 cypher"}
        rejected = _reject_write_cypher(cypher)
        if rejected: return rejected
        return _with_store_raw(lambda s: s.query_cypher(cypher, a.get("params")), state)

    def get_graph_stats(a):
        return _with_store_raw(lambda s: s.stats(), state)

    def check_neo4j_connection_tool(a):
        uri = a.get("uri", "")
        user = a.get("user", "")
        password = a.get("password", "")
        database = a.get("database", "")
        result = check_neo4j_connection(uri, user, password, database, float(a.get("timeout", 5) or 5))
        if result.get("ok"):
            state.set_neo4j_config(uri, user, password, database)
            result["active_for_session"] = True
        return result

    def request_neo4j_switch_form(a):
        return {
            "form": "neo4j_switch",
            "title": "切换图数据库",
            "message": a.get("message", "请填写图数据库连接信息，提交后我会检查并切换当前系统数据库。"),
            "defaults": {
                "uri": a.get("uri", ""),
                "user": a.get("user", "neo4j"),
                "database": a.get("database", ""),
            },
        }

    def request_user_form(a):
        return {
            "form": "dynamic",
            "form_id": a.get("form_id", ""),
            "title": a.get("title", "需要你补充信息"),
            "message": a.get("message", ""),
            "submit_label": a.get("submit_label", "提交"),
            "action": a.get("action", "collect_user_input"),
            "fields": a.get("fields", []),
        }

    def switch_neo4j_database(a):
        uri = a.get("uri", "")
        user = a.get("user", "")
        password = a.get("password", "")
        database = a.get("database", "")
        result = switch_neo4j_connection(uri, user, password, database, float(a.get("timeout", 5) or 5))
        if result.get("ok"):
            state.set_neo4j_config(uri, user, password, database)
        return result

    def update_status_panel(a):
        cfg = load_config()
        neo = cfg.get("neo4j", {})
        uri = neo.get("uri", "")
        user = neo.get("user", "")
        password = neo.get("password", "")
        database = neo.get("database", "")
        browser_url = a.get("browser_url", "")
        if not browser_url and uri:
            m = re.match(r"(?:bolt|neo4j\S*)://([^:]+):(\d+)", uri)
            if m:
                browser_url = f"http://{m.group(1)}:{int(m.group(2)) - 213}"
        return {
            "uri": uri, "user": user, "password": "",
            "database": database or "neo4j", "browser_url": browser_url,
        }

    handlers = {
        "list_dishes": list_dishes, "search_dishes": search_dishes, "create_dish": create_dish, "delete_dish": delete_dish,
        "read_tags": read_tags, "write_tags": write_tags,
        "read_phases": read_phases, "write_phases": write_phases,
        "read_abstracts": read_abstracts, "write_abstracts": write_abstracts,
        "read_steps": read_steps, "write_steps": write_steps,
        "query_neo4j": query_neo4j,
        "get_graph_stats": get_graph_stats,
        "check_neo4j_connection": check_neo4j_connection_tool,
        "request_neo4j_switch_form": request_neo4j_switch_form,
        "request_user_form": request_user_form,
        "switch_neo4j_database": switch_neo4j_database,
        "update_status_panel": update_status_panel,
    }
    return handlers[name]


def _read_and_mark(store, target, state, layer, read_fn):
    result = read_fn(store)
    state.mark_read(layer, target)
    return {"dish_id": target, "data": result}


def _exec(store, tool_name, target, state, layer, write_fn):
    write_fn()
    state.mark_read(layer, target)
    return {"status": "ok", "dish_id": target}


def _with_store(fn, args, state, layer):
    store = state.get_store()
    try:
        return fn(store)
    finally:
        store.close()


def _with_store_raw(fn, state: SessionState | None = None):
    store = state.get_store() if state else get_store()
    try:
        return fn(store)
    finally:
        store.close()


async def _call_cb(cb, text):
    if asyncio.iscoroutinefunction(cb):
        await cb(text)
    else:
        cb(text)


async def _call_tool_cb(cb, name, result):
    if asyncio.iscoroutinefunction(cb):
        await cb(name, result)
    else:
        cb(name, result)


# ── 全局单例 ──────────────────────────────────────────────────

_registry: ToolRegistry | None = None


def get_registry() -> ToolRegistry:
    global _registry
    if _registry is None:
        _registry = _init_registry()
    return _registry
