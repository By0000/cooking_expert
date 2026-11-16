from abc import ABC, abstractmethod
from typing import Any, Dict
from models.model_loader import ModelLoader
import logging

logger = logging.getLogger(__name__)


class PredictionTask(ABC):
    """预测任务抽象类"""

    def __init__(self, model: Any):
        self.model = model
        self.model_info = ModelLoader.get_model_info(model)

    @abstractmethod
    def create_prompt(self, recipe: Dict[str, Any], step: str) -> str:
        """创建提示词"""
        pass

    def extract_prediction(self, response: str) -> str:
        """从模型响应中提取预测结果"""
        # 默认实现直接返回模型响应
        return response.strip()

    def predict(self, recipe: Dict[str, Any], step: str) -> str:
        """执行预测"""
        recipe_name = recipe.get('name', 'unknown_recipe')
        task_type = self.__class__.__name__

        try:
            # 创建提示词
            prompt = self.create_prompt(recipe, step)

            # 获取模型预测结果
            response = self.model.invoke(prompt)
            response_content = response.content if hasattr(response, 'content') else str(response)

            # 提取预测结果
            processed_step = self.extract_prediction(response_content)

            return processed_step

        except Exception as e:
            logger.error(f"预测时发生错误: {e}")
            return step  # 如果预测失败，返回原始步骤
