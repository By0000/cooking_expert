# CulinaryMaster 双设备工艺生成功能实现提示词

## 需求概述

在现有的BTBU机械臂工艺生成功能基础上,增加对美的微蒸烤一体机的支持。用户可以选择不同类型的设备,系统根据设备类型生成对应格式的工艺文件。

### 核心变化

1. **设备库扩展**: 设备增加 `deviceType` 字段,区分 `robot`(机械臂) 和 `steam_roast`(微蒸烤)
2. **双Mapper**: 
   - 现有: `robot_function_mapper.py` → BTBU机械臂函数式
   - 新增: `midea_function_mapper.py` → 美的微蒸烤workflow
3. **API扩展**: `/api/auto-recipe/robot-preview` → `/api/auto-recipe/device-preview` (统一接口)
4. **前端适配**: 设备选择、工艺展示根据设备类型动态渲染
5. **下载格式**: 两种设备都生成JSON格式的纯文本函数调用

---

## 一、数据模型扩展

### 1.1 设备模型 (Device)

**文件位置**: `CulinaryMaster/src/models/Device.ts`

**现有字段**:
```typescript
export interface Device {
  id: string;
  name: string;
  type: string;
  status: 'online' | 'offline' | 'busy' | 'maintenance';
  capability: string[];
  createdAt: number;
}
```

**扩展为**:
```typescript
export type DeviceType = 'robot' | 'steam_roast';

export interface Device {
  id: string;
  name: string;
  type: string;                    // 保持现有,设备分类描述(如"烹饪机械臂"、"微蒸烤一体机")
  deviceType: DeviceType;          // 新增: 设备类型标识
  status: 'online' | 'offline' | 'busy' | 'maintenance';
  capability: string[];            // ['BtbuCookingDeviceAPI'] 或 ['MideaSteamRoastAPI']
  createdAt: number;
}
```

**设备能力常量** (`CulinaryMaster/src/services/deviceStore.ts`):
```typescript
export const ROBOT_API_CAPABILITY = 'BtbuCookingDeviceAPI';
export const MIDEA_API_CAPABILITY = 'MideaSteamRoastAPI';

export const DEVICE_TYPE_LABELS: Record<DeviceType, string> = {
  robot: '烹饪机械臂',
  steam_roast: '微蒸烤一体机'
};
```

### 1.2 工艺文件模型 (ProcessFile)

**文件位置**: `CulinaryMaster/src/services/processStore.ts`

**现有字段**:
```typescript
export interface StoredProcessFile {
  id: string;
  recipeId: string;
  deviceId: string;
  version: string;
  status: ProcessStatus;
  steps: Array<{
    order: number;
    description: string;
    duration?: number;
    action?: string;
  }>;
  candidateCalls?: Array<{
    step: number;
    command: string;
    params?: any;
  }>;
  commands: string[];
  robotWarnings?: string[];
  // ... 其他字段
}
```

**扩展为**:
```typescript
export interface MideaWorkflowStep {
  step_id: string;
  action: 'PREHEAT' | 'COOK' | 'OPERATOR_CONFIRM';
  executor: 'DEVICE' | 'HUMAN' | 'SYSTEM';
  instruction: string;
  parameters: {
    mode?: string;
    temperature_c?: number | null;
    duration_seconds?: number | null;
    note?: string;
  };
  requires_confirmation: boolean;
  preconditions?: string[];
  completion_condition?: string;
  source_step_numbers?: number[];
}

export interface StoredProcessFile {
  id: string;
  recipeId: string;
  deviceId: string;
  deviceType: DeviceType;          // 新增: 设备类型标识
  version: string;
  status: ProcessStatus;
  
  // 通用字段
  steps: Array<{
    order: number;
    description: string;
    duration?: number;
    action?: string;
  }>;
  commands: string[];              // JSON格式纯文本
  
  // 机械臂专用字段
  candidateCalls?: Array<{
    step: number;
    command: string;
    params?: any;
  }>;
  robotWarnings?: string[];
  
  // 微蒸烤专用字段 (新增)
  workflowSteps?: MideaWorkflowStep[];
  mideaWarnings?: string[];
  
  // ... 其他现有字段保持不变
}
```

---

## 二、后端实现

### 2.1 创建美的设备Mapper

**文件路径**: `20260707-cooking-v3/Auto_Recipe/storage/midea_function_mapper.py`

**核心功能**: 将结构化菜谱的 `steps` 转换为符合美的微蒸烤schema的 `cooking_workflow`

