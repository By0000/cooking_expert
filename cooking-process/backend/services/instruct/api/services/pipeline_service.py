"""
流水线服务模块

该模块封装现有的预处理、调度和序列生成功能，为 Flask API 提供统一的业务逻辑层。
遵循最小侵入原则，不修改现有算法代码。
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Tuple

from data.preprocess import preprocess_raw_dag
from src.scheduler import ResourceDeadlockError, SchedulingError, compute_schedule_stats, schedule_dag
from src.generate_sequence import generate_sequence_text


class PipelineService:
    """
    流水线服务类

    提供完整的食谱 DAG 处理流水线：
    - 预处理：raw_dag_v1 → sched_dag_v1
    - 调度：sched_dag_v1 → schedule_exec_v1
    - 序列生成：schedule_exec_v1 + sched_dag_v1 → 函数指令
    """

    # 默认约束配置
    DEFAULT_K: Dict[str, int] = {"锅": 1, "铲子": 1, "刀": 1, "砧板": 1, "盆": 1}
    DEFAULT_M: int = 3

    # 输出目录配置
    BASE_DIR = Path(__file__).resolve().parent.parent.parent
    OUTPUT_DIR = BASE_DIR / "outputs" / "schedules"
    LOGS_DIR = BASE_DIR / "outputs" / "logs"

    @classmethod
    def _ensure_output_dirs(cls) -> None:
        """确保输出目录存在"""
        cls.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        cls.LOGS_DIR.mkdir(parents=True, exist_ok=True)

    @classmethod
    def _get_output_path(cls, recipe_id: int, stage: str) -> Path:
        """生成输出文件路径"""
        cls._ensure_output_dirs()
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        if stage == "preprocess":
            return cls.OUTPUT_DIR / f"recipe_{recipe_id}_sched_dag_{timestamp}.json"
        elif stage == "schedule":
            return cls.OUTPUT_DIR / f"recipe_{recipe_id}_schedule_{timestamp}.json"
        elif stage == "sequence":
            return cls.OUTPUT_DIR / f"recipe_{recipe_id}_sequence_{timestamp}.txt"
        else:
            raise ValueError(f"Unknown stage: {stage}")

    @classmethod
    def _save_output(cls, data: Any, path: Path, is_json: bool = True) -> None:
        """保存输出到文件"""
        path.parent.mkdir(parents=True, exist_ok=True)
        if is_json:
            # 对于 sched_dag，使用内联格式
            if isinstance(data, dict) and data.get("schema_version") == "sched_dag_v1":
                from src.io_utils import save_json
                save_json(data, path, inline_fields={"action_nodes", "deps"})
            else:
                with open(path, 'w', encoding='utf-8') as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
        else:
            with open(path, 'w', encoding='utf-8') as f:
                f.write(data)

    @staticmethod
    def validate_raw_dag(raw_dag: Dict[str, Any]) -> Tuple[bool, List[str]]:
        """
        验证 raw_dag_v1 格式的数据

        Args:
            raw_dag: 原始DAG数据

        Returns:
            (is_valid, errors): 验证结果和错误列表
        """
        errors = []

        # 检查必需字段
        required_fields = ["schema_version", "recipe_id", "entities", "relationships"]
        for field in required_fields:
            if field not in raw_dag:
                errors.append(f"Missing required field: {field}")

        # 检查 schema_version
        if "schema_version" in raw_dag and raw_dag["schema_version"] != "raw_dag_v1":
            errors.append(f"Invalid schema_version: {raw_dag.get('schema_version')}, expected 'raw_dag_v1'")

        # 检查 recipe_id
        if "recipe_id" in raw_dag and not isinstance(raw_dag["recipe_id"], int):
            errors.append(f"recipe_id must be an integer, got {type(raw_dag['recipe_id'])}")

        # 检查 entities
        if "entities" in raw_dag:
            if not isinstance(raw_dag["entities"], list):
                errors.append("entities must be a list")
            elif len(raw_dag["entities"]) == 0:
                errors.append("entities cannot be empty")

        # 检查 relationships
        if "relationships" in raw_dag:
            if not isinstance(raw_dag["relationships"], list):
                errors.append("relationships must be a list")

        return len(errors) == 0, errors

    @staticmethod
    def validate_sched_dag(sched_dag: Dict[str, Any]) -> Tuple[bool, List[str]]:
        """
        验证 sched_dag_v1 格式的数据

        Args:
            sched_dag: 调度就绪DAG数据

        Returns:
            (is_valid, errors): 验证结果和错误列表
        """
        errors = []

        # 检查必需字段
        required_fields = ["schema_version", "recipe_id", "action_nodes", "deps", "indegree"]
        for field in required_fields:
            if field not in sched_dag:
                errors.append(f"Missing required field: {field}")

        # 检查 schema_version
        if "schema_version" in sched_dag and sched_dag["schema_version"] != "sched_dag_v1":
            errors.append(f"Invalid schema_version: {sched_dag.get('schema_version')}, expected 'sched_dag_v1'")

        # 检查 action_nodes
        if "action_nodes" in sched_dag:
            if not isinstance(sched_dag["action_nodes"], list):
                errors.append("action_nodes must be a list")
            elif len(sched_dag["action_nodes"]) == 0:
                errors.append("action_nodes cannot be empty")

        return len(errors) == 0, errors

    @classmethod
    def preprocess(cls, raw_dag: Dict[str, Any], save: bool = True) -> Dict[str, Any]:
        """
        预处理：raw_dag_v1 → sched_dag_v1

        Args:
            raw_dag: 原始DAG数据（raw_dag_v1格式）
            save: 是否保存输出文件

        Returns:
            包含 sched_dag、stats 和 output_path 的字典

        Raises:
            ValueError: 如果输入数据验证失败
        """
        # 验证输入
        is_valid, errors = cls.validate_raw_dag(raw_dag)
        if not is_valid:
            raise ValueError(f"Invalid raw_dag data: {'; '.join(errors)}")

        # 执行预处理
        sched_dag = preprocess_raw_dag(raw_dag)

        # 计算统计信息
        action_count = len(sched_dag.get("action_nodes", []))
        dep_count = len(sched_dag.get("deps", []))

        stats = {
            "action_count": action_count,
            "dep_count": dep_count,
        }

        result = {
            "sched_dag": sched_dag,
            "stats": stats,
        }

        # 保存输出
        if save:
            recipe_id = raw_dag.get("recipe_id", 0)
            output_path = cls._get_output_path(recipe_id, "preprocess")
            cls._save_output(sched_dag, output_path, is_json=True)
            result["output_path"] = str(output_path)

        return result

    @classmethod
    def schedule(
        cls,
        sched_dag: Dict[str, Any],
        M: int | None = None,
        K: Dict[str, int] | None = None,
        save: bool = True,
    ) -> Dict[str, Any]:
        """
        调度：sched_dag_v1 → schedule_exec_v1

        Args:
            sched_dag: 调度就绪DAG数据（sched_dag_v1格式）
            M: 执行机构约束，每个 block 内最多可并行执行的动作数量
            K: 工具资源约束，每个 block 内可同时占用的工具数量上限
            save: 是否保存输出文件

        Returns:
            包含 schedule_exec、stats 和 output_path 的字典

        Raises:
            ValueError: 如果输入数据验证失败
            SchedulingError: 如果调度失败（如 DAG 存在环）
            ResourceDeadlockError: 如果发生资源死锁
        """
        # 验证输入
        is_valid, errors = cls.validate_sched_dag(sched_dag)
        if not is_valid:
            raise ValueError(f"Invalid sched_dag data: {'; '.join(errors)}")

        # 使用默认约束
        M = M if M is not None else cls.DEFAULT_M
        K = K if K is not None else cls.DEFAULT_K.copy()

        # 执行调度
        schedule_exec = schedule_dag(sched_dag, M=M, K=K)

        # 计算统计信息
        stats = compute_schedule_stats(schedule_exec)

        result = {
            "schedule_exec": schedule_exec,
            "stats": stats,
            "constraints": {"M": M, "K": K},
        }

        # 保存输出
        if save:
            recipe_id = sched_dag.get("recipe_id", 0)
            output_path = cls._get_output_path(recipe_id, "schedule")
            cls._save_output(schedule_exec, output_path, is_json=True)
            result["output_path"] = str(output_path)

        return result

    @classmethod
    def generate_sequence(
        cls,
        sched_dag: Dict[str, Any],
        schedule_exec: Dict[str, Any],
        save: bool = True,
    ) -> Dict[str, Any]:
        """
        序列生成：schedule_exec_v1 + sched_dag_v1 → 函数指令

        Args:
            sched_dag: 调度就绪DAG数据（sched_dag_v1格式）
            schedule_exec: 可执行调度方案（schedule_exec_v1格式）
            save: 是否保存输出文件

        Returns:
            包含 sequence_text 和 output_path 的字典

        Raises:
            ValueError: 如果输入数据验证失败
        """
        # 基本验证
        if sched_dag.get("schema_version") != "sched_dag_v1":
            raise ValueError(f"Invalid sched_dag schema_version: {sched_dag.get('schema_version')}")
        if schedule_exec.get("schema_version") != "schedule_exec_v1":
            raise ValueError(f"Invalid schedule_exec schema_version: {schedule_exec.get('schema_version')}")

        # 生成序列文本
        sequence_text = generate_sequence_text(sched_dag, schedule_exec)

        result = {
            "sequence_text": sequence_text,
        }

        # 保存输出
        if save:
            recipe_id = sched_dag.get("recipe_id", 0)
            output_path = cls._get_output_path(recipe_id, "sequence")
            cls._save_output(sequence_text, output_path, is_json=False)
            result["output_path"] = str(output_path)

        return result

    @classmethod
    def run_full_pipeline(
        cls,
        raw_dag: Dict[str, Any],
        M: int | None = None,
        K: Dict[str, int] | None = None,
        save: bool = True,
    ) -> Dict[str, Any]:
        """
        执行完整流水线：raw_dag_v1 → sched_dag_v1 → schedule_exec_v1 → 函数指令

        Args:
            raw_dag: 原始DAG数据（raw_dag_v1格式）
            M: 执行机构约束
            K: 工具资源约束
            save: 是否保存输出文件

        Returns:
            包含所有阶段结果的字典
        """
        # 阶段1: 预处理
        preprocess_result = cls.preprocess(raw_dag, save=save)
        sched_dag = preprocess_result["sched_dag"]

        # 阶段2: 调度
        schedule_result = cls.schedule(sched_dag, M=M, K=K, save=save)
        schedule_exec = schedule_result["schedule_exec"]

        # 阶段3: 序列生成
        sequence_result = cls.generate_sequence(sched_dag, schedule_exec, save=save)

        # 合并结果
        return {
            "sched_dag": sched_dag,
            "schedule_exec": schedule_exec,
            "sequence_text": sequence_result["sequence_text"],
            "preprocess_stats": preprocess_result["stats"],
            "schedule_stats": schedule_result["stats"],
            "constraints": schedule_result["constraints"],
            "output_paths": {
                "sched_dag": preprocess_result.get("output_path"),
                "schedule_exec": schedule_result.get("output_path"),
                "sequence": sequence_result.get("output_path"),
            },
        }
