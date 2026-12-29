请将以下菜谱内容标准化为规定的JSON结构。

## 原始菜谱内容
{raw_text}

## 已知线索（如果为空则忽略，不要凭空编造）
菜名线索：{hint_name}
食材线索：{hint_ingredients}
步骤线索：{hint_steps}

## 输出JSON Schema
{{
  "name": "菜谱名称",
  "ingredients": [
    {{"name": "食材名（不含用量单位）", "amount": 数字或null, "unit": "g/ml/个/适量等", "category": "{categories}"}}
  ],
  "steps": ["步骤1原文", "步骤2原文", ...]
}}

## 处理要求
1. ingredients 中 category 字段：主料/辅料等可食用食材填 "ingredient"，盐/糖/酱油等调味品填 "seasoning"，
   不确定时填 "ingredient"。
2. amount 无法确定具体数字时（如"适量"、"少许"），amount 填 null，unit 保留原文描述。
3. steps 保持原文语义和顺序，仅做基础清洗（去除多余空格、编号），不要在这一步改写烹饪细节。
4. 严格只输出JSON本身，不要添加解释、不要使用代码块标记。