**实现代码**:
```python
"""将结构化菜谱转换为美的微蒸烤一体机的烹饪工作流。"""
from __future__ import annotations

import re
from typing import Any


# 动作关键词映射
PREHEAT_KEYWORDS = ["预热", "加热至", "烤箱预热", "设备预热"]
COOK_KEYWORDS = ["蒸", "烤", "烹饪", "加热", "焖", "煮", "炖", "烘", "烘烤"]
OPERATOR_KEYWORDS = ["取出", "放入", "打开", "关闭", "检查", "翻面", "搅拌", "装盘", "盛出"]

# 执行器判断
DEVICE_ACTION_KEYWORDS = ["蒸", "烤", "预热", "加热", "保温"]
HUMAN_ACTION_KEYWORDS = ["放入", "取出", "打开", "关闭", "装盘", "盛出", "翻面", "搅拌"]

# 烹饪模式映射
MODE_KEYWORDS = {
    "steam": ["蒸", "蒸汽", "清蒸"],
    "roast": ["烤", "烘烤", "烘焙"],
    "steam_roast": ["蒸烤", "先蒸后烤"],
    "grill": ["烧烤", "炙烤"],
}


def _match_any(text: str, keywords: list[str]) -> bool:
    """检查文本是否包含关键词列表中的任意一个。"""
    return any(keyword in text for keyword in keywords)


def _extract_temperature(text: str) -> int | None:
    """从文本中提取温度值(摄氏度)。"""
    # 匹配 "180℃", "180度", "180°C", "180 摄氏度"
    patterns = [
        r'(\d+)\s*[℃°]',
        r'(\d+)\s*度',
        r'(\d+)\s*摄氏度',
    ]
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            return int(match.group(1))
    return None


def _extract_duration_seconds(text: str) -> int | None:
    """从文本中提取时长(转换为秒)。"""
    total_seconds = 0
    
    # 匹配分钟
    minutes = re.search(r'(\d+(?:\.\d+)?)\s*(?:分钟|分|min(?:ute)?s?)', text)
    if minutes:
        total_seconds += int(float(minutes.group(1)) * 60)
    
    # 匹配秒
    seconds = re.search(r'(\d+(?:\.\d+)?)\s*(?:秒|s(?:ec(?:ond)?s?)?)\b', text)
    if seconds:
        total_seconds += int(float(seconds.group(1)))
    
    return total_seconds if total_seconds > 0 else None


def _detect_cooking_mode(text: str) -> str | None:
    """检测烹饪模式。"""
    for mode, keywords in MODE_KEYWORDS.items():
        if _match_any(text, keywords):
            return mode
    return None


def _classify_action(step_text: str) -> str:
    """判断步骤的动作类型。"""
    if _match_any(step_text, PREHEAT_KEYWORDS):
        return "PREHEAT"
    elif _match_any(step_text, OPERATOR_KEYWORDS):
        return "OPERATOR_CONFIRM"
    elif _match_any(step_text, COOK_KEYWORDS):
        return "COOK"
    else:
        # 默认归类为人工操作
        return "OPERATOR_CONFIRM"


def _classify_executor(step_text: str, action: str) -> str:
    """判断执行者类型。"""
    if action == "OPERATOR_CONFIRM":
        return "HUMAN"
    
    if _match_any(step_text, DEVICE_ACTION_KEYWORDS):
        return "DEVICE"
    elif _match_any(step_text, HUMAN_ACTION_KEYWORDS):
        return "HUMAN"
    else:
        return "SYSTEM"


def _requires_confirmation(action: str, executor: str, step_text: str) -> bool:
    """判断是否需要人工确认。"""
    # 人工操作步骤总是需要确认
    if executor == "HUMAN":
        return True
    
    # 预热不需要确认
    if action == "PREHEAT":
        return False
    
    # 烹饪步骤如果有明确时间则不需要确认,否则需要
    if action == "COOK":
        duration = _extract_duration_seconds(step_text)
        return duration is None
    
    return False


def _step_text(step: dict) -> str:
    """提取步骤的完整文本描述。"""
    name = str(step.get("name", ""))
    actions = " ".join(str(action) for action in step.get("actions", []))
    return f"{name} {actions}".strip()


def _step_label(step: dict, abstract_id: str = "") -> str:
    """生成步骤标签。"""
    step_id = str(step.get("step_id", "")).strip() or "未编号步骤"
    return f"{abstract_id}/{step_id}" if abstract_id else step_id


def build_midea_workflow(final_json: dict) -> dict:
    """
    将结构化菜谱转换为美的微蒸烤设备的烹饪工作流。
    
    Args:
        final_json: 8003服务生成的结构化图谱数据
        
    Returns:
        {
            "recipe_name": "菜名",
            "device_type": "steam_roast",
            "cooking_workflow": [...],
            "warnings": [...]
        }
    """
    dish = final_json.get("dish", {})
    recipe_name = dish.get("name", "未命名菜谱")
    
    workflow_steps = []
    warnings = []
    step_counter = 0
    
    # 遍历所有阶段和步骤
    phases = sorted(final_json.get("phases", []), key=lambda x: x.get("ord", 0))
    abstracts = final_json.get("abstracts", {})
    steps_data = final_json.get("steps", {})
    
    for phase in phases:
        phase_ord = str(phase.get("ord", ""))
        phase_name = phase.get("name", f"阶段{phase_ord}")
        
        for abstract_idx, abstract in enumerate(abstracts.get(phase_ord, [])):
            abstract_id = f"{dish.get('dish_id', 'unknown')}_ph{phase_ord}_ab{abstract_idx}"
            abstract_name = abstract.get("name", f"抽象步骤{abstract_idx + 1}")
            
            for step in steps_data.get(abstract_id, []):
                step_counter += 1
                step_text_full = _step_text(step)
                
                if not step_text_full:
                    continue
                
                # 分类步骤
                action = _classify_action(step_text_full)
                executor = _classify_executor(step_text_full, action)
                requires_conf = _requires_confirmation(action, executor, step_text_full)
                
                # 提取参数
                mode = _detect_cooking_mode(step_text_full)
                temperature = _extract_temperature(step_text_full)
                duration = _extract_duration_seconds(step_text_full)
                
                # 生成step_id
                step_id = f"S{phase_ord}.{step_counter}"
                
                # 构建workflow步骤
                workflow_step = {
                    "step_id": step_id,
                    "action": action,
                    "executor": executor,
                    "instruction": step_text_full,
                    "parameters": {
                        "mode": mode,
                        "temperature_c": temperature,
                        "duration_seconds": duration,
                        "note": f"来自{phase_name}/{abstract_name}"
                    },
                    "requires_confirmation": requires_conf,
                    "preconditions": [],
                    "completion_condition": "",
                    "source_step_numbers": [step_counter]
                }
                
                workflow_steps.append(workflow_step)
                
                # 生成警告
                if action == "COOK" and not mode:
                    warnings.append(f"[{step_id}] 未能识别烹饪模式,请人工核对")
                
                if action == "COOK" and executor == "DEVICE" and not temperature:
                    warnings.append(f"[{step_id}] 设备烹饪步骤缺少温度参数,请人工核对")
                
                if requires_conf and executor == "DEVICE":
                    warnings.append(f"[{step_id}] 设备步骤需要人工确认完成条件")
    
    if not workflow_steps:
        warnings.append("未能从结构化菜谱中提取有效的烹饪步骤")
    
    return {
        "recipe_name": recipe_name,
        "device_type": "steam_roast",
        "cooking_workflow": workflow_steps,
        "warnings": warnings
    }


def generate_midea_json_text(workflow_data: dict) -> str:
    """
    生成美的设备的JSON格式工艺文件文本。
    
    Args:
        workflow_data: build_midea_workflow的返回结果
        
    Returns:
        格式化的JSON字符串
    """
    import json
    
    output = {
        "recipe_name": workflow_data["recipe_name"],
        "device_type": workflow_data["device_type"],
        "schema_version": "1.0",
        "cooking_workflow": workflow_data["cooking_workflow"]
    }
    
    return json.dumps(output, ensure_ascii=False, indent=2)


# 测试用例
if __name__ == "__main__":
    # 示例结构化菜谱
    test_data = {
        "dish": {"dish_id": "test001", "name": "清蒸鲈鱼"},
        "phases": [{"ord": 1, "name": "准备阶段"}, {"ord": 2, "name": "烹饪阶段"}],
        "abstracts": {
            "1": [{"name": "食材准备"}],
            "2": [{"name": "蒸制"}]
        },
        "steps": {
            "test001_ph1_ab0": [
                {"step_id": "s1", "name": "将鲈鱼清洗干净", "actions": ["清洗", "沥干"]}
            ],
            "test001_ph2_ab0": [
                {"step_id": "s2", "name": "蒸锅预热至100℃", "actions": ["预热"]},
                {"step_id": "s3", "name": "放入鲈鱼,蒸制8分钟", "actions": ["蒸制"], "times": ["8分钟"]},
                {"step_id": "s4", "name": "取出装盘", "actions": ["取出", "装盘"]}
            ]
        }
    }
    
    result = build_midea_workflow(test_data)
    print("=== 美的微蒸烤工作流 ===")
    print(f"菜谱: {result['recipe_name']}")
    print(f"步骤数: {len(result['cooking_workflow'])}")
    print(f"警告数: {len(result['warnings'])}")
    print("\n工作流步骤:")
    for step in result['cooking_workflow']:
        print(f"  [{step['step_id']}] {step['action']} - {step['executor']}")
        print(f"    {step['instruction']}")
        print(f"    参数: {step['parameters']}")
    print("\n警告:")
    for warning in result['warnings']:
        print(f"  ⚠️  {warning}")
    
    print("\n=== JSON输出 ===")
    print(generate_midea_json_text(result))
```

