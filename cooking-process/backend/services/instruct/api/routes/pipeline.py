"""
流水线路由模块

提供流水线相关的 REST API 端点。
"""

import logging
from typing import Any, Dict

from flask import Blueprint, jsonify, request
from api.services.pipeline_service import PipelineService

# 创建蓝图
pipeline_bp = Blueprint("pipeline", __name__, url_prefix="/api/v1/pipeline")

# 配置日志
logger = logging.getLogger(__name__)


def _make_success_response(data: Any, message: str = "Success") -> Dict[str, Any]:
    """构造成功响应"""
    return {"success": True, "message": message, "data": data}


def _make_error_response(message: str, details: str = None) -> Dict[str, Any]:
    """构造错误响应"""
    response = {"success": False, "message": message}
    if details:
        response["details"] = details
    return response


@pipeline_bp.route("/preprocess", methods=["POST"])
def preprocess():
    """
    预处理接口：raw_dag_v1 → sched_dag_v1

    请求体:
    {
        "raw_dag": { ... },  // raw_dag_v1 格式
        "save": true         // 可选，是否保存文件，默认 true
    }

    响应:
    {
        "success": true,
        "data": {
            "sched_dag": { ... },
            "stats": { ... }
        },
        "output_path": "..."
    }
    """
    try:
        # 解析请求
        payload = request.get_json()
        if not payload:
            return jsonify(_make_error_response("Invalid request: missing JSON body")), 400

        raw_dag = payload.get("raw_dag")
        if not raw_dag:
            return jsonify(_make_error_response("Missing required field: raw_dag")), 400

        save = payload.get("save", True)

        # 执行预处理
        result = PipelineService.preprocess(raw_dag, save=save)

        logger.info(f"Preprocess completed for recipe_id={raw_dag.get('recipe_id')}")

        return jsonify(_make_success_response(result)), 200

    except ValueError as e:
        logger.error(f"Validation error in preprocess: {e}")
        return jsonify(_make_error_response("Validation error", str(e))), 400
    except Exception as e:
        logger.error(f"Unexpected error in preprocess: {e}", exc_info=True)
        return jsonify(_make_error_response("Internal server error", str(e))), 500


@pipeline_bp.route("/schedule", methods=["POST"])
def schedule():
    """
    调度接口：sched_dag_v1 → schedule_exec_v1

    请求体:
    {
        "sched_dag": { ... },  // sched_dag_v1 格式
        "constraints": {
            "M": 3,            // 可选，默认 3
            "K": { ... }       // 可选，默认
        },
        "save": true           // 可选，是否保存文件，默认 true
    }

    响应:
    {
        "success": true,
        "data": {
            "schedule_exec": { ... },
            "stats": { ... }
        },
        "output_path": "..."
    }
    """
    try:
        # 解析请求
        payload = request.get_json()
        if not payload:
            return jsonify(_make_error_response("Invalid request: missing JSON body")), 400

        sched_dag = payload.get("sched_dag")
        if not sched_dag:
            return jsonify(_make_error_response("Missing required field: sched_dag")), 400

        constraints = payload.get("constraints", {})
        M = constraints.get("M")
        K = constraints.get("K")
        save = payload.get("save", True)

        # 执行调度
        result = PipelineService.schedule(sched_dag, M=M, K=K, save=save)

        logger.info(f"Schedule completed for recipe_id={sched_dag.get('recipe_id')}")

        return jsonify(_make_success_response(result)), 200

    except ValueError as e:
        logger.error(f"Validation error in schedule: {e}")
        return jsonify(_make_error_response("Validation error", str(e))), 400
    except Exception as e:
        # 检查是否是调度异常
        error_type = type(e).__name__
        if error_type in ["SchedulingError", "ResourceDeadlockError"]:
            logger.error(f"Scheduling error: {e}")
            return jsonify(_make_error_response("Scheduling failed", str(e))), 400

        logger.error(f"Unexpected error in schedule: {e}", exc_info=True)
        return jsonify(_make_error_response("Internal server error", str(e))), 500


