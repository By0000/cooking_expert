import type { Device } from '../models/device';
import type { ExecutionLog, ExecutionTask, ExecutionTaskStatus } from '../models/task';
import { deviceDispatchIssue, loadDevices } from './deviceStore';
import { findExecutableProcess, loadProcesses, type StoredProcessFile } from './processStore';
import { loadRecipes, type StoredRecipe } from './recipeStore';
import { publishSimulationEvent, publishSimulationRefresh } from './simulation/simulationEventBus';

export const executionTaskStoreKey = 'culinary-master:execution-tasks:v1';
export const executionTasksChanged = 'culinary-master:execution-tasks-changed';
export const simulationStepMs = 3000;
export const taskStatusLabels: Record<ExecutionTaskStatus, string> = {
  pending: '等待执行', running: '执行中', completed: '已完成', failed: '执行失败', cancelled: '已取消',
};

function isTask(value: unknown): value is ExecutionTask {
  if (!value || typeof value !== 'object') return false;
  const task = value as Partial<ExecutionTask>;
  return typeof task.id === 'string' && typeof task.recipeId === 'string'
    && typeof task.deviceId === 'string' && typeof task.processId === 'string'
    && typeof task.status === 'string' && Object.hasOwn(taskStatusLabels, task.status)
    && typeof task.createdAt === 'string' && typeof task.updatedAt === 'string'
    && typeof task.recipeName === 'string' && typeof task.deviceName === 'string' && typeof task.processVersion === 'string'
    && Array.isArray(task.commands) && task.commands.every(line => typeof line === 'string')
    && Array.isArray(task.steps) && task.steps.length > 0
    && task.steps.every(step => typeof step?.id === 'string' && typeof step?.name === 'string'
      && Array.isArray(step.actions) && step.actions.every(action => typeof action === 'string'))
    && Number.isInteger(task.completedSteps) && Number(task.completedSteps) >= 0 && Number(task.completedSteps) <= task.steps.length
    && (task.status !== 'running' || (Number(task.completedSteps) < task.steps.length
      && typeof task.nextStepAt === 'string' && Number.isFinite(Date.parse(task.nextStepAt))))
    && Array.isArray(task.logs) && task.logs.every(log => typeof log?.id === 'string'
      && typeof log.message === 'string' && typeof log.timestamp === 'string');
}

export function loadExecutionTasks(): ExecutionTask[] {
  if (typeof window === 'undefined') return [];
  try {
    const raw = window.localStorage.getItem(executionTaskStoreKey);
    if (raw === null) return [];
    const parsed: unknown = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed.filter(isTask) : [];
  } catch {
    return [];
  }
}

export function saveExecutionTasks(tasks: ExecutionTask[]) {
  if (typeof window === 'undefined') return;
  window.localStorage.setItem(executionTaskStoreKey, JSON.stringify(tasks));
  window.dispatchEvent(new Event(executionTasksChanged));
  publishSimulationRefresh();
}

function addLog(task: ExecutionTask, message: string, timestamp: string, level: ExecutionLog['level'] = 'info'): ExecutionTask {
  return { ...task, updatedAt: timestamp, logs: [...task.logs, { id: `log-${crypto.randomUUID()}`, message, timestamp, level }] };
}

function persistTask(task: ExecutionTask): ExecutionTask {
  const tasks = loadExecutionTasks();
  saveExecutionTasks([task, ...tasks.filter(item => item.id !== task.id)]);
  return task;
}

export function createExecutionTask(recipe: StoredRecipe, device: Device, process: StoredProcessFile): ExecutionTask {
  const currentRecipe = loadRecipes().find(item => item.id === recipe.id);
  const currentDevice = loadDevices().find(item => item.id === device.id);
  const issue = deviceDispatchIssue(currentDevice);
  if (!currentRecipe || !currentDevice || issue) throw new Error(issue || '菜谱或设备已被删除，请重新选择。');
  const currentProcess = findExecutableProcess(loadProcesses(), currentRecipe, device.id, process.id);
  if (currentProcess?.id !== process.id) throw new Error('工艺文件已失效，请重新加载或生成。');
  const existing = loadExecutionTasks().find(task => task.recipeId === recipe.id && task.deviceId === device.id
    && task.processId === process.id && (task.status === 'pending' || task.status === 'running'));
  if (existing) return existing;
  const timestamp = new Date().toISOString();
  const task: ExecutionTask = {
    id: `TASK-${Date.now()}-${crypto.randomUUID().slice(0, 8).toUpperCase()}`,
    recipeId: recipe.id, deviceId: device.id, processId: process.id, status: 'pending', logs: [],
    createdAt: timestamp, updatedAt: timestamp, recipeName: currentRecipe.name, deviceName: currentDevice.name,
    processVersion: process.version, steps: process.steps.map(step => ({ ...step, actions: [...step.actions] })),
    commands: [...process.commands], completedSteps: 0,
  };
  const created = persistTask(addLog(task, '任务已创建，工艺快照已保存，等待执行。', timestamp));
  publishSimulationEvent({
    domain: 'task', type: 'task.created', recipeId: created.recipeId, recipeName: created.recipeName,
    resourceId: created.id, resourceName: created.deviceName, phase: 'pending',
    message: '任务已创建：' + created.recipeName + '，等待执行',
  });
  return created;
}