**测试方法**:
```bash
cd D:\work\cooking-code\20260707-cooking-v3\Auto_Recipe
python storage/midea_function_mapper.py
```

### 2.2 扩展API服务

**文��位置**: `20260707-cooking-v3/cooking/auto_recipe_service.py`

**修改内容**:

1. **将 `build_robot_preview` 重命名为 `build_device_preview`**:

```python
def build_device_preview(filename: str, device_type: str = "robot") -> dict:
    """
    根据设备类型生成对应的工艺预览。
    
    Args:
        filename: 结构化图谱JSON文件名
        device_type: 设备类型 "robot" 或 "steam_roast"
        
    Returns:
        {
            "device_type": "robot" | "steam_roast",
            "filename": "...",
            "dish": {...},
            "calls": [...],              # robot时存在
            "workflow_steps": [...],     # steam_roast时存在
            "warnings": [...],
            "text": "..."
        }
    """
    final_json = get_output(filename)
    dish = final_json.get("dish", {})
    
    if device_type == "steam_roast":
        # 使用美的mapper
        midea_mapper = _module("storage.midea_function_mapper")
        workflow_data = midea_mapper.build_midea_workflow(final_json)
        text = midea_mapper.generate_midea_json_text(workflow_data)
        
        return {
            "device_type": "steam_roast",
            "filename": filename,
            "dish": dish,
            "workflow_steps": workflow_data["cooking_workflow"],
            "warnings": workflow_data["warnings"],
            "text": text
        }
    else:
        # 使用机械臂mapper (原有逻辑)
        robot_mapper = _module("storage.robot_function_mapper")
        plan = robot_mapper.build_robot_plan(final_json)
        calls = plan["calls"]
        
        return {
            "device_type": "robot",
            "filename": filename,
            "dish": dish,
            "calls": calls,
            "warnings": plan["warnings"],
            "text": "\n".join(calls)
        }
```

2. **保持向后兼容,添加alias**:

```python
def build_robot_preview(filename: str) -> dict:
    """向后兼容的机械臂预览接口。"""
    return build_device_preview(filename, "robot")
```

### 2.3 更新API路由

**文件位置**: `20260707-cooking-v3/cooking/server.py`

**修改内容**:

1. **导入新函数**:
```python
from auto_recipe_service import (
    # ... 其他导入
    build_device_preview,  # 新增
    build_robot_preview,   # 保持兼容
)
```

2. **添加新路由**:
```python
@app.post("/api/auto-recipe/device-preview")
async def api_auto_recipe_device_preview(body: dict):
    """
    根据设备类型生成工艺预览。
    
    Request Body:
        {
            "filename": "dish_xxx_graph.json",
            "device_type": "robot" | "steam_roast"
        }
    """
    filename = str(body.get("filename", ""))
    device_type = str(body.get("device_type", "robot"))
    
    if device_type not in ["robot", "steam_roast"]:
        raise HTTPException(status_code=400, detail="Invalid device_type")
    
    try:
        return await asyncio.to_thread(build_device_preview, filename, device_type)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Output file not found")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
```

3. **保持原有路由向后兼容**:
```python
@app.post("/api/auto-recipe/robot-preview")
async def api_auto_recipe_robot_preview(body: dict):
    """保持向后兼容的机械臂预览接口。"""
    try:
        return await asyncio.to_thread(build_robot_preview, str(body.get("filename", "")))
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Output file not found")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
```

---

## 三、前端实现

### 3.1 扩展设备Store

**文件位置**: `CulinaryMaster/src/services/deviceStore.ts`

**修改内容**:

1. **导入类型和常量**:
```typescript
import type { Device, DeviceType } from '../models/Device';

export const ROBOT_API_CAPABILITY = 'BtbuCookingDeviceAPI';
export const MIDEA_API_CAPABILITY = 'MideaSteamRoastAPI';

export const DEVICE_TYPE_LABELS: Record<DeviceType, string> = {
  robot: '烹饪机械臂',
  steam_roast: '微蒸烤一体机'
};
```

2. **更新预置设备数据**:
```typescript
const PRESET_DEVICES: Device[] = [
  {
    id: 'device_btbu_robot_001',
    name: 'BTBU烹饪机械臂-01',
    type: '烹饪机械臂',
    deviceType: 'robot',
    status: 'online',
    capability: [ROBOT_API_CAPABILITY],
    createdAt: Date.now()
  },
  {
    id: 'device_midea_steam_roast_001',
    name: '美的微蒸烤一体机-01',
    type: '微蒸烤一体机',
    deviceType: 'steam_roast',
    status: 'online',
    capability: [MIDEA_API_CAPABILITY],
    createdAt: Date.now()
  }
];
```

3. **添加设备类型过滤函数**:
```typescript
export function loadDevicesByType(deviceType: DeviceType): Device[] {
  return loadDevices().filter(device => device.deviceType === deviceType);
}

export function getDeviceTypeLabel(deviceType: DeviceType): string {
  return DEVICE_TYPE_LABELS[deviceType] || '未知设备类型';
}
```

### 3.2 扩展工艺Store

**文件位置**: `CulinaryMaster/src/services/processStore.ts`

**修改内容**:

1. **导入类型**:
```typescript
import type { DeviceType } from '../models/Device';

export interface MideaWorkflowStep {
  step_id: string;
  action: 'PREHEAT' | 'COOK' | 'OPERATOR_CONFIRM';
  executor: 'DEVICE' | 'HUMAN' | 'SYSTEM';
  instruction: string;
  parameters: {
    mode?: string;
    temperature_c?: number | null;
    duration_seconds?: number | null;
    note?: string;
  };
  requires_confirmation: boolean;
  preconditions?: string[];
  completion_condition?: string;
  source_step_numbers?: number[];
}

export interface StoredProcessFile {
  id: string;
  recipeId: string;
  deviceId: string;
  deviceType: DeviceType;  // 新增
  version: string;
  status: ProcessStatus;
  steps: Array<{
    order: number;
    description: string;
    duration?: number;
    action?: string;
  }>;
  commands: string[];
  
  // 机械臂专用
  candidateCalls?: Array<{
    step: number;
    command: string;
    params?: any;
  }>;
  robotWarnings?: string[];
  
  // 微蒸烤专用 (新增)
  workflowSteps?: MideaWorkflowStep[];
  mideaWarnings?: string[];
  
  // ... 其他现有字段
}
```

2. **添加按设备类型过滤的函数**:
```typescript
export function loadProcessesByDeviceType(deviceType: DeviceType): StoredProcessFile[] {
  return loadProcesses().filter(process => process.deviceType === deviceType);
}
```

### 3.3 扩展API客户端

**文件位置**: `CulinaryMaster/src/services/cookingProcessApi.ts`

**修改内容**:

