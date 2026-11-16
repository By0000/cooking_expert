# 🍳 智能食谱精细化处理系统

基于大语言模型的智能食谱处理系统，可以将模糊的烹饪步骤自动精细化，包括食材形状、烹饪温度、时间和调味品用量的智能推理。

## ✨ 功能特色

- 🔪 **食材形状预测**: 自动推理切配形状（块状、片状、丁状等）
- 🌡️ **烹饪温度推理**: 智能判断合适的烹饪温度
- ⏰ **烹饪时间估算**: 根据食材和方法估算时间
- 🧂 **调味品用量**: 精确计算调味品用量
- 🏗️ **模块化设计**: 易扩展的插件式架构
- 🚀 **多种接口**: 支持命令行、API和Web界面

## 🚀 快速开始

### 1. 环境要求

- Python 3.8+
- Node.js 18+（前端构建需要）
- 通义千问或 DeepSeek API 密钥

### 2. 安装依赖

```bash
# Python后端依赖（使用虚拟环境）
cd backend
python -m venv venv

# Windows
venv\Scripts\activate
# Linux/Mac
source venv/bin/activate

pip install -r requirements.txt
cd ..

# 前端依赖
cd frontend
npm install
cd ..
```

### 3. 配置环境变量

```bash
# Windows
set DASHSCOPE_API_KEY=your_api_key_here

# DeepSeek (select this provider instead of Tongyi)
set RECIPE_LLM_PROVIDER=deepseek
set DEEPSEEK_API_KEY=your_api_key_here

# Linux/Mac
export DASHSCOPE_API_KEY=your_api_key_here

# DeepSeek (select this provider instead of Tongyi)
export RECIPE_LLM_PROVIDER=deepseek
export DEEPSEEK_API_KEY=your_api_key_here
```

或复制 `env_example.txt` 为 `.env` 并填入实际值。

### 4. 运行方式

#### 方式一：一键启动（推荐）
```bash
python run_all.py
```
自动构建前端并启动服务，访问 http://localhost:8000

#### 方式二：仅启动后端服务
```bash
cd backend
# Windows
venv\Scripts\python -m uvicorn app:app --host 0.0.0.0 --port 5001
# Linux/Mac
venv/bin/python -m uvicorn app:app --host 0.0.0.0 --port 5001
```

#### 方式三：开发模式
```bash
# 终端1：启动 FastAPI 后端
cd backend
venv\Scripts\python -m uvicorn app:app --reload --port 5001    # Windows
# 或 venv/bin/python -m uvicorn app:app --reload --port 5001   # Linux/Mac

# 终端2：启动React开发服务器（热重载）
cd frontend
npm run dev
```
后端: http://localhost:5001 | API 文档: http://localhost:5001/docs | 前端: http://localhost:5173

## 📁 项目结构

```
project/
├── run_all.py                # 一键启动脚本
├── .env                      # 环境变量配置
├── env_example.txt           # 环境变量示例
├── README.md
├── backend/                  # Python后端
│   ├── venv/                 # Python虚拟环境
│   ├── app.py                # FastAPI 应用
│   ├── main.py               # 核心处理入口
│   ├── start_api.py          # API服务启动脚本
│   ├── requirements.txt      # Python依赖
│   ├── models/               # 模型管理模块
│   │   ├── __init__.py
│   │   └── model_loader.py
│   ├── tasks/                # 任务处理模块
│   │   ├── __init__.py
│   │   ├── base_task.py
│   │   ├── shape_task.py
│   │   ├── temperature_task.py
│   │   ├── time_task.py
│   │   ├── ingredient_task.py
│   │   └── task_registry.py
│   ├── core/                 # 核心处理逻辑
│   │   ├── __init__.py
│   │   ├── recipe_formatter.py
│   │   ├── task_classifier.py
│   │   └── recipe_processor.py
│   ├── config/               # 配置管理
│   │   ├── __init__.py
│   │   └── app_config.py
│   ├── utils/                # 工具函数
│   │   ├── __init__.py
│   │   ├── json_utils.py
│   │   └── tracing_utils.py
│   └── examples/
│       └── custom_task_example.py
└── frontend/                 # React前端
    ├── package.json
    ├── vite.config.ts
    ├── tsconfig.json
    ├── index.html
    ├── src/
    │   ├── main.tsx
    │   ├── index.css
    │   ├── types/index.ts
    │   ├── services/
    │   │   ├── api.ts
    │   │   ├── examples.ts
    │   │   └── formatter.ts
    │   └── components/
    │       ├── App.tsx
    │       ├── InputForm.tsx
    │       └── ResultDisplay.tsx
    └── dist/                 # 构建产物（npm run build 后生成）
```

