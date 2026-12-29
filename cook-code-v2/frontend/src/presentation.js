export const toolNames = {
  list_recipes: '查询菜谱库', compile_recipe: '编译菜谱', get_process: '查询或生成标准工艺',
  list_devices: '查询设备能力', build_execution: '生成或复用执行工艺', query_graph: '查询知识图谱', get_assets: '查询资产与版本',
};

const words = {
  STOP_HEATING: '停止加热', REMOVE_FOOD: '盛出', MARINATE: '腌制', SLICE: '切配', WEIGH: '称量', MIX: '拌匀',
  STIR_FRY: '翻炒', HEAT: '加热', ADD_MEDIUM: '添加介质', ADD_INGREDIENT: '添加食材', STIR: '搅拌',
  HUMAN_DEVICE: '人机协作', MULTI_DEVICE: '多设备协作',
  SEQUENTIAL: '顺序控制', TIME_BASED: '时间控制', STATE_BASED: '状态控制', CONFIRMATION_BASED: '人工确认控制', HYBRID: '混合控制',
  BOUND: '已绑定', PARTIALLY_BOUND: '部分绑定', UNBOUND: '未绑定', UNSUPPORTED: '不支持',
  EXECUTABLE: '可执行', PARTIALLY_ADAPTED: '部分适配',
  Tag: '标签', Phase: '阶段', Abstract: '抽象步骤', HAS_TAG: '包含标签', HAS_PHASE: '包含阶段', HAS_ABSTRACT: '包含抽象步骤',
  PREHEAT: '预热', BOIL: '煮制', WAIT: '等待', STOP: '停止加热', PLATE: '装盘',
  action: '动作', input: '输入', output: '输出', tool: '工具',
  DEFINED_BY: '状态定义', HAS_STANDARD_FUNCTION: '包含标准功能', PERFORMS: '执行动作', IMPLEMENTS: '功能对应',
  time: '时间处理', shape: '形态处理', ingredient_amount: '用量处理', temperature: '温度处理', other: '其他处理',
  resolved: '已批准', rejected: '已拒绝', resume_failed: '恢复异常可重试', duplicate_conflict: '同名内容冲突',
  deleted: '已删除', restored: '已恢复', current: '当前有效', stale: '需要更新', all: '全部',
  created: '创建审核', edit_saved: '保存修改', approved: '批准审核', resume_validation_failed: '校验未通过',
  legacy: '历史资产待核验', unverified: '尚未核验', graph: '历史图谱', structured_graph: '图谱', execution: '历史设备执行参考', draft: '历史草稿', intermediate: '历史阶段记录', review: '历史人工审核', standardized: '历史标准化记录', frontend_recipe: '历史菜谱文件', raw_text: '原始菜谱文本',
  ...toolNames,
  HIT: '已复用', MISS: '新建或未命中', STALE: '需要更新', REAL: '已接入', MOCK: '未配置', EXPERIMENTAL: '离线可用',
  demo_rules: '规则演示', llm: '模型模式', complete: '已完成', completed: '已完成', succeeded: '已精细化', running: '处理中', queued: '等待处理',
  pending_review: '等待人工审核', requires_review: '需要人工确认', failed: '处理失败', error: '发生错误', timeout: '处理超时', limit: '达到调用上限',
  missing: '未找到', needs_input: '需要补充信息', needs_recipe_id: '请选择菜谱', needs_process: '缺少标准工艺',
  pending: '等待同步', imported: '已同步', offline: '离线模式', configured: '已配置', sync: '同步模式',
  plan: '分析需求', tool_start: '开始调用', tool_result: '取得结果', compile: '菜谱编译',
  adapt: '读取菜谱', standardize: '整理菜谱', classify: '步骤分类', refine: '细化步骤', structure: '结构化整理', validate: '菜谱校验', finalize: '汇总结果',
  recipe: '菜谱', process: '标准工艺', artifact: '执行工艺', canonical: '标准化菜谱', raw: '原始菜谱', refined: '细化菜谱',
  root: '完整工艺', stage: '工艺阶段', abstract: '操作分组', leaf: '具体步骤',
  Ingredient: '食材', Action: '动作', Tool: '工具', StandardFunction: '标准功能', Recipe: '菜谱', Hyperedge: '烹饪步骤',
  State: '食材状态', StateOccurrence: '状态记录', StateDefinition: '状态定义',
  DEPENDS_ON: '前置依赖', INPUT: '输入状态', OUTPUT: '输出状态', USES_TOOL: '使用工具',
  USES_INGREDIENT: '使用食材', HAS_STEP: '包含步骤', HAS_INGREDIENT: '包含食材',
  ingredient: '食材', seasoning: '调味料', HUMAN: '人工操作', DEVICE: '设备操作', OPERATOR_CONFIRM: '人工确认', COOK: '烹饪',
  steam_roast: '蒸烤', steam: '蒸汽', roast: '烘烤', grill: '烧烤', generic: '通用设备',
  g: '克', kg: '千克', ml: '毫升', mL: '毫升', L: '升', min: '分钟', s: '秒', ms: '毫秒', W: '瓦',
  true: '是', false: '否', null: '未记录', valid: '有效', adapter_available: '可生成工艺',
};