1. **添加新的API调用函数**:
```typescript
export interface DevicePreviewResponse {
  device_type: 'robot' | 'steam_roast';
  filename: string;
  dish: any;
  calls?: string[];              // robot时存在
  workflow_steps?: Array<{       // steam_roast时存在
    step_id: string;
    action: string;
    executor: string;
    instruction: string;
    parameters: any;
    requires_confirmation: boolean;
  }>;
  warnings: string[];
  text: string;
}

/**
 * 根据设备类型生成工艺预览
 */
export async function generateDevicePreview(
  filename: string,
  deviceType: 'robot' | 'steam_roast'
): Promise<DevicePreviewResponse> {
  const response = await fetch(`${COOKING_PROCESS_API_BASE}/api/auto-recipe/device-preview`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ filename, device_type: deviceType })
  });
  
  if (!response.ok) {
    const error = await response.text();
    throw new Error(`设备工艺生成失败: ${error}`);
  }
  
  return response.json();
}

/**
 * 向后兼容的机械臂预览函数
 */
export async function generateRobotPreview(filename: string): Promise<{
  calls: string[];
  warnings: string[];
  text: string;
}> {
  const result = await generateDevicePreview(filename, 'robot');
  return {
    calls: result.calls || [],
    warnings: result.warnings,
    text: result.text
  };
}
```

### 3.4 更新工艺生成服务

**文件位置**: `CulinaryMaster/src/services/processPipelineService.ts`

**修改内容**:

```typescript
import { generateDevicePreview } from './cookingProcessApi';
import type { Device, DeviceType } from '../models/Device';
import type { StoredProcessFile, MideaWorkflowStep } from './processStore';

export interface PipelineProcessResult {
  status: 'generated' | 'pending_review' | 'failed';
  file: StoredProcessFile;
  issues: string[];
  graphError?: string;
}

export async function generatePipelineProcess(
  recipe: StoredRecipe,
  device: Device,
  version: string
): Promise<PipelineProcessResult> {
  // 1. 提交工艺流水线 (现有逻辑保持不变)
  const pipelineResult = await submitAutoRecipePipeline({
    name: recipe.refinedRecipeName || recipe.name,
    ingredients: recipe.refinedIngredients?.length ? recipe.refinedIngredients : recipe.ingredients.map(item => [item.name, item.amount || '', item.unit].filter(Boolean).join(' ')),
    steps: recipe.refinedSteps.length ? recipe.refinedSteps : recipe.steps
  });
  
  // 处理流水线失败或待审核
  if (pipelineResult.status !== 'ok') {
    const baseFile: StoredProcessFile = {
      id: `process_${Date.now()}`,
      recipeId: recipe.id,
      deviceId: device.id,
      deviceType: device.deviceType,  // 新增
      version,
      status: pipelineResult.status === 'pending_review' ? 'pending_review' : 'failed',
      steps: [],
      commands: [],
      source: 'external',
      pipelineStatus: pipelineResult.status,
      reviewNotes: pipelineResult.review_reason,
      failureStage: pipelineResult.stage,
      failureReason: pipelineResult.failure || pipelineResult.message,
      createdAt: Date.now(),
      updatedAt: Date.now()
    };
    
    return {
      status: pipelineResult.status === 'pending_review' ? 'pending_review' : 'failed',
      file: baseFile,
      issues: [pipelineResult.review_reason || pipelineResult.failure || pipelineResult.message || '未知错误']
    };
  }
  
  // 2. 根据设备类型生成对应的工艺预览
  try {
    const devicePreview = await generateDevicePreview(
      pipelineResult.output_filename,
      device.deviceType
    );
    
    // 3. 提取执行步骤
    const steps = extractStepsFromGraphData(pipelineResult.final_json);
    
    // 4. 尝试导入图谱
    let graphError: string | undefined;
    try {
      await importGraphToNeo4j(pipelineResult.output_filename);
    } catch (error) {
      graphError = error instanceof Error ? error.message : '图谱导入失败';
      console.warn('图谱导入失败,但不阻止工艺文件保存:', graphError);
    }
    
    // 5. 构建工艺文件对象
    const processFile: StoredProcessFile = {
      id: `process_${Date.now()}`,
      recipeId: recipe.id,
      deviceId: device.id,
      deviceType: device.deviceType,  // 新增
      version,
      status: 'generated',
      steps,
      commands: [devicePreview.text],
      source: 'external',
      pipelineStatus: 'ok',
      externalGraphFilename: pipelineResult.output_filename,
      createdAt: Date.now(),
      updatedAt: Date.now()
    };
    
    // 根据设备类型添加专用字段
    if (device.deviceType === 'robot') {
      processFile.candidateCalls = devicePreview.calls?.map((call, index) => ({
        step: index + 1,
        command: call,
        params: {}
      }));
      processFile.robotWarnings = devicePreview.warnings;
    } else if (device.deviceType === 'steam_roast') {
      processFile.workflowSteps = devicePreview.workflow_steps as MideaWorkflowStep[];
      processFile.mideaWarnings = devicePreview.warnings;
    }
    
    return {
      status: 'generated',
      file: processFile,
      issues: devicePreview.warnings,
      graphError
    };
    
  } catch (error) {
    // 设备预览生成失败
    const errorMessage = error instanceof Error ? error.message : '设备工艺生成失败';
    
    const failedFile: StoredProcessFile = {
      id: `process_${Date.now()}`,
      recipeId: recipe.id,
      deviceId: device.id,
      deviceType: device.deviceType,  // 新增
      version,
      status: 'failed',
      steps: [],
      commands: [],
      source: 'external',
      pipelineStatus: 'ok',
      failureStage: '设备工艺生成',
      failureReason: errorMessage,
      externalGraphFilename: pipelineResult.output_filename,
      createdAt: Date.now(),
      updatedAt: Date.now()
    };
    
    return {
      status: 'failed',
      file: failedFile,
      issues: [errorMessage]
    };
  }
}
```

### 3.5 创建美的工艺展示组件

**文件路径**: `CulinaryMaster/src/components/Processing/MideaWorkflowViewer.tsx`

