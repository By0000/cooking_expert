"""Frozen enumerations used by migrated compiler rules."""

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
from cooking.cdm.phase_contract import PHASE_DEFINITIONS

# 食材/状态节点的分类枚举，对齐 v3 项目 write_steps 的 input_state/output_state.category
STATE_CATEGORIES = ["ingredient", "seasoning", "intermediate"]
