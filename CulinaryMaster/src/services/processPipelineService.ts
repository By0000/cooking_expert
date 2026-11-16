import type { Device } from '../models/device';
import type { ExecutionTaskStep } from '../models/task';
import type { StoredRecipe } from './recipeStore';
import type { StoredProcessFile } from './processStore';
import { getDevicePreview, importAutoRecipeGraph, runAutoRecipe, type AutoRecipeOutput } from './cookingProcessApi';
import { recipeSnapshot } from './processStore';
import { cuisineTagValues } from './recipeGraphResolver';

export type PipelineProcessResult =
  | { status: 'generated'; file: StoredProcessFile; graphError?: string; cuisineTags: string[] }
  | { status: 'pending_review'; file: StoredProcessFile; issues: string[] }
  | { status: 'failed'; file: StoredProcessFile; issues: string[] };

const isoNow = () => new Date().toISOString();

function toExecutionSteps(output: AutoRecipeOutput): ExecutionTaskStep[] {
  const dishId = String(output.dish?.dish_id ?? 'dish');
  const steps = output.steps ?? {};
  const result: ExecutionTaskStep[] = [];
  const phases = [...(output.phases ?? [])].sort((a, b) => Number(a.ord ?? 0) - Number(b.ord ?? 0));

  phases.forEach(phase => {
    const order = Number(phase.ord ?? 0);
    const abstracts = output.abstracts?.[String(order)] ?? [];
    abstracts.forEach((abstract, index) => {
      const abstractId = `${dishId}_ph${order}_ab${index}`;
      (steps[abstractId] ?? []).forEach((step, stepIndex) => {
        const name = String(step.name ?? '').trim();
        if (!name) return;
        result.push({
          id: `${abstractId}/${String(step.step_id ?? stepIndex + 1)}`,
          name,
          actions: Array.isArray(step.actions) ? step.actions.map(String) : [],
        });
      });
    });
  });

  if (!result.length) {
    Object.entries(steps).forEach(([abstractId, group]) => group.forEach((step, index) => {
      const name = String(step.name ?? '').trim();
      if (name) result.push({ id: `${abstractId}/${String(step.step_id ?? index + 1)}`, name, actions: Array.isArray(step.actions) ? step.actions.map(String) : [] });
    }));
  }
  return result;
}

function pipelineIssueMessages(issues: Array<{ message?: string; [key: string]: unknown }> = []) {
  return issues.map(issue => String(issue.message ?? JSON.stringify(issue))).filter(Boolean);
}

function buildReviewFile(recipe: StoredRecipe, device: Device, result: Awaited<ReturnType<typeof runAutoRecipe>>, version: string): StoredProcessFile {
  const issues = pipelineIssueMessages(result.issues);
  return {
    id: `process-review-${recipe.id}-${Date.now()}`,
    recipeId: recipe.id,
    deviceId: device.id,
    deviceType: device.deviceType,
    version,
    status: 'review',
    recipeSnapshot: recipeSnapshot(recipe),
    commands: [],
    steps: [],
    source: 'external',
    createdAt: isoNow(),
    externalDishId: result.dish_id,
    externalReviewFilename: result.review_filename,
    pipelineStatus: 'pending_review',
    reviewIssues: issues,
    graphImported: false,
  };
}

function buildFailedFile(recipe: StoredRecipe, device: Device, result: Awaited<ReturnType<typeof runAutoRecipe>>, version: string): StoredProcessFile {
  const failureMessage = result.failure?.error_message || result.message || '流水线执行失败';
  return {
    id: `process-failed-${recipe.id}-${Date.now()}`,
    recipeId: recipe.id,
    deviceId: device.id,
    deviceType: device.deviceType,
    version,
    status: 'failed',
    recipeSnapshot: recipeSnapshot(recipe),
    commands: [],
    steps: [],
    source: 'external',
    createdAt: isoNow(),
    externalFailedFilename: result.failed_filename,
    pipelineStatus: 'failed',
    pipelineStage: result.stage,
    pipelineError: failureMessage,
    graphImported: false,
  };
}

