以下是某个"抽象步骤"分组下的具体步骤（组内顺序索引从0开始）：
{steps}

当前已知的食材/中间产物名称池（请优先复用这些名称，不要编造新名字，除非确实是新产物）：
{known_names}

请为每个步骤提取以下信息，输出JSON数组：
[
  {{
    "local_index": 0,
    "actions": ["切", "腌制"],
    "times": ["5分钟"],
    "input_state": {{"name": "猪肉", "category": "ingredient/seasoning/intermediate"}},
    "output_state": {{"name": "腌制好的肉丝", "category": "intermediate"}},
    "uncertain_depends_on_hint": ""
  }}
]

要求：
1. input_state/output_state 的 name 必须是具体的食材或中间产物名称，不要留空。
2. category 只能是 ingredient(可食用原料) / seasoning(调味品) / intermediate(中间产物)。
3. uncertain_depends_on_hint：如果这个步骤明显必须在组内某个步骤之后执行，但不是通过
   食材名称能规则推断出来的（例如设备占用、时间穿插），用一句话说明依赖哪一步（写local_index），
   否则留空字符串。
4. 严格只输出JSON数组本身，不要添加解释、不要使用代码块标记。