export function label(value, fallback = '待确认') {
  return words[value] || fallback;
}

export const recipeCompileSteps = '① 精细化菜谱 → ② 图谱生成 → ③ 标准工艺生成';
export function recipeCompileStep(stage) {
  if (['adapt', 'standardize', 'refine', 'refined_saved'].includes(stage)) return '① 精细化菜谱';
  if (['structure', 'validate', 'finalize'].includes(stage)) return '② 图谱生成';
  if (stage === 'process') return '③ 标准工艺生成';
  return stage === 'queued' ? '等待处理' : '正在处理';
}

export function chinese(value, fallback = '暂无中文说明') {
  if (value === null || value === undefined || value === '') return fallback;
  if (typeof value === 'boolean') return value ? '是' : '否';
  const source = String(value);
  if (words[source]) return words[source];
  const translated = source.replace(/[A-Za-z_][A-Za-z0-9_./:\\%+-]*/g, part => words[part] || '');
  return /[\u3400-\u9fff]/.test(translated) || /^\d+(?:\.\d+)?$/.test(translated) ? translated.replace(/\s{2,}/g, ' ').trim() : fallback;
}

export function recipeName(row) {
  const value = row?.name || row?.recipe_name || row?.canonical?.name || row?.recipe_id?.replace(/^dish_/, '');
  return chinese(value, '未命名菜谱');
}

export function executionBody(result) {
  const artifact = result?.artifact || result?.payload || result || {};
  const body = artifact.payload || artifact;
  return body.execution ? { ...body.execution, audit: body.audit } : body;
}

export function warningText(value) {
  const text = String(value);
  if (/^\[E\d+\]/.test(text) && /[\u3400-\u9fff]/.test(text)) return text;
  const step = text.match(/^(?:s|S)(\d+):?\s*/)?.[1];
  const prefix = step ? `第 ${step} 步：` : '';
  if (text.includes('unsupported material')) return prefix + '物料暂不支持：' + chinese(text.split('unsupported material')[1], '未识别物料');
  if (text.includes('unsupported/no-op')) return prefix + '此操作未被设备适配器识别，需要人工处理。';
  if (text.includes('duration defaulted')) return prefix + '烹饪时长使用了默认值，请人工核对。';
  if (text.includes('mode not recognized')) return prefix + '未识别烹饪模式，请人工确认。';
  if (text.includes('temperature missing')) return prefix + '缺少温度参数，请补充后确认。';
  if (text.includes('lead time exceeds')) return '投料提前量超过等待时长，请人工检查。';
  return chinese(text, '此步骤需要人工检查，暂不能确认完整可执行。');
}

export function callText(value) {
  const call = String(value);
  const material = call.match(/deliver_(ingredient|seasoning)\("(.*)"\)/);
  if (material) return `${material[1] === 'ingredient' ? '投放食材' : '投放调味料'}：${chinese(material[2])}`;
  if (call.includes('device.cooking')) {
    const power = call.match(/set_power=(\d+)/)?.[1];
    return `加热烹饪${power ? `，功率 ${power} 瓦` : ''}，${call.includes('is_rotate=True') ? '开启搅拌' : '不搅拌'}`;
  }
  const wait = call.match(/duration_ms=(\d+)/)?.[1];
  if (wait) return `等待 ${Number(wait) / 1000} 秒`;
  if (call.includes('device.plating')) return '完成装盘';
  return '此设备操作需要人工确认';
}

export function requestError(error) {
  if (error?.status === 409 && typeof error?.detail?.message === 'string') return error.detail.message;
  if (error?.status === 429) return '当前任务较多，请等待已有任务结束后重试。';
  if (error?.status === 404) return '没有找到对应菜谱、资产或任务，请刷新后重新选择。';
  if (error?.status === 409) return '标准工艺缺失或已经失效，请先查询或生成有效的标准工艺。';
  if (error?.status === 422) return '输入信息不完整或格式不正确，请检查后再提交。';
  if (error instanceof TypeError) return '暂时无法连接服务，请确认后端已启动，并检查网络连接。';
  return chinese(error?.message, '请求未能完成，请检查模型配置或后端服务。');
}
