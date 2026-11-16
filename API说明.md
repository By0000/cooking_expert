# CulinaryMaster API 说明

本文只说明菜谱输入与流水线最终输出两个接口环节。默认服务地址为本机地址；跨机器部署时请替换为实际地址，并配置网络访问与鉴权。

## 输入接口：菜谱精细化

- 方法：`POST`
- 地址：`http://127.0.0.1:5001/api/process`
- 请求类型：`application/json`
- 返回类型：`text/event-stream`（SSE）

接口接收未经精细化的菜名、食材和步骤。模型服务商和 API Key 在服务端配置；`model_type`、`model_name` 可选，省略时使用服务端默认设置。

请求示例：

```json
{
  "recipe": {
    "name": "番茄炒鸡蛋",
    "ingredients": [
      "200g番茄",
      "150g鸡蛋",
      "20ml食用油",
      "3g盐",
      "2g白砂糖",
      "10g葱花"
    ],
    "steps": [
      "番茄洗净切块，鸡蛋打入碗中搅散，加入1g盐拌匀。",
      "炒锅加热，加入10ml食用油，加热至160℃。",
      "倒入鸡蛋液，翻炒45s至凝固，盛出备用。",
      "锅中加入剩余10ml食用油，加热30s。",
      "放入番茄块，翻炒60s至出汁。",
      "加入剩余2g盐和白砂糖2g，翻炒30s使调味均匀。",
      "倒入炒好的鸡蛋，翻炒45s使鸡蛋裹上番茄汁。",
      "撒入葱花，关火，翻拌15s后装盘。"
    ]
  },
  "temperature": 0.7
}
```

SSE 会依次返回 `start`、零个或多个 `progress`，最后返回 `complete` 或 `error`。传给输出接口的是 `complete` 事件 `data` 中的菜谱对象本身，而不是整段 SSE 文本：

```json
{
  "name": "番茄炒鸡蛋",
  "ingredients": ["200g番茄", "150g鸡蛋", "20ml食用油", "3g盐", "2g白砂糖", "10g葱花"],
  "steps": ["将番茄切块。", "鸡蛋打散并按精细化结果烹制。"]
}
```

实际细化后的内容由模型生成，以上返回值仅用于说明字段格式。

## 输出接口：结构化图谱与工艺产物

### 提交精细化菜谱

- 方法：`POST`
- 地址：`http://127.0.0.1:8003/api/auto-recipe/run`
- 请求类型：`application/json`

将输入接口的 `complete.data` 放入 `content`：

```json
{
  "source": "content",
  "input_type": "structured_json",
  "content": {
    "name": "番茄炒鸡蛋",
    "ingredients": ["200g番茄", "150g鸡蛋", "20ml食用油", "3g盐", "2g白砂糖", "10g葱花"],
    "steps": ["番茄洗净切块。", "鸡蛋打散后翻炒至凝固。", "番茄翻炒出汁后加入鸡蛋和调料。", "撒葱花后装盘。"]
  }
}
```

成功时响应 `status` 为 `ok`，`final_json` 是结构化图谱数据，`output_filename` 是保存的图谱 JSON 文件名。核心结构包括 `dish`、`ingredients`、L1 `tags`、`phases`、`abstracts` 和 `steps`。流水线也可能返回 `pending_review`（需人工审核）或 `failed`（检查 `stage`、`failure`、`message`）；这两种状态不能当作最终成功输出。

### 获取并落地最终文件

成功提交后，用同一个 `output_filename` 调用：

1. `GET http://127.0.0.1:8003/api/auto-recipe/outputs/{output_filename}`：读取图谱 JSON。
2. `POST http://127.0.0.1:8003/api/auto-recipe/robot-preview`，请求体 `{"filename":"<output_filename>"}`：读取候选机械臂调用 `calls`、`warnings` 和 `text`。这是供核对的候选序列，不会下发给真实设备。
3. `POST http://127.0.0.1:8003/api/auto-recipe/import-graph`，请求体 `{"filename":"<output_filename>"}`：导入 Neo4j 并生成 SVG 和完整工艺 Markdown。响应的 `artifacts` 包含三个文件名及 URL。
4. `GET http://127.0.0.1:8003/api/auto-recipe/artifacts/{filename}`：读取 import 响应给出的 `.svg` 或 `.md` 文件。

流水线输出目录为 `20260707-cooking-v3/Auto_Recipe/data/output/`，文件名分别为 `dish_<菜名>_graph.json`、`dish_<菜名>_graph.svg`、`dish_<菜名>_process.md`。导入图谱需要 Neo4j 已启动且连接配置有效。

## 输入与输出测试

已提供 PowerShell 测试脚本 `api-test.ps1`。从工作区根目录执行。完整测试会先调用输入接口，保存精细化结果到系统临时目录，再调用输出流水线并检查各项产物：

```powershell
Set-Location "D:\work\cooking-code"
.\api-test.ps1 -Test all
```

也可以分别运行：

```powershell
# 输入测试：调用 5001，检查 SSE complete 并保存结果
.\api-test.ps1 -Test input

# 输出测试：读取上一步保存的精细化结果，调用 8003 并验证文件
.\api-test.ps1 -Test output
```

服务地址可覆盖；`-RecipeServiceUrl` 和 `-PipelineServiceUrl` 填服务基址，不要带接口路径：

```powershell
.\api-test.ps1 -Test all `
  -RecipeServiceUrl "http://127.0.0.1:5001" `
  -PipelineServiceUrl "http://127.0.0.1:8003"
```

测试前请启动 5001、8003，配置可用的 LLM API Key；运行输出测试还需启动 Neo4j。输入测试会产生一次真实模型调用和费用；输出测试会写入流水线输出目录并向 Neo4j 导入图谱。脚本不会删除已有数据。若菜谱进入审核队列或流水线失败，测试会报出状态，而不会将其误判为通过。