```tsx
import { type MideaWorkflowStep } from '../../services/processStore';
import { Clock, Thermometer, AlertCircle, User, Cpu, Settings } from 'lucide-react';
import './MideaWorkflowViewer.css';

interface MideaWorkflowViewerProps {
  title: string;
  steps: MideaWorkflowStep[];
  warnings?: string[];
  onDownload?: () => void;
}

const ACTION_LABELS = {
  PREHEAT: '预热',
  COOK: '烹饪',
  OPERATOR_CONFIRM: '人工操作'
};

const ACTION_ICONS = {
  PREHEAT: Thermometer,
  COOK: Settings,
  OPERATOR_CONFIRM: User
};

const EXECUTOR_LABELS = {
  DEVICE: '设备执行',
  HUMAN: '人工操作',
  SYSTEM: '系统控制'
};

const EXECUTOR_ICONS = {
  DEVICE: Cpu,
  HUMAN: User,
  SYSTEM: Settings
};

function formatDuration(seconds: number | null | undefined): string {
  if (!seconds) return '';
  const minutes = Math.floor(seconds / 60);
  const remainingSeconds = seconds % 60;
  if (minutes > 0 && remainingSeconds > 0) {
    return `${minutes}分${remainingSeconds}秒`;
  } else if (minutes > 0) {
    return `${minutes}分钟`;
  } else {
    return `${remainingSeconds}秒`;
  }
}

export function MideaWorkflowViewer({ title, steps, warnings = [], onDownload }: MideaWorkflowViewerProps) {
  return (
    <section className="card midea-workflow-viewer">
      <div className="processing-section-heading">
        <div>
          <span>MIDEA WORKFLOW</span>
          <h2>{title}</h2>
        </div>
        {onDownload && (
          <button type="button" className="btn secondary btn-sm" onClick={onDownload}>
            下载工艺文件
          </button>
        )}
      </div>
      
      {warnings.length > 0 && (
        <div className="midea-warnings">
          <div className="warning-header">
            <AlertCircle size={16} />
            <strong>人工核对项 ({warnings.length})</strong>
          </div>
          <ul>
            {warnings.map((warning, index) => (
              <li key={index}>{warning}</li>
            ))}
          </ul>
        </div>
      )}
      
      <div className="midea-workflow-steps">
        {steps.map((step, index) => {
          const ActionIcon = ACTION_ICONS[step.action];
          const ExecutorIcon = EXECUTOR_ICONS[step.executor];
          
          return (
            <div key={index} className={`midea-step midea-step-${step.action.toLowerCase()}`}>
              <div className="midea-step-header">
                <span className="midea-step-id">{step.step_id}</span>
                <span className="midea-step-action">
                  <ActionIcon size={14} />
                  {ACTION_LABELS[step.action]}
                </span>
                <span className="midea-step-executor">
                  <ExecutorIcon size={14} />
                  {EXECUTOR_LABELS[step.executor]}
                </span>
                {step.requires_confirmation && (
                  <span className="midea-step-confirm">
                    <AlertCircle size={14} />
                    需要确认
                  </span>
                )}
              </div>
              
              <div className="midea-step-instruction">
                {step.instruction}
              </div>
              
              <div className="midea-step-parameters">
                {step.parameters.mode && (
                  <span className="midea-param">
                    <Settings size={14} />
                    模式: {step.parameters.mode}
                  </span>
                )}
                {step.parameters.temperature_c !== null && step.parameters.temperature_c !== undefined && (
                  <span className="midea-param">
                    <Thermometer size={14} />
                    温度: {step.parameters.temperature_c}℃
                  </span>
                )}
                {step.parameters.duration_seconds !== null && step.parameters.duration_seconds !== undefined && (
                  <span className="midea-param">
                    <Clock size={14} />
                    时长: {formatDuration(step.parameters.duration_seconds)}
                  </span>
                )}
              </div>
              
              {step.parameters.note && (
                <div className="midea-step-note">
                  <small>{step.parameters.note}</small>
                </div>
              )}
            </div>
          );
        })}
      </div>
      
      {steps.length === 0 && (
        <div className="midea-empty">
          <Settings size={35} />
          <p>暂无工作流步骤</p>
        </div>
      )}
    </section>
  );
}
```

**样式文件**: `CulinaryMaster/src/components/Processing/MideaWorkflowViewer.css`

```css
.midea-workflow-viewer {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.midea-warnings {
  background: #fff3cd;
  border: 1px solid #ffc107;
  border-radius: 0.375rem;
  padding: 0.875rem;
}

.warning-header {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  color: #856404;
  margin-bottom: 0.5rem;
}

.midea-warnings ul {
  list-style: none;
  padding: 0;
  margin: 0;
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
}

.midea-warnings li {
  font-size: 0.875rem;
  color: #856404;
  padding-left: 1.5rem;
  position: relative;
}

.midea-warnings li::before {
  content: '⚠️';
  position: absolute;
  left: 0;
}

.midea-workflow-steps {
  display: flex;
  flex-direction: column;
  gap: 0.875rem;
}

.midea-step {
  background: #f8f9fa;
  border: 1px solid #dee2e6;
  border-radius: 0.5rem;
  padding: 1rem;
  transition: all 0.2s;
}

.midea-step:hover {
  border-color: #adb5bd;
  box-shadow: 0 2px 4px rgba(0,0,0,0.05);
}

.midea-step-preheat {
  border-left: 3px solid #ff6b6b;
}

.midea-step-cook {
  border-left: 3px solid #51cf66;
}

.midea-step-operator_confirm {
  border-left: 3px solid #339af0;
}

.midea-step-header {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  margin-bottom: 0.75rem;
  flex-wrap: wrap;
}

.midea-step-id {
  font-family: 'Courier New', monospace;
  font-weight: 600;
  background: #fff;
  padding: 0.25rem 0.5rem;
  border-radius: 0.25rem;
  border: 1px solid #dee2e6;
  font-size: 0.875rem;
}

.midea-step-action,
.midea-step-executor,
.midea-step-confirm {
  display: flex;
  align-items: center;
  gap: 0.375rem;
  font-size: 0.875rem;
  padding: 0.25rem 0.625rem;
  border-radius: 0.25rem;
  font-weight: 500;
}

.midea-step-action {
  background: #e7f5ff;
  color: #1971c2;
}

.midea-step-executor {
  background: #f3f0ff;
  color: #5f3dc4;
}

.midea-step-confirm {
  background: #fff3bf;
  color: #e67700;
}

.midea-step-instruction {
  font-size: 0.9375rem;
  line-height: 1.6;
  margin-bottom: 0.75rem;
  color: #212529;
}

.midea-step-parameters {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem;
}

.midea-param {
  display: flex;
  align-items: center;
  gap: 0.375rem;
  font-size: 0.875rem;
  background: #fff;
  padding: 0.375rem 0.75rem;
  border-radius: 0.25rem;
  border: 1px solid #dee2e6;
  color: #495057;
}

.midea-step-note {
  margin-top: 0.75rem;
  padding-top: 0.75rem;
  border-top: 1px dashed #dee2e6;
}

.midea-step-note small {
  color: #6c757d;
  font-size: 0.8125rem;
}

.midea-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 3rem 1rem;
  color: #adb5bd;
  gap: 0.75rem;
}

.midea-empty p {
  margin: 0;
  font-size: 0.9375rem;
}
```

### 3.6 更新菜谱转工艺页面

**文件路径**: `CulinaryMaster/src/pages/User/RecipeToProcess/index.tsx`

**主要修改**:

1. **导入新组件和类型**:
```tsx
import { MideaWorkflowViewer } from '../../../components/Processing/MideaWorkflowViewer';
import { DEVICE_TYPE_LABELS } from '../../../services/deviceStore';
```