export function startExecutionTask(id: string): ExecutionTask {
  const tasks = loadExecutionTasks();
  const task = tasks.find(item => item.id === id);
  if (!task) throw new Error('任务不存在。');
  if (task.status !== 'pending') return task;
  const recipe = loadRecipes().find(item => item.id === task.recipeId);
  const issue = deviceDispatchIssue(loadDevices().find(item => item.id === task.deviceId));
  if (issue) throw new Error(issue);
  if (!recipe || !findExecutableProcess(loadProcesses(), recipe, task.deviceId, task.processId)) {
    throw new Error('任务关联的菜谱或工艺已改变，请取消该任务并重新创建。');
  }
  if (tasks.some(item => item.deviceId === task.deviceId && item.status === 'running')) {
    throw new Error('该设备已有任务执行中，请等待完成。');
  }
  const now = Date.now();
  // Keep the first step active for one simulation interval, then let the
  // execution-center scheduler advance it automatically.
  const running: ExecutionTask = { ...task, status: 'running', nextStepAt: new Date(now + simulationStepMs).toISOString() };
  const started = persistTask(addLog(running, '执行开始；步骤1：' + task.steps[0].name, new Date(now).toISOString()));
  publishSimulationEvent({
    domain: 'task', type: 'task.started', recipeId: started.recipeId, recipeName: started.recipeName,
    resourceId: started.id, resourceName: started.deviceName, phase: started.steps[0].name, progress: 0,
    message: '执行开始：' + started.recipeName + ' · ' + started.steps[0].name,
  });
  return started;
}

export function cancelExecutionTask(id: string): ExecutionTask {
  const task = loadExecutionTasks().find(item => item.id === id);
  if (!task) throw new Error('任务不存在。');
  if (task.status !== 'running' && task.status !== 'pending') return task;
  const cancelled = persistTask(addLog({ ...task, status: 'cancelled', nextStepAt: undefined }, '任务已取消。', new Date().toISOString(), 'warning'));
  publishSimulationEvent({
    domain: 'task', type: 'task.cancelled', recipeId: cancelled.recipeId, recipeName: cancelled.recipeName,
    resourceId: cancelled.id, resourceName: cancelled.deviceName, phase: 'cancelled',
    message: '任务已取消：' + cancelled.recipeName,
  });
  return cancelled;
}

// Pure transitions keep each explicit "next step" action deterministic.
export function advanceExecutionTask(task: ExecutionTask, now: number): ExecutionTask {
  let next = task;
  while (next.status === 'running' && next.nextStepAt && now >= Date.parse(next.nextStepAt)) {
    const timestamp = next.nextStepAt;
    const index = next.completedSteps;
    const completedSteps = index + 1;
    next = addLog({ ...next, completedSteps }, `步骤${completedSteps}已完成：${next.steps[index].name}`, timestamp);
    if (completedSteps === next.steps.length) {
      next = addLog({ ...next, status: 'completed', nextStepAt: undefined }, '全部步骤已完成，未发送任何真实设备指令。', timestamp);
    } else {
      next = addLog({ ...next, nextStepAt: new Date(Date.parse(timestamp) + simulationStepMs).toISOString() },
        `步骤${completedSteps + 1}开始：${next.steps[completedSteps].name}`, timestamp);
    }
  }
  return next;
}

function publishTaskProgress(previous: ExecutionTask, updated: ExecutionTask, issue?: string) {
  if (updated.status === 'failed') {
    publishSimulationEvent({
      domain: 'task', type: 'task.failed', recipeId: updated.recipeId, recipeName: updated.recipeName,
      resourceId: updated.id, resourceName: updated.deviceName, phase: 'failed',
      message: '任务失败：' + updated.recipeName + (issue ? ' · ' + issue : ''),
    });
    return;
  }
  for (let index = previous.completedSteps; index < updated.completedSteps; index += 1) {
    const completed = index + 1;
    const finished = completed === updated.steps.length;
    publishSimulationEvent({
      domain: 'task', type: finished ? 'task.completed' : 'task.step-completed',
      recipeId: updated.recipeId, recipeName: updated.recipeName, resourceId: updated.id,
      resourceName: updated.deviceName, phase: updated.steps[index].name,
      progress: Math.round(completed / updated.steps.length * 100),
      message: finished ? '任务已完成：' + updated.recipeName : '执行步骤 ' + completed + '/' + updated.steps.length + '：' + updated.steps[index].name,
    });
  }
}

export function advanceExecutionStep(id: string): ExecutionTask {
  const task = loadExecutionTasks().find(item => item.id === id);
  if (!task) throw new Error('任务不存在。');
  if (task.status !== 'running') return task;
  const issue = deviceDispatchIssue(loadDevices().find(device => device.id === task.deviceId));
  if (issue) {
    const failed = persistTask(addLog({ ...task, status: 'failed', nextStepAt: undefined }, `执行中止：${issue}`, new Date().toISOString(), 'error'));
    publishTaskProgress(task, failed, issue);
    return failed;
  }
  const updated = advanceExecutionTask(task, Date.parse(task.nextStepAt ?? new Date().toISOString()));
  if (updated === task) return task;
  const advanced = persistTask(updated);
  publishTaskProgress(task, advanced);
  return advanced;
}
