"""
Flask 应用入口

食谱 DAG 调度系统的 REST API 服务器。
"""

import logging
import os
from pathlib import Path

from flask import Flask, jsonify, request
from flask_cors import CORS
from api.routes import experiments_bp, pipeline_bp

# 配置日志
log_dir = Path(__file__).parent.parent / "outputs" / "logs"
log_dir.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(log_dir / "api.log", encoding="utf-8")
    ]
)
logger = logging.getLogger(__name__)


def create_app(config_name: str | None = None) -> Flask:
    """
    Flask 应用工厂函数

    Args:
        config_name: 配置名称（'development', 'production', 等）

    Returns:
        配置好的 Flask 应用实例
    """
    app = Flask(__name__, static_folder=None)

    # 基础配置
    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev-secret-key-change-in-production"),
        JSON_AS_ASCII=False,  # 支持中文 JSON
        JSONIFY_PRETTYPRINT_REGULAR=True,
    )

    # 根据环境配置
    if config_name == "production":
        app.config["DEBUG"] = False
    else:
        app.config["DEBUG"] = True

    # 启用 CORS（允许前端跨域访问）
    CORS(app, resources={
        r"/api/*": {
            "origins": ["http://localhost:5173", "http://localhost:3000", "http://127.0.0.1:5173"],
            "methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
            "allow_headers": ["Content-Type", "Authorization"],
        }
    })

    # 注册蓝图
    app.register_blueprint(pipeline_bp)
    app.register_blueprint(experiments_bp)

    # 根路由
    @app.route("/")
    def index():
        """API 根路径，返回服务信息"""
        return jsonify({
            "name": "Recipe DAG Pipeline API",
            "version": "1.0.0",
            "status": "running",
            "endpoints": {
                "pipeline": "/api/v1/pipeline/*",
                "experiments": "/api/v1/experiments/*",
                "health": "/api/v1/pipeline/health",
            }
        })

    # 健康检查
    @app.route("/health")
    def health():
        """健康检查端点"""
        return jsonify({"status": "healthy", "service": "recipe-dag-api"})

    # 错误处理
    @app.errorhandler(404)
    def not_found(error):
        return jsonify({"success": False, "message": "Endpoint not found"}), 404

    @app.errorhandler(500)
    def internal_error(error):
        logger.error(f"Internal server error: {error}")
        return jsonify({"success": False, "message": "Internal server error"}), 500

    # 请求日志
    @app.before_request
    def log_request():
        logger.info(f"Request: {request.method} {request.path}")

    @app.after_request
    def log_response(response):
        logger.info(f"Response: {response.status_code}")
        return response

    logger.info("Flask application created successfully")
    return app


def main():
    """主函数：启动开发服务器"""
    # 从环境变量获取配置
    config_name = os.environ.get("FLASK_ENV", "development")
    host = os.environ.get("FLASK_HOST", "0.0.0.0")
    port = int(os.environ.get("FLASK_PORT", 5003))

    app = create_app(config_name)

    logger.info(f"Starting Flask server on {host}:{port}")
    app.run(host=host, port=port, debug=(config_name == "development"))


if __name__ == "__main__":
    main()