2. **更新设备选择逻辑**:
```tsx
export function RecipeToProcess({ preloadRecipeId, onRecipeSelected, onProcessSaved, onNext }: RecipeToProcessProps) {
  const recipes = useMemo(() => loadRecipes(), []);
  const allDevices = useMemo(() => loadDevices(), []); // 加载所有设备
  const [selectedDeviceId, setSelectedDeviceId] = useState(allDevices[0]?.id ?? ''); // 新增: 设备选择
  const device = useMemo(() => allDevices.find(d => d.id === selectedDeviceId), [allDevices, selectedDeviceId]);
  
  const [selectedRecipeId, setSelectedRecipeId] = useState(preloadRecipeId ?? recipes[0]?.id ?? '');
  const [recipe, setRecipe] = useState<StoredRecipe | undefined>(() => recipes.find(item => item.id === (preloadRecipeId ?? recipes[0]?.id)));
  const [status, setStatus] = useState<ProcessingStatus>('idle');
  const [stage, setStage] = useState('');
  const [error, setError] = useState('');
  const [process, setProcess] = useState<StoredProcessFile>();
  const [issues, setIssues] = useState<string[]>([]);

  // ... 其他代码
  
  const generateProcess = async () => {
    if (!recipe) return;
    if (!recipe.refinedSteps.length) {
      setStatus('error');
      setError('当前菜谱尚未保存精细化步骤，请先在视频转菜谱页面完成精细化。');
      return;
    }
    if (!device) {
      setStatus('error');
      setError('请先选择一个设备。');
      return;
    }
    
    setStatus('processing');
    setStage('提交 8003 工艺流水线…');
    setError('');
    
    try {
      const current = loadProcesses();
      const version = `v${current.filter(item => item.recipeId === recipe.id && item.deviceId === device.id).length + 1}.0.0`;
      setStage(`生成${DEVICE_TYPE_LABELS[device.deviceType]}工艺…`);
      const result: PipelineProcessResult = await generatePipelineProcess(recipe, device, version);
      saveProcesses([...loadProcesses(), result.file]);
      setProcess(result.file);
      setIssues(result.status === 'generated' ? (result.file.robotWarnings || result.file.mideaWarnings || []) : result.issues);
      onProcessSaved?.(result.file);
      
      if (result.status === 'failed') {
        setStatus('error');
        setError(result.issues.join('；') || '工艺文件生成失败');
      } else {
        setStage(result.status === 'pending_review'
          ? '已提交，等待人工审核'
          : result.graphError ? `工艺文件生成完成；图谱导入提示：${result.graphError}` : '工艺文件生成完成');
        setStatus('success');
      }
    } catch (cause) {
      setStatus('error');
      setError(cause instanceof Error ? cause.message : '工艺文件生成失败');
    }
  };

  const download = () => {
    if (!process) return;
    const content = process.commands.join('\n');
    const extension = process.deviceType === 'robot' ? 'txt' : 'json';
    const url = URL.createObjectURL(new Blob([content], { type: 'text/plain;charset=utf-8' }));
    const anchor = document.createElement('a');
    anchor.href = url;
    anchor.download = `${recipe?.name ?? 'recipe'}-${process.version}-${process.deviceType}.${extension}`;
    anchor.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 0);
  };

  return <div className="user-processing-page page-recipe-to-process">
    <header className="page-header">
      <div>
        <div className="eyebrow">RECIPE TO PROCESS / 03</div>
        <h1>菜谱转工艺文件</h1>
        <p>将精细化菜谱转化为设备候选动作、执行步骤和可下载的工艺文件。</p>
      </div>
    </header>
    
    <div className="processing-layout processing-layout-process">
      <section className="card processing-control-panel">
        <div className="processing-section-heading">
          <div>
            <span>INPUT RECIPE</span>
            <h2>选择菜谱和设备</h2>
          </div>
          <FileCode2 size={19} />
        </div>
        
        <label className="processing-select-label">
          菜谱
          <select value={selectedRecipeId} onChange={event => selectRecipe(event.target.value)}>
            <option value="">请选择菜谱</option>
            {recipes.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
          </select>
        </label>
        
        <label className="processing-select-label">
          设备
          <select value={selectedDeviceId} onChange={event => setSelectedDeviceId(event.target.value)}>
            <option value="">请选择设备</option>
            {allDevices.map(item => (
              <option key={item.id} value={item.id}>
                {item.name} ({DEVICE_TYPE_LABELS[item.deviceType]})
              </option>
            ))}
          </select>
        </label>
        
        {recipe && device ? (
          <div className="processing-recipe-summary">
            <strong>{recipe.name}</strong>
            <span>精细化步骤 {recipe.refinedSteps.length} 步</span>
            <b className="ready">设备: {device.name}</b>
            <small style={{color: '#6c757d'}}>类型: {DEVICE_TYPE_LABELS[device.deviceType]}</small>
          </div>
        ) : (
          <p className="workspace-note">请选择菜谱和设备开始。</p>
        )}
        
        {recipe && <RecipeDisplay 
          recipe={{ 
            name: recipe.refinedRecipeName || recipe.name, 
            category: recipe.category, 
            ingredients: recipe.refinedIngredients?.length ? recipe.refinedIngredients : recipe.ingredients.map(item => [item.name, item.amount || '', item.unit].filter(Boolean).join(' ')), 
            steps: recipe.refinedSteps.length ? recipe.refinedSteps : recipe.steps 
          }} 
          title="工艺输入" 
          subtitle="候选动作将基于这些步骤生成" 
          collapsible 
        />}
        
        <button 
          type="button" 
          className="btn primary processing-primary-action" 
          onClick={generateProcess} 
          disabled={!recipe || !device || status === 'processing'}
        >
          <FileCode2 size={16} />
          {status === 'processing' ? '正在生成…' : '生成工艺文件'}
        </button>
        
        <ProgressIndicator status={status} currentStage={stage} error={error} />
      </section>
      
      {process ? (
        process.deviceType === 'robot' ? (
          <ProcessFileViewer 
            title={`${recipe?.name ?? '菜谱'} · ${process.version} · 机械臂`} 
            content={process.commands.join('\n')} 
            steps={process.steps} 
            warnings={issues} 
            onDownload={download} 
          />
        ) : (
          <MideaWorkflowViewer
            title={`${recipe?.name ?? '菜谱'} · ${process.version} · 微蒸烤`}
            steps={process.workflowSteps || []}
            warnings={issues}
            onDownload={download}
          />
        )
      ) : (
        <section className="card processing-empty-large">
          <FileCode2 size={35} />
          <strong>选择菜谱和设备并生成工艺文件</strong>
          <span>候选动作和人工核对项会在这里显示。</span>
        </section>
      )}
    </div>
    
    {process && (
      <section className="card processing-output-summary">
        <div className="processing-section-heading">
          <div>
            <span>PROCESS STATUS</span>
            <h2>工艺文件已保存</h2>
          </div>
          <small>{DEVICE_TYPE_LABELS[process.deviceType]} · {process.source === 'external' ? '8003 外部流水线' : '本地生成'}</small>
        </div>
        <div className="processing-metrics">
          <span>版本 <b>{process.version}</b></span>
          <span>步骤 <b>{process.steps.length}</b></span>
          <span>状态 <b>{process.pipelineStatus ?? process.status}</b></span>
        </div>
      </section>
    )}
    
    <WorkflowNavigation 
      label="下一步：进入执行中心" 
      onNext={() => process && onNext?.(process)} 
      disabled={!process || process.status === 'failed' || !process?.steps.length || !onNext} 
    />
  </div>;
}
```

### 3.7 更新设备库管理页面

**文件路径**: `CulinaryMaster/src/pages/Admin/DeviceLibrary/index.tsx`

