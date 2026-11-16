"""
任务调度模块

该模块负责将预处理后的食谱数据（sched_dag_v1格式）转换为可执行的调度方案（schedule_exec_v1格式）。
采用"资源约束 Kahn 拓扑 + 贪心装箱"算法，支持两种约束：
1. 执行机构资源约束：每个 block 内最多可并行执行的动作数量
2. 工具资源约束：每个 block 内可同时占用的工具数量上限
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any, Dict, List, Set, Tuple


class SchedulingError(Exception):
    """调度异常基类"""

    pass


class ResourceDeadlockError(SchedulingError):
    """资源死锁异常：当 Ready 集合中所有动作都因工具不足无法启动时抛出"""

    def __init__(self, ready_actions: List[int], req_map: Dict[int, Dict[str, int]], avail_tool: Dict[str, int], K: Dict[str, int]):
        self.ready_actions = ready_actions
        self.req_map = req_map
        self.avail_tool = avail_tool
        self.K = K
        super().__init__(self._format_message())

    def _format_message(self) -> str:
        lines = ["资源死锁错误：Ready 集合中所有动作都因工具不足无法启动\n"]
        lines.append(f"当前工具容量 K = {self.K}\n")
        lines.append("Ready 集合中各动作缺少的工具：\n")
        for action_id in self.ready_actions:
            req = self.req_map.get(action_id, {})
            missing = {res: max(0, req.get(res, 0) - self.avail_tool.get(res, 0)) for res in req}
            lines.append(f"  动作 {action_id}: 需要 {req}, 缺少 {missing}\n")
        lines.append("\n建议：增大工具容量 K 或检查动作资源需求 req 是否正确")
        return "".join(lines)


def check_feasible(req: Dict[str, int], avail_tool: Dict[str, int]) -> bool:
    """
    检查动作是否可以在当前工具资源下执行

    Args:
        req: 动作的工具需求 {resource_name: count}
        avail_tool: 当前可用工具资源 {resource_name: count}

    Returns:
        如果所有需求的工具都足够则返回 True，否则返回 False
    """
    for resource, needed in req.items():
        if avail_tool.get(resource, 0) < needed:
            return False
    return True


def schedule_dag(
    sched_dag: Dict[str, Any],
    M: int,
    K: Dict[str, int],
) -> Dict[str, Any]:
    """
    使用"资源约束 Kahn 拓扑 + 贪心装箱"算法生成执行计划

    Args:
        sched_dag: 预处理后的DAG数据（sched_dag_v1格式）
        M: 执行机构资源约束，每个 block 内最多可并行执行的动作数量
        K: 工具资源约束，每个 block 内可同时占用的工具数量上限 {resource_name: count}

    Returns:
        可执行的调度方案（schedule_exec_v1格式）

    Raises:
        ResourceDeadlockError: 当 Ready 集合中所有动作都因工具不足无法启动时
    """
    # 步骤 1: 解析动作集合和资源需求
    action_nodes = sched_dag.get("action_nodes", [])
    action_ids = {node["id"] for node in action_nodes}
    req_map: Dict[int, Dict[str, int]] = {node["id"]: node.get("req", {}) for node in action_nodes}

    # 建立邻接表（后继节点）
    succ: Dict[int, Set[int]] = {action_id: set() for action_id in action_ids}
    deps = sched_dag.get("deps", [])
    for from_id, to_id in deps:
        succ[from_id].add(to_id)

    # 步骤 2: 初始化入度和 Ready 集合
    indegree_raw = sched_dag.get("indegree", {})
    indeg: Dict[int, int] = {int(k): v for k, v in indegree_raw.items()}  # 转换 key 为 int
    ready: Set[int] = {action_id for action_id in action_ids if indeg.get(action_id, 0) == 0}
    unscheduled: Set[int] = set(action_ids)

    # 步骤 3: 贪心装箱生成 blocks
    blocks: List[Dict[str, Any]] = []
    block_id = 1

    while unscheduled:
        # 检查是否有环或数据不一致
        if not ready:
            raise SchedulingError("调度失败：Ready 集合为空，可能 DAG 存在环或 indegree/deps 数据不一致")

        # 本轮资源可用量
        avail_exec = M
        avail_tool = deepcopy(K)

        # 本轮选择的动作集合
        selected: List[int] = []

        # 将 Ready 按确定性规则排序（action_id 升序）
        ready_sorted = sorted(ready)

        # 贪心选择：按顺序尝试装入本轮 block
        for action in ready_sorted:
            if avail_exec == 0:
                break

            req = req_map.get(action, {})
            if check_feasible(req, avail_tool):
                selected.append(action)
                avail_exec -= 1
                # 扣减可用工具资源
                for resource, needed in req.items():
                    avail_tool[resource] = avail_tool.get(resource, 0) - needed

        # 检查资源死锁
        if not selected:
            raise ResourceDeadlockError(
                ready_actions=list(ready_sorted),
                req_map=req_map,
                avail_tool=avail_tool,
                K=K,
            )

        # 记录 block
        blocks.append({
            "block_id": block_id,
            "actions": selected
        })
        block_id += 1

        # 移除本轮已调度动作并更新 indeg
        for action in selected:
            ready.remove(action)
            unscheduled.remove(action)

            # 更新后继节点的入度
            for successor in succ[action]:
                if successor in indeg:
                    indeg[successor] -= 1
                    if indeg[successor] == 0:
                        ready.add(successor)

    return {
        "schema_version": "schedule_exec_v1",
        "recipe_id": sched_dag["recipe_id"],
        "execution_plan": {
            "blocks": blocks
        }
    }


def compute_schedule_stats(schedule: Dict[str, Any]) -> Dict[str, Any]:
    """
    计算调度方案的统计信息

    Args:
        schedule: 调度方案（schedule_exec_v1格式）

    Returns:
        统计信息字典，包含：
        - total_blocks: 总 block 数量
        - total_actions: 总动作数量
        - actions_per_block: 每个 block 的动作数量
        - max_parallelism: 最大并行度（单个 block 内最多动作数）
    """
    blocks = schedule.get("execution_plan", {}).get("blocks", [])
    total_actions = sum(len(block.get("actions", [])) for block in blocks)

    return {
        "total_blocks": len(blocks),
        "total_actions": total_actions,
        "actions_per_block": [len(block.get("actions", [])) for block in blocks],
        "max_parallelism": max((len(block.get("actions", [])) for block in blocks), default=0),
    }
