import type { Device } from '../models/device';
import type { MideaWorkflowStep, ProcessFile } from '../models/process';
import type { ExecutionTaskStep } from '../models/task';
import { graphStepRows, pipelineRecipes } from '../mock/pipeline';
import { MIDEA_API_CAPABILITY, ROBOT_API_CAPABILITY, seedDevices } from './deviceStore';
import { seedRecipes, type StoredRecipe } from './recipeStore';
import { publishSimulationEvent, publishSimulationRefresh } from './simulation/simulationEventBus';

export type StoredProcessFile = ProcessFile & {
  recipeSnapshot: string;
  steps: ExecutionTaskStep[];
  source: 'sample' | 'mock' | 'external';
  createdAt: string;
  externalOutputFilename?: string;
  externalDishId?: string;
  externalReviewFilename?: string;
  pipelineStatus?: 'complete' | 'pending_review' | 'failed';
  reviewIssues?: string[];
  graphImported?: boolean;
  graphImportError?: string;
  robotWarnings?: string[];
  workflowSteps?: MideaWorkflowStep[];
  mideaWarnings?: string[];
  pipelineError?: string;
  pipelineStage?: string;
  externalFailedFilename?: string;
};

export const processStoreKey = 'culinary-master:process-files:v1';

export function recipeSnapshot(recipe: StoredRecipe): string {
  return JSON.stringify([recipe.name, recipe.ingredients, recipe.steps, recipe.refinedRecipeName, recipe.refinedIngredients, recipe.refinedSteps]);
}

function processContent(recipe: StoredRecipe) {
  const original = seedRecipes().find(item => item.id === recipe.id);
  const sample = recipe.sourceName ? pipelineRecipes[recipe.sourceName] : undefined;
  // Never reuse sample robot commands after the user changes the source recipe.
  if (sample && original && recipeSnapshot(original) === recipeSnapshot(recipe)) {
    return {
      source: 'sample' as const,
      commands: sample.robot.split(/\r?\n/),
      steps: graphStepRows(sample.graph).map(row => ({
        id: row.rowId as string, name: String(row.name), actions: (row.actions ?? []).map(String) as string[],
      })),
    };
  }
  const names = recipe.refinedSteps.length ? recipe.refinedSteps : recipe.steps;
  return {
    source: 'mock' as const,
    commands: ['# 本地工艺：不包含真实设备指令，不进行设备通信', ...names.map((name, index) => `# 步骤 ${index + 1}: ${name}`)],
    steps: names.map((name, index) => ({ id: `mock-${index + 1}`, name, actions: [] })),
  };
}

export function seedProcesses(): StoredProcessFile[] {
  const device = seedDevices().find(item => item.capability.includes(ROBOT_API_CAPABILITY));
  if (!device) return [];
  return seedRecipes().map(recipe => ({
    id: `process-${recipe.id}-${device.id}-v1`, recipeId: recipe.id, deviceId: device.id, deviceType: device.deviceType,
    version: 'v1.0.0', status: 'generated', createdAt: recipe.createdTime,
    recipeSnapshot: recipeSnapshot(recipe), ...processContent(recipe),
  }));
}

export function loadProcesses(): StoredProcessFile[] {
  if (typeof window === 'undefined') return seedProcesses();
  try {
    const raw = window.localStorage.getItem(processStoreKey);
    if (raw === null) return seedProcesses();
    const parsed: unknown = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    return parsed.filter((item): item is StoredProcessFile => {
      if (!item || typeof item !== 'object') return false;
      const file = item as Partial<StoredProcessFile>;
      return typeof file.id === 'string' && typeof file.recipeId === 'string' && typeof file.deviceId === 'string'
        && (file.deviceType === undefined || file.deviceType === 'robot' || file.deviceType === 'steam_roast')
        && typeof file.version === 'string' && typeof file.recipeSnapshot === 'string' && typeof file.createdAt === 'string'
        && (file.status === 'generated' || file.status === 'published' || file.status === 'draft' || file.status === 'review' || file.status === 'failed' || file.status === 'archived')
        && (file.source === 'sample' || file.source === 'mock' || file.source === 'external')
        && Array.isArray(file.commands) && file.commands.every(line => typeof line === 'string')
        && Array.isArray(file.steps) && file.steps.every(step => typeof step?.id === 'string' && typeof step?.name === 'string'
          && Array.isArray(step.actions) && step.actions.every(action => typeof action === 'string'))
        && (file.reviewIssues === undefined || (Array.isArray(file.reviewIssues) && file.reviewIssues.every(issue => typeof issue === 'string')))
        && (file.robotWarnings === undefined || (Array.isArray(file.robotWarnings) && file.robotWarnings.every(issue => typeof issue === 'string')))
        && (file.mideaWarnings === undefined || (Array.isArray(file.mideaWarnings) && file.mideaWarnings.every(issue => typeof issue === 'string')))
        && (file.workflowSteps === undefined || (Array.isArray(file.workflowSteps) && file.workflowSteps.every(step => typeof step?.step_id === 'string' && typeof step.instruction === 'string')))
        && (file.pipelineStatus === undefined || ['complete', 'pending_review', 'failed'].includes(file.pipelineStatus))
        && (file.externalOutputFilename === undefined || typeof file.externalOutputFilename === 'string')
        && (file.externalDishId === undefined || typeof file.externalDishId === 'string')
        && (file.externalReviewFilename === undefined || typeof file.externalReviewFilename === 'string')
        && (file.graphImported === undefined || typeof file.graphImported === 'boolean')
        && (file.graphImportError === undefined || typeof file.graphImportError === 'string')
        && (file.pipelineError === undefined || typeof file.pipelineError === 'string')
        && (file.pipelineStage === undefined || typeof file.pipelineStage === 'string')
        && (file.externalFailedFilename === undefined || typeof file.externalFailedFilename === 'string');
    }).map(file => ({ ...file, deviceType: file.deviceType ?? 'robot' }));
  } catch {
    return [];
  }
}

