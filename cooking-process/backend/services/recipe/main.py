import json
from typing import Dict, Any, Callable, Optional
from models import ModelLoader
from core import RecipeProcessor
from config import AppConfig
import logging

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def process_recipe_main(input_recipe: Dict[str, Any],
                       model_type: Optional[str] = None,
                       model_name: Optional[str] = None,
                       temperature: float = 0.7) -> Dict[str, Any]:
    """主函数，处理输入的菜谱"""
    # 加载配置
    config = AppConfig()

    # 加载模型
    model = ModelLoader.load_model(model_type, model_name=model_name, temperature=temperature)

    # 创建食谱处理器
    processor = RecipeProcessor(model, config)

    # 处理菜谱
    processed_recipe = processor.process_recipe(input_recipe)

    return processed_recipe


def process_recipe_streaming_main(input_recipe: Dict[str, Any],
                                  on_progress: Optional[Callable] = None,
                                  model_type: Optional[str] = None,
                                  model_name: Optional[str] = None,
                                  temperature: float = 0.7) -> Dict[str, Any]:
    """流式处理菜谱，通过回调函数实时推送处理进度"""
    config = AppConfig()
    model = ModelLoader.load_model(model_type, model_name=model_name, temperature=temperature)
    processor = RecipeProcessor(model, config)
    processed_recipe = processor.process_recipe_streaming(input_recipe, on_progress=on_progress)
    return processed_recipe


# 示例使用
if __name__ == "__main__":
    # 示例菜谱
    recipe = {
        "name": "炒青菜",
        "ingredients": ["青菜", "蒜", "食用油", "盐"],
        "steps": [
            "将青菜洗净后切成段",
            "蒜剥皮切成蒜末",
            "锅中热油，放入蒜末爆香",
            "大火翻炒青菜一会儿",
            "加适量盐调味即可"
        ]
    }

    # 处理菜谱
    processed_recipe = process_recipe_main(recipe)

    # 输出处理结果
    print("原始菜谱:")
    print(json.dumps(recipe, ensure_ascii=False, indent=2))
    print("\n处理后菜谱:")
    print(json.dumps(processed_recipe, ensure_ascii=False, indent=2))