**主要修改**:

1. **在设备卡片中显示设备类型**:
```tsx
import { DEVICE_TYPE_LABELS } from '../../../services/deviceStore';

// 在设备卡片的渲染中添加
<div className="device-card">
  <div className="device-card-header">
    <h3>{device.name}</h3>
    <span className={`device-status status-${device.status}`}>
      {STATUS_LABELS[device.status]}
    </span>
  </div>
  <div className="device-info">
    <span><strong>类型:</strong> {device.type}</span>
    <span><strong>设备类别:</strong> {DEVICE_TYPE_LABELS[device.deviceType]}</span>
    <span><strong>能力:</strong> {device.capability.join(', ')}</span>
  </div>
  {/* ... 其他内容 */}
</div>
```

2. **在新增/编辑设备表单中添加设备类型选择**:
```tsx
<label>
  设备类别
  <select 
    value={editingDevice.deviceType} 
    onChange={e => setEditingDevice({...editingDevice, deviceType: e.target.value as DeviceType})}
  >
    <option value="robot">烹饪机械臂</option>
    <option value="steam_roast">微蒸烤一体机</option>
  </select>
</label>

<label>
  设备能力
  <select 
    value={editingDevice.capability[0] || ''} 
    onChange={e => setEditingDevice({...editingDevice, capability: [e.target.value]})}
  >
    <option value="">请选择能力</option>
    <option value="BtbuCookingDeviceAPI">BtbuCookingDeviceAPI (机械臂)</option>
    <option value="MideaSteamRoastAPI">MideaSteamRoastAPI (微蒸烤)</option>
  </select>
</label>
```

### 3.8 更新工艺文件库页面

**文件路径**: `CulinaryMaster/src/pages/Admin/ProcessLibrary/index.tsx`

**主要修改**:

1. **在工艺列表中显示设备类型**:
```tsx
import { DEVICE_TYPE_LABELS } from '../../../services/deviceStore';

// 在工艺卡片中添加设备类型标签
<div className="process-card">
  <div className="process-card-header">
    <h3>{process.recipeSnapshot?.name || '未知菜谱'}</h3>
    <span className="process-device-type">{DEVICE_TYPE_LABELS[process.deviceType]}</span>
    <span className={`process-status status-${process.status}`}>
      {STATUS_LABELS[process.status]}
    </span>
  </div>
  {/* ... */}
</div>
```

2. **在工艺详情中根据设备类型展示不同内容**:
```tsx
{selectedProcess && (
  <div className="process-detail-panel">
    <h2>{selectedProcess.recipeSnapshot?.name} - {selectedProcess.version}</h2>
    <p>设备类型: {DEVICE_TYPE_LABELS[selectedProcess.deviceType]}</p>
    
    {selectedProcess.deviceType === 'robot' ? (
      <>
        <h3>候选机械臂动作</h3>
        <pre>{selectedProcess.commands.join('\n')}</pre>
        {selectedProcess.robotWarnings && selectedProcess.robotWarnings.length > 0 && (
          <div className="warnings">
            <h4>警告</h4>
            <ul>
              {selectedProcess.robotWarnings.map((w, i) => <li key={i}>{w}</li>)}
            </ul>
          </div>
        )}
      </>
    ) : (
      <>
        <h3>美的微蒸烤工作流</h3>
        <MideaWorkflowViewer 
          title={`${selectedProcess.recipeSnapshot?.name} - ${selectedProcess.version}`}
          steps={selectedProcess.workflowSteps || []}
          warnings={selectedProcess.mideaWarnings || []}
        />
      </>
    )}
  </div>
)}
```

---

## 四、测试验证

### 4.1 后端测试

1. **测试美的Mapper**:
```bash
cd D:\work\cooking-code\20260707-cooking-v3\Auto_Recipe
python storage/midea_function_mapper.py
```

预期输出: 工作流步骤列表、警告信息、JSON格式输出

2. **测试API接口**:
```bash
# 启动8003服务
cd D:\work\cooking-code\20260707-cooking-v3\cooking
python main.py
```

使用Postman或curl测试:
```bash
# 测试机械臂工艺生成
curl -X POST http://127.0.0.1:8003/api/auto-recipe/device-preview \
  -H "Content-Type: application/json" \
  -d '{"filename": "dish_宫保鸡丁_graph.json", "device_type": "robot"}'

# 测试美的工艺生成
curl -X POST http://127.0.0.1:8003/api/auto-recipe/device-preview \
  -H "Content-Type: application/json" \
  -d '{"filename": "dish_宫保鸡丁_graph.json", "device_type": "steam_roast"}'
```

3. **访问FastAPI文档**:
```
http://127.0.0.1:8003/docs
```

验证 `/api/auto-recipe/device-preview` 接口存在且参数正确。

### 4.2 前端测试

1. **启动前端**:
```bash
cd D:\work\cooking-code\CulinaryMaster
npm run dev
```

2. **测试流程**:
   - 进入"设备库",确认预置设备包含:
     - BTBU烹饪机械臂-01 (robot)
     - 美的微蒸烤一体机-01 (steam_roast)
   
   - 进入"菜谱转工艺文件":
     - 选择一个有精细化步骤的菜谱
     - 选择"BTBU烹饪机械臂-01"
     - 点击"生成工艺文件"
     - 验证显示机械臂候选动作(ProcessFileViewer)
     - 下载文件,验证格式为 `.txt`
   
   - 再次进入"菜谱转工艺文件":
     - 选择相同菜谱
     - 选择"美的微蒸烤一体机-01"
     - 点击"生成工艺文件"
     - 验证显示美的工作流(MideaWorkflowViewer)
     - 验证显示 action、executor、parameters
     - 下载文件,验证格式为 `.json`
   
   - 进入"工艺文件库":
     - 验证两个工艺文件都被保存
     - 验证设备类型标签正确显示
     - 点击查看详情,验证展示内容正确

3. **验证数据持久化**:
```javascript
// 浏览器控制台
console.log(JSON.parse(localStorage.getItem('culinary_processes')));
```

验证 `deviceType` 字段正确保存。

### 4.3 端到端测试

完整测试场景:

1. **场景A: 机械臂工艺**
   ```
   上传菜谱 → 精细化 → 选择机械臂设备 → 生成工艺 
   → 查看候选动作 → 下载.txt文件 → 进入执行中心 → 创建任务
   ```

2. **场景B: 美的工艺**
   ```
   上传菜谱 → 精细化 → 选择微蒸烤设备 → 生成工艺 
   → 查看workflow步骤 → 下载.json文件 → 进入执行中心 → 创建任务
   ```

3. **场景C: 同一菜谱多设备**
   ```
   同一个菜谱 → 分别为两种设备生成工艺 → 在工艺库查看两份工艺 
   → 在执行中心根据设备类型匹配对应工艺
   ```

---

## 五、注意事项和限制

### 5.1 关键词映射的局限性

美的mapper使用关键词匹配来分类步骤,存在以下局限:
- 复杂步骤可能分类不准确
- 烹饪模式识别依赖关键词
- 温度和时长提取依赖正则表达式

