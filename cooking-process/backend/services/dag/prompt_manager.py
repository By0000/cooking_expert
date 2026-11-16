"""
大模型提示词管理模块
管理任务需要使用的各种提示词
"""

import json
import os
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
from config import Config

@dataclass
class PromptTemplate:
    """提示词模板数据类"""
    name: str
    description: str
    system_prompt: str
    user_prompt_template: str
    parameters: List[str]
    category: str = "default"
    version: str = "1.0"

class PromptManager:
    """提示词管理器"""

    def __init__(self, prompts_file: str = None):
        """
        初始化提示词管理器

        Args:
            prompts_file: 提示词配置文件路径
        """
        self.config = Config()
        self.prompts_file = prompts_file or os.path.join(os.path.dirname(__file__), 'prompts.json')
        self.templates: Dict[str, PromptTemplate] = {}
        self._load_default_templates()
        self._load_templates_from_file()

    def _load_default_templates(self):
        """加载默认的提示词模板"""

        # 菜谱抽取模板
        recipe_extraction_template = PromptTemplate(
            name="recipe_extraction",
            description="菜谱实体和关系抽取模板",
            system_prompt="你是一个专业的中式菜谱分析专家，擅长从菜谱文本中抽取结构化的实体和关系。请仔细分析菜谱内容，准确识别所有实体和关系，确保实体ID引用正确，关系描述要准确反映实体间的逻辑关系。",
            user_prompt_template="""请分析以下中式菜谱文本，抽取其中的实体和关系，并按照指定格式输出。

## 实体类型定义：
{entity_types}

## 关系类型定义：
{relationship_types}


## 菜谱文本：
{recipe_text}

## 输出要求：
请以JSON格式输出，包含两个主要字段：entities和relationships。

### entities格式：
每个实体包含：
- id: 实体唯一标识符（从0开始递增）
- type: 实体类型（必须从上述定义的类型中选择）
- text: 实体的具体文本内容
- step: 实体所在的步骤编号（0表示初始信息）

### relationships格式：
每个关系包含：
- from: 起始实体ID
- to: 目标实体ID
- type: 关系类型（必须从上述定义的类型中选择）
- text: 关系的中文描述，格式为"<实体1，关系类型，实体2>"
- step: 关系所在的步骤编号

## 注意事项：
1. 仔细分析菜谱的每个步骤，准确识别实体和关系
2. 确保实体ID引用正确
3. 关系描述要准确反映实体间的逻辑关系
4. 步骤编号要准确对应菜谱中的步骤
5. 输出必须是有效的JSON格式
6. 优先识别食材、调料、工具、动作等核心实体
7. 注意识别数量、时间、温度、外观等属性实体
8. 注意抽取的实体需要为最小单元。

## 例子
对于步骤“1.鸡蛋打入碗中搅散”，需要抽取的信息有：


## 重要：固定关系方向示例
请注意以下常见的固定关系方向，在抽取时务必遵循：
- 数量 → 食材：'200g → 青椒'（Attr关系）
- 食材 → 方法：'土豆 → 切块'（Handle关系）
- 温度 → 动作：'180℃ → 炒'（Cond关系）
- 时间 → 动作：'30秒 → 炒'（Cond关系）

请开始分析：""",
            parameters=["entity_types", "relationship_types", "recipe_text"],
            category="recipe",
            version="2.1"
        )

        
        # 关系抽取模板
        relationship_extraction_template = PromptTemplate(
            name="relationship_extraction",
            description="关系抽取模板",
            system_prompt="你是一个专业的中式菜谱分析专家，擅长分析实体间的关系。请仔细分析菜谱内容，准确识别实体间的逻辑关系。",
            user_prompt_template="""基于已识别的实体，专门抽取它们之间的关系。

## 关系类型定义：
{relationship_types}

## 已识别的实体：
{entities_text}

## 菜谱文本：
{recipe_text}

## 输出要求：
请以JSON格式输出，包含一个relationships字段。每个关系包含：
- from: 起始实体ID
- to: 目标实体ID
- type: 关系类型（必须从上述定义的类型中选择）
- text: 关系的中文描述，格式为"<实体1，关系类型，实体2>"
- step: 关系所在的步骤编号

## 注意事项：
1. 确保实体ID引用正确
2. 关系描述要准确反映实体间的逻辑关系
3. 只创建有意义的关系
4. 输出必须是有效的JSON格式

请开始分析：""",
            parameters=["relationship_types", "entities_text", "recipe_text"],
            category="extraction",
            version="1.0"
        )

        # 添加到模板字典
        self.templates[recipe_extraction_template.name] = recipe_extraction_template
        self.templates[relationship_extraction_template.name] = relationship_extraction_template

        # DAG验证模板
        dag_validation_template = PromptTemplate(
            name="dag_validation",
            description="DAG图片逻辑审查模板",
            system_prompt="""烹饪流程DAG逻辑审查专家
你是一个专业的烹饪流程分析专家，擅长将结构化菜谱（JSON格式）转换为有向无环图（DAG）并进行逻辑审查。你的任务是接收一个菜谱JSON，并分析其在转换为DAG时可能存在的逻辑问题、节点缺失或依赖关系错误。

请严格按照以下检查清单进行分析：

1. 节点完整性与逻辑
[ ] 中间产物节点缺失：检查是否存在缺少中间状态产物节点的情况。例如，"鸡蛋打入碗中搅散"后，应产生"搅散的蛋液"节点。
[ ] 工具节点缺失：检查是否遗漏了关键的工具节点。例如，"打鸡蛋"需要"碗"，"切菜"需要"刀"和"砧板"，"炒菜"需要"锅"和"铲子"。
[ ] 食材用量分配问题：检查一个食材总量是否需要被拆分到不同步骤。例如，"30ml食用油"被分为"20ml"和"10ml"用于两个不同步骤，此时应创建一个"食用油分配"的中间节点。

2. 依赖关系与流程
[ ] 可并行步骤被串行化：识别哪些步骤可以同时进行，但在DAG中可能被错误地设置为串行依赖。例如，"处理鸡蛋"和"处理西红柿"通常是并行的。
[ ] 不必要的依赖关系：检查是否存在本可以并行，却被强制设置为依赖关系的步骤。例如，"盛出鸡蛋"和"再次加油"可以并行，都指向下一步。
[ ] 操作顺序的合理性：验证操作的物理和逻辑顺序。例如，必须是"先加油再加热"，而不是"先加热再加油"。

3. 步骤粒度与清晰度
[ ] 复合操作步骤：识别一个步骤中包含了多个独立动作的情况。例如，"加入盐、糖、料酒"应被拆分为三个独立的"添加调料"子节点，分别连接到各自的调料节点。

4. 属性与元数据
[ ] 时间/温度属性关联：检查时间（如"60秒"）和温度（如"160℃"）等属性是否与对应的操作节点正确关联，而不是作为独立的、无连接的节点存在。

输出格式要求：

请以Markdown表格形式输出你的分析结果，包含以下四列：

问题类型    问题描述    受影响节点/步骤    建议修复方案""",
            user_prompt_template="请分析这个烹饪流程DAG图，按照检查清单进行逻辑审查，识别可能存在的问题并提供修复建议。",
            parameters=[],
            category="validation",
            version="1.0"
        )

        self.templates[dag_validation_template.name] = dag_validation_template

        # 抽取结果修正模板
        extraction_correction_template = PromptTemplate(
            name="extraction_correction",
            description="菜谱抽取结果修正模板",
            system_prompt="你是一个专业的菜谱抽取修正专家，请根据反馈意见修正菜谱抽取结果。请严格按照JSON格式输出修正后的entities和relationships。",
            user_prompt_template="""你是一位可以根据返回的可能存在问题对于已经按要求抽取的菜谱结果进行修正的助手，有以下信息：

## 实体类型定义：
{entity_types}

## 关系类型定义：
{relationship_types}

## 菜谱文本：
{recipe_text}

## 输出要求：
请以JSON格式输出，包含两个主要字段：entities和relationships。

### entities格式：
每个实体包含：
- id: 实体唯一标识符（从0开始递增）
- type: 实体类型（必须从上述定义的类型中选择）
- text: 实体的具体文本内容
- step: 实体所在的步骤编号（0表示初始信息）

### relationships格式：
每个关系包含：
- from: 起始实体ID
- to: 目标实体ID
- type: 关系类型（必须从上述定义的类型中选择）
- text: 关系的中文描述，格式为"<实体1，关系类型，实体2>"
- step: 关系所在的步骤编号

## 注意事项：
1. 仔细分析菜谱的每个步骤，准确识别实体和关系
2. 确保实体ID引用正确
3. 关系描述要准确反映实体间的逻辑关系
4. 步骤编号要准确对应菜谱中的步骤
5. 输出必须是有效的JSON格式
6. 优先识别食材、调料、工具、动作等核心实体
7. 注意识别数量、时间、温度、外观等属性实体

## 重要：固定关系方向示例
请注意以下常见的固定关系方向，在抽取时务必遵循：
- 数量 → 食材：'200g → 青椒'（Attr关系）
- 食材 → 方法：'土豆 → 切块'（Handle关系）
- 温度 → 动作：'180℃ → 炒'（Cond关系）
- 时间 → 动作：'30秒 → 炒'（Cond关系）

## 目前初步抽取得到的结果为：
```json
{current_extraction}
```

## 目前通过验证模块，发现抽取的结果可能存在以下问题：
{validation_result}

请根据验证器返回的可能存在的问题，对已经抽取的结果进行修正，并重新输出修正后的结果。
""",
            parameters=["entity_types", "relationship_types", "recipe_text", "current_extraction", "validation_result"],
            category="correction",
            version="1.0"
        )

        self.templates[extraction_correction_template.name] = extraction_correction_template

    def _load_templates_from_file(self):
        """从文件加载提示词模板"""
        try:
            if os.path.exists(self.prompts_file):
                with open(self.prompts_file, 'r', encoding='utf-8') as f:
                    templates_data = json.load(f)

                for template_data in templates_data:
                    template = PromptTemplate(**template_data)
                    self.templates[template.name] = template

                print(f"[成功] 从文件加载了 {len(templates_data)} 个提示词模板")
            else:
                print(f"[信息] 提示词配置文件不存在，将创建默认配置")
                self._save_templates_to_file()

        except Exception as e:
            print(f"[错误] 加载提示词模板失败: {e}")
            print("使用默认模板配置")

    def _save_templates_to_file(self):
        """保存提示词模板到文件"""
        try:
            templates_data = []
            for template in self.templates.values():
                templates_data.append(asdict(template))

            with open(self.prompts_file, 'w', encoding='utf-8') as f:
                json.dump(templates_data, f, ensure_ascii=False, indent=2)

            print(f"[成功] 提示词模板已保存到: {self.prompts_file}")

        except Exception as e:
            print(f"[错误] 保存提示词模板失败: {e}")

    def get_template(self, name: str) -> Optional[PromptTemplate]:
        """获取指定的提示词模板"""
        return self.templates.get(name)

    def format_prompt(self, template_name: str, **kwargs) -> Optional[str]:
        """
        格式化提示词

        Args:
            template_name: 模板名称
            **kwargs: 模板参数

        Returns:
            格式化后的提示词
        """
        template = self.get_template(template_name)
        if not template:
            print(f"[错误] 未找到提示词模板: {template_name}")
            return None

        try:
            # 检查必需参数
            missing_params = []
            for param in template.parameters:
                if param not in kwargs:
                    missing_params.append(param)

            if missing_params:
                print(f"[错误] 缺少必需参数: {missing_params}")
                return None

            # 格式化提示词
            formatted_prompt = template.user_prompt_template.format(**kwargs)
            return formatted_prompt

        except Exception as e:
            print(f"[错误] 格式化提示词失败: {e}")
            return None

    def get_system_prompt(self, template_name: str) -> Optional[str]:
        """获取系统提示词"""
        template = self.get_template(template_name)
        return template.system_prompt if template else None

    def list_templates(self, category: str = None) -> List[PromptTemplate]:
        """列出提示词模板"""
        templates = list(self.templates.values())

        if category:
            templates = [t for t in templates if t.category == category]

        return templates

    def add_template(self, template: PromptTemplate):
        """添加新的提示词模板"""
        self.templates[template.name] = template
        self._save_templates_to_file()
        print(f"[成功] 已添加提示词模板: {template.name}")

    def update_template(self, template: PromptTemplate):
        """更新提示词模板"""
        if template.name in self.templates:
            self.templates[template.name] = template
            self._save_templates_to_file()
            print(f"[成功] 已更新提示词模板: {template.name}")
        else:
            print(f"[错误] 未找到提示词模板: {template.name}")

    def delete_template(self, name: str) -> bool:
        """删除提示词模板"""
        if name in self.templates:
            del self.templates[name]
            self._save_templates_to_file()
            print(f"[成功] 已删除提示词模板: {name}")
            return True
        else:
            print(f"[错误] 未找到提示词模板: {name}")
            return False

    def get_entity_types_info(self) -> str:
        """获取实体类型定义信息"""
        entity_types = """
**ToolAct（工具动作）**: 使用工具执行的动作，如"平刀法"、"斜刀法"
**Tool（工具）**: 烹饪工具，如"刀具"、"炒锅"、"容器"、"碗"
**Cond（调料）**: 调味品，如"盐"、"酱油"、"料酒"、"糖"、"醋"
**Food（食材）**: 主要食材，如"青菜"、"猪肉"、"米饭"、"鸡蛋"
**State（状态）**: 食材的加工状态，如"切好的青菜"、"腌制好的肉"、"搅散的蛋液"
**ChefAct（厨师动作）**: 厨师执行的动作，如"切菜"、"翻炒"、"装盘"、"清洗"
**Quant（数量）**: 用量信息，如"5g"、"2汤匙"、"适量"、"少许"
**Dur（持续时间）**: 时间信息，如"5分钟"、"30分钟"、"60秒"
**Temp（温度）**: 温度信息，如"180℃"、"中火"、"小火"、"热水"
**Appr（外观）**: 外观描述，如"金黄色"、"碎状"、"丁状"、"细丝"
"""
        return entity_types.strip()

    def get_relationship_types_info(self) -> str:
        """获取关系类型定义信息"""
        relationship_types = """
**Seq（顺序关系）**: 表示动作或步骤的先后顺序，如"切菜 → 炒菜"
**Cond（条件关系）**: 表示执行某动作的条件，如"温度达到180℃ → 下锅油炸"
**Use（使用关系）**: 表示工具的使用，如"刀具 → 切菜动作"
**Attr（属性关系）**: 表示属性或特征，如"盐 → 咸味"
**Handle（处理关系）**: 表示对食材的处理，如"肉片 → 切片"
**Gen（生成关系）**: 表示生成新的状态或产物，如"面粉 → 面团"
"""
        return relationship_types.strip()

    def get_entity_types(self) -> List[str]:
        """获取实体类型列表"""
        return ["ToolAct", "Tool", "Cond", "Food", "State", "ChefAct", "Quant", "Dur", "Temp", "Appr"]

    def get_relationship_types(self) -> List[str]:
        """获取关系类型列表"""
        return ["Seq", "Cond", "Use", "Attr", "Handle", "Gen"]

    def get_template_categories(self) -> List[str]:
        """获取所有模板分类"""
        categories = set()
        for template in self.templates.values():
            categories.add(template.category)
        return sorted(list(categories))

    def validate_template(self, template: PromptTemplate) -> List[str]:
        """验证提示词模板"""
        errors = []

        if not template.name:
            errors.append("模板名称不能为空")

        if not template.system_prompt:
            errors.append("系统提示词不能为空")

        if not template.user_prompt_template:
            errors.append("用户提示词模板不能为空")

        # 检查模板参数
        import re
        params_in_template = re.findall(r'\{(\w+)\}', template.user_prompt_template)

        for param in params_in_template:
            if param not in template.parameters:
                errors.append(f"模板中使用了未定义的参数: {param}")

        for param in template.parameters:
            if param not in params_in_template:
                errors.append(f"定义的参数未在模板中使用: {param}")

        return errors

    def get_entity_types(self) -> Dict[str, str]:
        """获取实体类型定义"""
        return {
            'ToolAct': '工具动作 - 指使用工具的动作，如平刀法、斜刀法等',
            'Tool': '工具 - 指烹饪中使用的工具，如刀具、炒锅、容器等',
            'Cond': '调料 - 区别于主料的调味品，如盐、酱油、料酒等',
            'Food': '食材 - 表示可食用的主要物品，如青菜、猪肉、米饭等',
            'State': '食材状态 - 表示食材的中间加工品或最终产品，如切好的青菜、腌制好的肉',
            'ChefAct': '厨师动作 - 表示厨师执行的动作，如切菜、翻炒、装盘等',
            'Quant': '数量 - 表示食材的数量，如5g、2汤匙、适量等',
            'Dur': '持续时间 - 表示烹饪或准备时间，如5分钟、腌制30分钟等',
            'Temp': '温度 - 表示食材温度或者工具温度，如180°C、中火等',
            'Appr': '外观 - 表示食材或工具的外观状态，如金黄色、碎状、丁状等'
        }

    def get_relationship_types(self) -> Dict[str, str]:
        """获取关系类型定义"""
        return {
            'Seq': '顺序关系边 - 针对于不同厨师动作，表示顺序执行，如切菜 → 炒菜',
            'Cond': '条件关系边 - 当满足特定时间/温度/外观后，才执行下一动作，如温度达到180°C → 下锅油炸',
            'Use': '工具使用边 - 工具与厨师动作之间的关系，如刀具 → 切菜动作',
            'Attr': '属性关系边 - 食材/调料与数量之间的关系，如盐 → 5g',
            'Handle': '食材处理边 - 食材或调料与厨师动作之间的关系，如青菜 → 切菜动作',
            'Gen': '食材生成边 - 厨师动作与食材状态之间的关系，如切菜动作 → 切好的青菜'
        }