## 🛠️ API使用

### 基本用法

```python
import requests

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

response = requests.post(
    "http://localhost:5001/api/process",
    json={
        "recipe": recipe,
        "model_type": "tongyi",
        "model_name": "qwen-max",
        "temperature": 0.7
    }
)

for line in response.iter_lines(decode_unicode=True):
    if line:
        print(line)
```

### API端点

- `GET /api/health` - 健康检查
- `POST /api/process` - 食谱处理接口
- `GET /docs` - FastAPI 交互式接口文档
- `GET /openapi.json` - OpenAPI schema

## 🎨 Web界面功能

1. **示例食谱加载**: 内置宫保鸡丁、红烧肉等示例
2. **实时处理**: 支持实时食谱处理
3. **对比显示**: 原始vs精细化食谱对比
4. **参数调节**: 支持模型参数调整
5. **响应式布局**: 适配不同屏幕尺寸

## 🔧 扩展开发

### 添加新任务类型

```python
from tasks.base_task import PredictionTask

class CustomTask(PredictionTask):
    def create_prompt(self, recipe, step):
        return f"自定义提示词: {recipe}, {step}"

# 注册新任务
from tasks.task_registry import TaskRegistry
registry = TaskRegistry()
registry.register_task("custom", CustomTask)
```

### 自定义配置

```python
from config import AppConfig

config = AppConfig()
config.add_shape("新形状")
config.default_temperature = 0.8
```

## 📝 配置说明

### 支持的模型

- `qwen-max`: 通义千问最强模型
- `qwen-long`: 长文本处理模型
- `qwen-plus`: 平衡性能模型

### 任务类型

- `shape`: 食材形状预测
- `temperature`: 烹饪温度推理
- `time`: 烹饪时间估算
- `ingredient_amount`: 调味品数量计算

### 形状类型

支持的食材形状：块状、片状、丁状、条状、末状、丝状、段状、粒状、泥状

## 🔍 示例

### 输入食谱
```json
{
  "name": "宫保鸡丁",
  "ingredients": ["鸡胸肉", "花生米", "胡萝卜", "黄瓜"],
  "steps": [
    "鸡胸肉洗净切丁，腌制",
    "胡萝卜、黄瓜洗净切丁",
    "热锅下油，炸花生米",
    "大火翻炒一会儿"
  ]
}
```

### 处理结果
```json
{
  "name": "宫保鸡丁",
  "ingredients": ["鸡胸肉", "花生米", "胡萝卜", "黄瓜"],
  "steps": [
    "鸡胸肉洗净切成1.5cm见方的丁状，用料酒、盐、淀粉腌制15分钟",
    "胡萝卜、黄瓜洗净切成1cm见方的丁状",
    "热锅下150ml食用油至180°C，放入花生米炸2-3分钟至酥脆",
    "大火200°C翻炒鸡丁3-4分钟至变色"
  ]
}
```

## ❓ 常见问题

### Q: API密钥从哪里获取？
A: 通义千问请在阿里云控制台申请 `DASHSCOPE_API_KEY`；DeepSeek 请在 DeepSeek 开放平台申请 `DEEPSEEK_API_KEY`，并将模型类型设为 `deepseek`。

### Q: 如何添加新的食材形状？
A: 在 backend/config/app_config.py 中修改shape_list或使用API动态添加

### Q: 支持哪些模型？
A: 目前支持通义千问系列模型，可扩展支持其他模型

### Q: 如何提高处理准确性？
A: 可以调整temperature参数，或在提示词中增加更多上下文信息

### Q: 前端如何构建？
A: `cd frontend && npm install && npm run build`

### Q: 如何创建Python虚拟环境？
A: `cd backend && python -m venv venv`

## 📄 许可证

MIT License

## 🤝 贡献

欢迎提交Issue和Pull Request！

## 📞 联系

如有问题请提交Issue或联系开发团队。
