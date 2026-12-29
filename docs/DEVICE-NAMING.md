# CookingSystem 设备命名规范

## 正式名称与兼容输入

| 稳定 device_id | 正式 display_name | 适配器 | 历史名称与检索词 |
|---|---|---|---|
| btbu_robot | BTBU机械臂 | btbu | BTBU Robot Arm、BTBU Robot、BTBU、BTBU机器人、BTBU 机器人、BTBU炒菜机器人、北工商炒菜机器人、北工商机械臂、北工商、机械臂、炒菜机器人 |
| midea_steam_roast | 美的微蒸烤一体机 | midea | Midea Steam Roast、Midea、Midea 蒸烤箱、美的蒸烤箱、美的蒸烤一体机、美的微蒸烤、美的蒸烤设备、美的 |
| openfire_household | 家庭明火炒菜机 | openfire | OpenFire Household、OpenFire、家庭明火、家庭炒菜机、明火 |

## 获取与使用

唯一运行时目录位于 `cook-data-core/src/cook_data_core/devices.py`。Device 定义身份、显示名、适配器和别名。BY_ID 用于按稳定标识查找。display_name 在标识缺失或未登记时显示“未知设备”并附原标识或“未记录”。

专家系统和管理系统分别通过 8003、8004 的 `GET /api/devices` 返回相同的 devices 对象。键为稳定 ID，值包含 device_id、display_name、兼容字段 name、adapter 以及原有能力标记。name 与 display_name 相同。接口不下发旧别名列表。`GET /api/devices?q=Midea` 可检索旧名。

两套前端均请求同源 /api/devices。专家系统由 main.jsx 将目录传给设备库、执行中心、工艺和知识库页面。管理系统由 App.jsx 加载并传给总览及筛选器。`GET /api/kb/records?layer=device` 的行和详情 summary、设备图 graph 使用共享服务返回的 display_name。选择器提交 ID，统计按 ID 分组。模型提示同时列出正式名称与 ID，结构化参数仍取 ID。

## 数据与协议

- 搜索和历史导入使用 resolve_device 规范化大小写和连续空格后精确匹配。import_device 额外识别旧文件类型 robot、steam_roast。对话中的 mentioned_device 用于自然语言提及识别，不用于判定结构化设备 ID。
- 保留协议类型、枚举、函数、标签、参数、原文下载及文件内的原始字段。不可把未知标识按字符串前缀归入已知设备。不得用名称确定菜谱归属或替代来源修订。
- 展示元数据只出现在响应视图和界面中。原始资产、历史差异、内容哈希、审计文件、图节点和关系不随展示名变更。需要持久化业务内容时必须走已有修订与审计流程。

## 新增设备

先登记唯一稳定 ID、正式中文名、适配器与历史别名，检查别名冲突。单独完成协议契约、校验器、适配器、能力标记和准入测试后再开放使用。不得仅凭目录项开放派发。同步更新规范和跨系统测试，检查长名称、旧版文件读取、未知标识和筛选结果。常规改名只变更正式名称并将曾用名加入别名。

从根目录执行 `python scripts/check_device_naming.py` 检查当前显示文本。更多验收步骤见 [专项报告](DEVICE-NAMING-REPORT.md)。