**改进建议**: 如果需要更高准确率,可以在 `midea_function_mapper.py` 中集成LLM来判断action和executor。

### 5.2 设备能力校验

执行中心在创建任务时需要验证设备能力:
```typescript
// CulinaryMaster/src/pages/ProcessExecutionV2.tsx
const canExecute = (device: Device, process: StoredProcessFile) => {
  if (process.deviceType === 'robot') {
    return device.capability.includes('BtbuCookingDeviceAPI');
  } else if (process.deviceType === 'steam_roast') {
    return device.capability.includes('MideaSteamRoastAPI');
  }
  return false;
};
```

### 5.3 真实设备接入

当前实现为**候选动作生成**,不包含真实设备通信:
- 机械臂: 候选函数调用,需人工核对
- 微蒸烤: 候选workflow,需人工确认

真实设备接入需要:
1. 设备认证和连接
2. 指令下发协议
3. 状态反馈和错误处理
4. 安全急停机制

### 5.4 向后兼容

为保证向后兼容:
- 保留了 `/api/auto-recipe/robot-preview` 接口
- 现有工艺文件的 `deviceType` 默认为 `robot`
- localStorage 中的旧数据需要迁移脚本添加 `deviceType` 字段

**迁移脚本** (在浏览器控制台运行):
```javascript
// 为旧设备数据添加 deviceType
const devices = JSON.parse(localStorage.getItem('culinary_devices') || '[]');
const updated = devices.map(device => ({
  ...device,
  deviceType: device.deviceType || (device.capability.includes('BtbuCookingDeviceAPI') ? 'robot' : 'robot')
}));
localStorage.setItem('culinary_devices', JSON.stringify(updated));

// 为旧工艺文件添加 deviceType
const processes = JSON.parse(localStorage.getItem('culinary_processes') || '[]');
const updatedProcesses = processes.map(process => ({
  ...process,
  deviceType: process.deviceType || 'robot'
}));
localStorage.setItem('culinary_processes', JSON.stringify(updatedProcesses));

console.log('迁移完成');
```

---

## 六、实施步骤建议

### 第一阶段: 后端实现 (1-2小时)

1. 创建 `midea_function_mapper.py`
2. 修改 `auto_recipe_service.py`:
   - 实现 `build_device_preview`
   - 保持 `build_robot_preview` 向后兼容
3. 修改 `server.py`:
   - 添加 `/api/auto-recipe/device-preview` 路由
4. 运行后端测试,确保两种设备的工艺都能正确生成

### 第二阶段: 数据模型扩展 (30分钟)

1. 更新 `Device` 模型,添加 `deviceType`
2. 更新 `ProcessFile` 模型,添加 `deviceType`、`workflowSteps`、`mideaWarnings`
3. 更新 `deviceStore.ts` 和 `processStore.ts`

### 第三阶段: 前端API对接 (30分钟)

1. 在 `cookingProcessApi.ts` 中实现 `generateDevicePreview`
2. 在 `processPipelineService.ts` 中更新 `generatePipelineProcess`

### 第四阶段: 前端UI实现 (2-3小时)

1. 创建 `MideaWorkflowViewer.tsx` 组件及样式
2. 更新 `RecipeToProcess` 页面:
   - 添加设备选择下拉框
   - 根据设备类型切换展示组件
3. 更新 `DeviceLibrary` 页面,添加设备类型管理
4. 更新 `ProcessLibrary` 页面,显示设备类型标签

### 第五阶段: 测试和调试 (1-2小时)

1. 端到端测试完整流程
2. 验证数据持久化
3. 验证设备类型匹配
4. 验证下载文件格式

### 第六阶段: 文档和优化 (可选)

1. 更新 `系统功能文档.md`
2. 更新 `CLAUDE_SYSTEM_PROMPT.md`
3. 添加用户使用说明
4. 优化UI细节和错误提示

---

## 七、完成标志

实施完成后,系统应该满足:

- ✅ 设备库支持两种设备类型: 机械臂和微蒸烤
- ✅ 用户可以在"菜谱转工艺文件"页面选择设备
- ✅ 系统根据设备类型生成对应格式的工艺文件
- ✅ 机械臂工艺显示候选函数调用,下载为 `.txt`
- ✅ 微蒸烤工艺显示workflow步骤(action、executor、parameters),下载为 `.json`
- ✅ 工艺文件库正确标识和展示不同设备类型的工艺
- ✅ 执行中心根据设备类型匹配对应工艺
- ✅ 所有API接口正常工作
- ✅ 前端UI根据设备类型动态渲染
- ✅ 数据正确持久化到localStorage
- ✅ 向后兼容,现有功能不受影响

---

## 八、附录

### A. 美的Schema关键字段说明

```json
{
  "cooking_workflow": [
    {
      "step_id": "S1.1",           // 步骤ID
      "action": "PREHEAT",         // 动作: PREHEAT/COOK/OPERATOR_CONFIRM
      "executor": "DEVICE",        // 执行者: DEVICE/HUMAN/SYSTEM
      "instruction": "预热至180℃", // 人类可读指令
      "parameters": {
        "mode": "steam",           // 烹饪模式: steam/roast/steam_roast/grill
        "temperature_c": 180,      // 温度(摄氏度)
        "duration_seconds": 300,   // 时长(秒)
        "note": "备注信息"
      },
      "requires_confirmation": false  // 是否需要人工确认
    }
  ]
}
```

### B. BTBU Schema关键字段说明

```json
{
  "functions": [
    {
      "instance_id": "f1",
      "hyperedge_id": "e1",
      "action": {"name": "Cut", "kind": "primitive"},
      "inputs": ["obj_material_raw"],
      "devices": [{"device_id": "knife01", "name": "Knife01"}],
      "parameters": {
        "temperature_c": null,
        "duration_s": 60,
        "custom": {}
      },
      "expected_state_transitions": [
        {"dimension": "physical", "source": "whole", "target": "strip"}
      ],
      "output_ids": ["obj_material_strip"]
    }
  ]
}
```

### C. 设备能力对照表

| 设备类型 | deviceType | capability | 说明 |
|---------|-----------|-----------|------|
| 烹饪机械臂 | robot | BtbuCookingDeviceAPI | 支持BTBU函数式调用 |
| 微蒸烤一体机 | steam_roast | MideaSteamRoastAPI | 支持美的workflow |

### D. 工艺文件下载格式对照

| 设备类型 | 文件格式 | 文件名示例 | 内容描述 |
|---------|---------|-----------|---------|
| robot | .txt | 宫保鸡丁-v1.0.0-robot.txt | BTBU函数调用文本 |
| steam_roast | .json | 宫保鸡丁-v1.0.0-steam_roast.json | 美的workflow JSON |

---

## 结束语

本实现提示词提供了完整的双设备工艺生成功能的实现方案,包括:
- 详细的后端Mapper实现
- 完整的API接口扩展
- 全面的前端UI适配
- 数据模型扩展
- 测试验证方案

遵循本提示词的步骤,可以在不破坏现有功能的前提下,成功为CulinaryMaster系统添加对美的微蒸烤一体机的支持,实现多设备类型的工艺文件生成和管理。