@pipeline_bp.route("/sequence", methods=["POST"])
def generate_sequence():
    """
    序列生成接口：schedule_exec_v1 + sched_dag_v1 → 函数指令

    请求体:
    {
        "sched_dag": { ... },
        "schedule_exec": { ... },
        "save": true         // 可选，是否保存文件，默认 true
    }

    响应:
    {
        "success": true,
        "data": {
            "sequence_text": "..."
        },
        "output_path": "..."
    }
    """
    try:
        # 解析请求
        payload = request.get_json()
        if not payload:
            return jsonify(_make_error_response("Invalid request: missing JSON body")), 400

        sched_dag = payload.get("sched_dag")
        schedule_exec = payload.get("schedule_exec")

        if not sched_dag:
            return jsonify(_make_error_response("Missing required field: sched_dag")), 400
        if not schedule_exec:
            return jsonify(_make_error_response("Missing required field: schedule_exec")), 400

        save = payload.get("save", True)

        # 执行序列生成
        result = PipelineService.generate_sequence(sched_dag, schedule_exec, save=save)

        logger.info(f"Sequence generation completed for recipe_id={sched_dag.get('recipe_id')}")

        return jsonify(_make_success_response(result)), 200

    except ValueError as e:
        logger.error(f"Validation error in sequence: {e}")
        return jsonify(_make_error_response("Validation error", str(e))), 400
    except Exception as e:
        logger.error(f"Unexpected error in sequence: {e}", exc_info=True)
        return jsonify(_make_error_response("Internal server error", str(e))), 500


@pipeline_bp.route("/full", methods=["POST"])
def run_full_pipeline():
    """
    完整流水线接口：raw_dag_v1 → sched_dag_v1 → schedule_exec_v1 → 函数指令

    请求体:
    {
        "raw_dag": { ... },
        "constraints": {
            "M": 3,
            "K": { ... }
        },
        "save": true         // 可选，是否保存文件，默认 true
    }

    响应:
    {
        "success": true,
        "data": {
            "sched_dag": { ... },
            "schedule_exec": { ... },
            "sequence_text": "...",
            "preprocess_stats": { ... },
            "schedule_stats": { ... },
            "constraints": { ... }
        },
        "output_paths": { ... }
    }
    """
    try:
        # 解析请求
        payload = request.get_json()
        if not payload:
            return jsonify(_make_error_response("Invalid request: missing JSON body")), 400

        raw_dag = payload.get("raw_dag")
        if not raw_dag:
            return jsonify(_make_error_response("Missing required field: raw_dag")), 400

        constraints = payload.get("constraints", {})
        M = constraints.get("M")
        K = constraints.get("K")
        save = payload.get("save", True)

        # 执行完整流水线
        result = PipelineService.run_full_pipeline(raw_dag, M=M, K=K, save=save)

        logger.info(f"Full pipeline completed for recipe_id={raw_dag.get('recipe_id')}")

        return jsonify(_make_success_response(result)), 200

    except ValueError as e:
        logger.error(f"Validation error in full pipeline: {e}")
        return jsonify(_make_error_response("Validation error", str(e))), 400
    except Exception as e:
        # 检查是否是调度异常
        error_type = type(e).__name__
        if error_type in ["SchedulingError", "ResourceDeadlockError"]:
            logger.error(f"Scheduling error in full pipeline: {e}")
            return jsonify(_make_error_response("Scheduling failed", str(e))), 400

        logger.error(f"Unexpected error in full pipeline: {e}", exc_info=True)
        return jsonify(_make_error_response("Internal server error", str(e))), 500


@pipeline_bp.route("/health", methods=["GET"])
def health():
    """健康检查端点"""
    return jsonify(_make_success_response({"status": "healthy"}, "Pipeline service is running")), 200
