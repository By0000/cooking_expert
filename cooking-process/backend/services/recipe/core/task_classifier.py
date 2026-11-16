from typing import Dict, Any, List
from utils.json_utils import safe_json_parse


class TaskClassifier:
    """任务分类器，使用大模型对烹饪步骤进行分类"""

    def __init__(self, model: Any):
        self.model = model

    def classify_task(self, recipe: Dict[str, Any], step: str) -> Dict[str, Any]:
        """让模型判断当前任务类型"""

        prompt = f"""
        ## 角色定义
        你是一位专业菜谱分析员，需要精准识别烹饪步骤的任务类别并判断是否需要进行精细化处理。

        ## 输入数据
        待分析菜谱：{recipe}
        待判断步骤：{step}

        ## 判断标准表

        | 任务类别符号         | 任务类别           | 任务类别判断依据             |   需要处理的依据
        |--------------|-----------------------|--------------------|---------------------
        | shape        | 食材形状预处理         | 是否涉及到对于食材刀工处理，如切、剁等 |  没有涉及到具体的食材形状，如块状、片、切丁等|
        | temperature  | 烹饪温度               | 涉及加热烹饪过程（如煎炒烹炸等）| 没有涉及到具体的烹饪温度，或者使用模糊的描述如"大火"、"文火"等|
        | time         | 烹饪时间               | 涉及定时烹饪操作               |没有涉及到具体的烹饪时间，或者使用模糊的描述如"一会儿"等|
        | ingredient_amount  | 调味品数量       | 是否涉及到调味品。              |没有涉及到具体的调味品数量，或者使用模糊的描述如"适量"等|
        | other         | 其它                  | 不在以上任务类别中的。          |不需要处理|

        根据以上的判断依，请你判断步骤是否需要处理，并返回如下格式的JSON：
        {{
            "step": "步骤内容",
            "task_category": ["分类1", "分类2", ...],
            "need_processing": true或false
        }}

        ## 输出要求
        1. 多标签识别：单个步骤可能符合多个分类（如同时涉及温度和时间）
        2. 响应格式：严格按以下json格式模板输出
        3. 示例参考：
        {{
            "step": "大火烤制一会儿",
            "task_category": ["temperature", "time"],
            "need_processing": true
        }}
        """

        try:
            response = self.model.invoke(prompt)
            default_result = {"step": step, "task_category": ["other"], "need_processing": False}
            result = safe_json_parse(response.content, default=default_result)
            return result
        except Exception as e:
            print(f"分类任务时发生错误: {e}")
            return {"step": step, "task_category": ["other"], "need_processing": False} 