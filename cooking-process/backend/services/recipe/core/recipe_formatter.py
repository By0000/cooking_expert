import json
import re
from typing import Dict, Any
from utils.json_utils import safe_json_parse


class RecipeFormatter:
    """食谱格式化器，负责标准化处理食谱数据"""
    
    def __init__(self, model: Any):
        self.model = model
    
    def format_recipe(self, recipe: Dict[str, Any]) -> Dict[str, Any]:
        """让模型对于食谱数据进行标注化整理"""

        prompt = f"""
        你是一位专业的菜谱结构化工程师，请将用户提供的菜谱内容按照以下JSON Schema规范进行标准化处理：

        recipe: {{
            "name": "菜谱名称", 
            "ingredients": ["食材1", "食材2", ...], 
            "steps": ["步骤1", "步骤2", ...]
            }}
        
        处理要求如下：
        
        - 严格遵循JSON格式输出
        - 所有字段必须完整保留，缺失信息用空值填充
        - 食材和步骤应保持与原文相同的顺序
        - 不添加任何额外解释或文本
        - 使用用户的语言输出
        - 保留原始菜谱中的计量单位和烹饪术语
        - 仅仅只需要输出最后的结果即可

        请开始处理用户提供的菜谱{recipe}。
        """

        try:
            response = self.model.invoke(prompt)
            standardized_recipe = safe_json_parse(response.content, default=recipe)
            return standardized_recipe

        except Exception as e:
            print(f"食谱标准化整理发生错误: {e}")
            return recipe  # 如果处理失败，返回原始食谱 