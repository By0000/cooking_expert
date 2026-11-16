"""
自定义任务扩展示例
演示如何添加新的预测任务类型
"""

from typing import Dict, Any
from tasks.base_task import PredictionTask
from tasks.task_registry import TaskRegistry
from models import ModelLoader
from core import RecipeProcessor
from config import AppConfig


class FlavorPredictionTask(PredictionTask):
    """口味预测任务 - 示例新任务类型"""

    def __init__(self, model: Any):
        super().__init__(model)

    def create_prompt(self, recipe: Dict[str, Any], step: str) -> str:
        return f"""
        你是一位有多年烹饪经验的烹饪大师，熟知各种烹饪相关知识。
        以下为一道菜谱的具体内容：
        {recipe}

        请根据以上所给的知识回答烹饪步骤："{step}"
        推理出需要的具体口味描述（如：微甜、偏咸、微辣等）。
        你需要从以下思维方式进行思考：
        食材特性->烹饪方法->调味品搭配->最终的口味。

        请记住，你应该输出精细化处理好后的步骤，应该包含具体的口味描述。
        不要添加任何解释或说明，直接返回修改后的烹饪步骤。
        """


def demo_custom_task():
    """演示如何使用自定义任务"""
    
    # 加载模型和配置
    config = AppConfig()
    model = ModelLoader.load_model("tongyi", model_name="qwen-max", temperature=0.7)
    
    # 创建食谱处理器
    processor = RecipeProcessor(model, config)
    
    # 注册新的任务类型
    processor.task_registry.register_task("flavor", FlavorPredictionTask)
    
    # 示例菜谱
    recipe = {
        "name": "糖醋排骨",
        "ingredients": ["排骨", "糖", "醋", "生抽", "老抽", "料酒"],
        "steps": [
            "排骨焯水备用",
            "热锅下糖炒糖色",
            "下排骨翻炒上色",
            "加入调料调味",
            "焖煮收汁即可"
        ]
    }
    
    print("=== 自定义任务扩展演示 ===")
    print(f"已注册的任务类型: {processor.task_registry.get_supported_tasks()}")
    
    # 注意：这里只是演示注册功能
    # 实际使用还需要在TaskClassifier中添加对新任务的分类逻辑
    print("\n如需完整支持新任务，还需要：")
    print("1. 在TaskClassifier的分类提示词中添加新任务类型")
    print("2. 更新TaskRegistry的优先级顺序")
    print("3. 可选：在AppConfig中添加相关配置")


if __name__ == "__main__":
    demo_custom_task() 