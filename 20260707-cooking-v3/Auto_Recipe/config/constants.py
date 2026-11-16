"""
固定枚举集中管理。

设计原则：所有交给 LLM 自由发挥就会发散的分类（形状、标签维度、阶段），
都在这里写成硬编码常量，Prompt 里引用这些常量而不是让模型自己造词——
这样不同菜谱之间的标签/形状才能被跨菜谱检索和比较（这是图谱项目的核心诉求）。

后续如果要把某个环节升级成 Agent 自主决策（例如让 Agent 自己扩展 shape_list），
只需要把这里的常量换成一个可由 review 阶段写回的动态配置源，
上层调用方式不需要变。
"""

# 阶段3 形状精细化任务使用，对齐黄江勇项目 AppConfig.shape_list
SHAPE_LIST = [
    "块状", "片状", "丁状", "条状", "末状", "丝状", "段状", "粒状", "泥状",
]

# 阶段3 步骤分类任务类别，对齐黄江勇项目 TaskClassifier 的判断标准表
# 优先级：数组靠前的类别优先被选中处理（同一步骤命中多个类别时只精细化一种）
TASK_PRIORITY = ["shape", "temperature", "time", "ingredient_amount"]

# 阶段4a L1标签抽取使用，固定维度防止 LLM 发散出新维度
TAG_DIMENSIONS = ["菜系", "口味", "技法", "场景", "难度"]

# 阶段4b L2阶段划分使用，对齐 v3 项目 prompt_engine.py 的三阶段模型
PHASE_DEFINITIONS = [
    {"name": "备菜", "ord": 1, "description": "原料清洗、切配、预处理"},
    {"name": "烹调", "ord": 2, "description": "加热烹制、翻炒煎炸、调味入味的过程"},
    {"name": "美化", "ord": 3, "description": "装盘、点缀、摆盘"},
]

# 食材/状态节点的分类枚举，对齐 v3 项目 write_steps 的 input_state/output_state.category
STATE_CATEGORIES = ["ingredient", "seasoning", "intermediate"]