function buildOutputIntegrationFailure(
  recipe: StoredRecipe,
  device: Device,
  version: string,
  outputFilename: string,
  output: AutoRecipeOutput,
  executionSteps: ExecutionTaskStep[],
  graphImported: boolean,
  graphError: string | undefined,
  integrationStage: string,
  message: string,
): StoredProcessFile {
  return {
    id: `process-failed-${crypto.randomUUID()}`,
    recipeId: recipe.id,
    deviceId: device.id,
    deviceType: device.deviceType,
    version,
    status: 'failed',
    recipeSnapshot: recipeSnapshot(recipe),
    commands: [],
    steps: executionSteps,
    source: 'external',
    createdAt: isoNow(),
    externalOutputFilename: outputFilename,
    externalDishId: String(output.dish?.dish_id ?? ''),
    pipelineStatus: 'failed',
    pipelineStage: integrationStage,
    pipelineError: message,
    graphImported,
    graphImportError: graphError,
  };
}

export async function generatePipelineProcess(recipe: StoredRecipe, device: Device, version: string): Promise<PipelineProcessResult> {
  const ingredients = recipe.refinedIngredients?.length
    ? recipe.refinedIngredients
    : recipe.ingredients.map(item => [item.name, item.amount || '', item.unit].filter(Boolean).join(' '));
  const steps = recipe.refinedSteps.length ? recipe.refinedSteps : recipe.steps;
  if (!ingredients.length || !steps.length) throw new Error('精细化菜谱缺少食材或步骤，请先在烹饪大师复刻中完成并保存。');

  const run = await runAutoRecipe({ name: recipe.refinedRecipeName || recipe.name, ingredients, steps });
  if (run.status === 'pending_review') {
    return { status: 'pending_review', file: buildReviewFile(recipe, device, run, version), issues: pipelineIssueMessages(run.issues) };
  }
  if (run.status !== 'ok') {
    const file = buildFailedFile(recipe, device, run, version);
    return { status: 'failed', file, issues: [file.pipelineError ?? `流水线在 ${run.stage || '未知阶段'} 阶段失败`] };
  }

  const output = run.final_json;
  const outputFilename = run.output_filename;
  if (!output || !outputFilename || !output.dish?.dish_id) throw new Error('流水线已返回成功状态，但缺少图谱 JSON 或输出文件编号。');
  const cuisineTags = cuisineTagValues(output.tags);

  const [previewResult, graphResult] = await Promise.allSettled([
    getDevicePreview(outputFilename, device.deviceType),
    importAutoRecipeGraph(outputFilename),
  ]);
  const graphError = graphResult.status === 'rejected'
    ? graphResult.reason instanceof Error ? graphResult.reason.message : '图谱导入失败'
    : graphResult.value.skipped_abstract_groups?.length ? `部分抽象步骤未导入：${graphResult.value.skipped_abstract_groups.join('、')}` : undefined;
  const executionSteps = toExecutionSteps(output);
  const graphImported = graphResult.status === 'fulfilled';
  if (previewResult.status === 'rejected' || !executionSteps.length) {
    const integrationStage = previewResult.status === 'rejected' ? 'device-preview' : 'execution-step-mapping';
    const message = previewResult.status === 'rejected'
      ? previewResult.reason instanceof Error ? previewResult.reason.message : '设备候选工艺生成失败'
      : '流水线结果没有可用于执行中心的具体步骤。';
    const file = buildOutputIntegrationFailure(recipe, device, version, outputFilename, output, executionSteps, graphImported, graphError, integrationStage, message);
    return { status: 'failed', file, issues: graphError ? [message, graphError] : [message] };
  }
  const preview = previewResult.value;
  const warnings = preview.warnings ?? [];
  const commands = device.deviceType === 'steam_roast'
    ? preview.text.split(/\r?\n/)
    : [...(preview.calls ?? []), ...warnings.map(warning => `# 人工核对警告：${warning}`)];
  const file: StoredProcessFile = {
    id: `process-${crypto.randomUUID()}`,
    recipeId: recipe.id,
    deviceId: device.id,
    deviceType: device.deviceType,
    version,
    status: 'generated',
    recipeSnapshot: recipeSnapshot(recipe),
    commands,
    steps: executionSteps,
    source: 'external',
    createdAt: isoNow(),
    externalOutputFilename: outputFilename,
    externalDishId: String(output.dish.dish_id),
    pipelineStatus: 'complete',
    graphImported,
    graphImportError: graphError,
    robotWarnings: device.deviceType === 'robot' ? warnings : undefined,
    workflowSteps: device.deviceType === 'steam_roast' ? preview.workflow_steps : undefined,
    mideaWarnings: device.deviceType === 'steam_roast' ? warnings : undefined,
  };
  return { status: 'generated', file, graphError, cuisineTags };
}
