import os
from langchain_community.chat_models import ChatTongyi
from langchain_core.callbacks import StreamingStdOutCallbackHandler
from typing import Any, Optional
import logging

logger = logging.getLogger(__name__)


class ModelLoader:
    """模型加载器类"""

    API_KEY_ENV = {
        "tongyi": "DASHSCOPE_API_KEY",
        "deepseek": "DEEPSEEK_API_KEY",
    }

    @classmethod
    def resolve_model_type(cls, model_type: Optional[str] = None) -> str:
        provider = (model_type or os.environ.get("RECIPE_LLM_PROVIDER") or "tongyi").strip().lower()
        if provider not in cls.API_KEY_ENV:
            raise ValueError(f"不支持的模型类型: {provider}")
        return provider

    @classmethod
    def get_api_key(cls, model_type: Optional[str] = None) -> Optional[str]:
        provider = cls.resolve_model_type(model_type)
        return os.environ.get(cls.API_KEY_ENV[provider])

    @classmethod
    def default_model_name(cls, provider: str, fallback: str) -> str:
        configured_provider = cls.resolve_model_type()
        if provider == configured_provider:
            return os.environ.get("RECIPE_LLM_MODEL") or fallback
        return fallback

    @staticmethod
    def load_tongyi_model(model_name: Optional[str] = None, temperature: float = 0.5,
                          streaming: bool = False) -> Any:
        """加载通义AI模型"""
        api_key = ModelLoader.get_api_key("tongyi")
        if not api_key:
            raise ValueError("请设置环境变量 DASHSCOPE_API_KEY")

        callbacks = [StreamingStdOutCallbackHandler()] if streaming else None

        # 创建模型实例
        model = ChatTongyi(
            model=model_name or ModelLoader.default_model_name("tongyi", "qwen-max"),
            temperature=temperature,
            api_key=api_key,
            streaming=streaming,
            callbacks=callbacks
        )

        return model

    @staticmethod
    def load_deepseek_model(model_name: Optional[str] = None, temperature: float = 0.5,
                            streaming: bool = False) -> Any:
        """Load DeepSeek through its OpenAI-compatible API."""
        api_key = ModelLoader.get_api_key("deepseek")
        if not api_key:
            raise ValueError("请设置环境变量 DEEPSEEK_API_KEY")

        # Import lazily so Tongyi-only installations do not require the OpenAI adapter.
        from langchain_openai import ChatOpenAI

        callbacks = [StreamingStdOutCallbackHandler()] if streaming else None
        return ChatOpenAI(
            model=model_name or ModelLoader.default_model_name("deepseek", "deepseek-chat"),
            temperature=temperature,
            api_key=api_key,
            base_url="https://api.deepseek.com",
            streaming=streaming,
            callbacks=callbacks,
        )

    @staticmethod
    def load_model(model_type: Optional[str] = None, **kwargs) -> Any:
        """根据模型类型加载不同的模型"""
        provider = ModelLoader.resolve_model_type(model_type)
        if provider == "tongyi":
            return ModelLoader.load_tongyi_model(**kwargs)
        if provider == "deepseek":
            return ModelLoader.load_deepseek_model(**kwargs)
        raise ValueError(f"不支持的模型类型: {provider}")

    @staticmethod
    def get_model_info(model: Any) -> dict:
        """获取模型信息"""
        if hasattr(model, 'model'):
            model_name = model.model
        elif hasattr(model, 'model_name'):
            model_name = model.model_name
        else:
            model_name = str(type(model).__name__)

        return {
            "model_name": model_name,
            "model_type": "ChatTongyi" if "tongyi" in str(type(model)).lower()
            else "ChatOpenAI" if "chatopenai" in str(type(model)).lower() else "Unknown",
            "temperature": getattr(model, 'temperature', None),
            "streaming": getattr(model, 'streaming', False)
        }