export function saveProcesses(files: StoredProcessFile[]) {
  if (typeof window !== 'undefined') {
    window.localStorage.setItem(processStoreKey, JSON.stringify(files));
    publishSimulationRefresh();
  }
}

export function updateProcessStatus(processId: string, status: StoredProcessFile['status']): StoredProcessFile | undefined {
  const files = loadProcesses();
  const current = files.find(file => file.id === processId);
  if (!current) return undefined;
  const updated = { ...current, status };
  saveProcesses(files.map(file => file.id === processId ? updated : file));
  publishSimulationEvent({ domain: 'process', type: status === 'generated' ? 'process.generated' : 'process.generation-stage', recipeId: current.recipeId, resourceId: processId, resourceName: current.version, phase: status, progress: 100, message: `工艺文件${status === 'published' ? '已发布' : status === 'archived' ? '已归档' : '状态已更新'}：${current.version}` });
  return updated;
}

export function findProcess(files: StoredProcessFile[], recipe: StoredRecipe, deviceId: string): StoredProcessFile | undefined {
  return files.filter(file => file.recipeId === recipe.id && file.deviceId === deviceId
    && (file.status === 'generated' || file.status === 'published') && file.steps.length > 0
    && file.recipeSnapshot === recipeSnapshot(recipe))
    .sort((a, b) => b.createdAt.localeCompare(a.createdAt))[0];
}

export function findExecutableProcess(files: StoredProcessFile[], recipe: StoredRecipe, deviceId: string, processId: string): StoredProcessFile | undefined {
  return files.find(file => file.id === processId && file.recipeId === recipe.id && file.deviceId === deviceId
    && (file.status === 'generated' || file.status === 'published') && file.steps.length > 0
    && file.recipeSnapshot === recipeSnapshot(recipe));
}

export function generateMockProcess(recipe: StoredRecipe, device: Device): StoredProcessFile {
  const capability = device.deviceType === 'steam_roast' ? MIDEA_API_CAPABILITY : ROBOT_API_CAPABILITY;
  if (!device.capability.includes(capability)) throw new Error('设备未声明当前工艺所需的接口能力。');
  const content = processContent(recipe);
  if (!content.steps.length) throw new Error('菜谱没有可执行步骤，请先完善菜谱。');
  const files = loadProcesses();
  const version = files.filter(file => file.recipeId === recipe.id && file.deviceId === device.id).length + 1;
  const workflowSteps: MideaWorkflowStep[] | undefined = device.deviceType === 'steam_roast' ? content.steps.map((step, index) => ({
    step_id: `S${index + 1}`, action: /蒸|烤|煮|炖|加热/.test(step.name) ? 'COOK' : 'OPERATOR_CONFIRM',
    executor: /蒸|烤|煮|炖|加热/.test(step.name) ? 'DEVICE' : 'HUMAN', instruction: step.name,
    parameters: {}, requires_confirmation: !/蒸|烤|煮|炖|加热/.test(step.name), source_step_numbers: [index + 1],
  })) : undefined;
  const commands = workflowSteps ? [JSON.stringify({ recipe_name: recipe.name, device_type: 'steam_roast', schema_version: '1.0', cooking_workflow: workflowSteps }, null, 2)] : content.commands;
  const file: StoredProcessFile = {
    id: `process-${crypto.randomUUID()}`, recipeId: recipe.id, deviceId: device.id, deviceType: device.deviceType,
    version: `v${version}.0.0`, status: 'generated', recipeSnapshot: recipeSnapshot(recipe),
    createdAt: new Date().toISOString(), ...content, commands, workflowSteps,
  };
  saveProcesses([...files, file]);
  publishSimulationEvent({
    domain: 'process', type: 'process.generated', recipeId: recipe.id, recipeName: recipe.name,
    resourceId: file.id, resourceName: file.version, phase: 'complete', progress: 100,
    message: '工艺已生成：' + recipe.name + ' · ' + file.version,
  });
  return file;
}
