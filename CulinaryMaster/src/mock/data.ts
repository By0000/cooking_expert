import type { CookingFunction, CookingStep, GraphEdge, GraphNode } from '../types/cooking';

export const videoSteps: CookingStep[] = [
  { id: 1, title: '五花肉切块', time: '00:12–00:36', action: '切', ingredient: '猪五花肉', tool: '菜刀 / 砧板', state: '整块 → 3cm 均匀块', text: '将猪五花肉切成约 3cm × 3cm 的均匀块状。' },
  { id: 2, title: '冷水焯水', time: '00:37–01:28', action: '焯水', ingredient: '五花肉块、姜片', tool: '汤锅', state: '生肉 → 去除血沫', text: '五花肉冷水下锅，加入姜片，加热至沸腾并焯水 3 分钟。' },
  { id: 3, title: '煸炒上色', time: '01:29–02:18', action: '煸炒', ingredient: '焯水五花肉', tool: '智能炒锅', state: '白色 → 表面金黄', text: '锅温升至 180℃，将五花肉煸炒 4 分钟，至表面呈金黄色。' },
  { id: 4, title: '调味炖煮', time: '02:19–04:42', action: '炖煮', ingredient: '五花肉、冰糖、生抽、老抽', tool: '智能炒锅', state: '上色 → 软烂入味', text: '加入冰糖、生抽与老抽，注水后保持 95℃ 炖煮 40 分钟。' },
  { id: 5, title: '大火收汁', time: '04:43–05:26', action: '收汁', ingredient: '炖煮五花肉', tool: '智能炒锅', state: '汤汁较多 → 浓稠挂汁', text: '升温至 200℃ 收汁约 3 分钟，直至汤汁浓稠并均匀包裹肉块。' }
];

export const refinements = [
  { raw: '将肉切块。', refined: '将猪五花肉切成约 3cm × 3cm × 3cm 的均匀块状。', tags: ['对象明确', '尺寸补全'] },
  { raw: '肉放锅里焯一下。', refined: '五花肉冷水下锅，加热至 100℃，沸腾后焯水 180s，撇除表面血沫。', tags: ['温度', '时长', '终止条件'] },
  { raw: '锅里放油炒一下。', refined: '炒锅预热至 180℃，加入 15mL 食用油，中火以 30rpm 翻炒 240s，至肉块表面金黄。', tags: ['设备', '用量', '动作参数'] },
  { raw: '加调料炖熟。', refined: '加入冰糖 20g、生抽 25mL、老抽 8mL和清水 600mL，95℃加盖炖煮 2400s，至肉块软烂。', tags: ['配方量化', '状态条件'] }
];

export const cookingFunctions: CookingFunction[] = [
  { id: 'CookingFunction_01', nodeId: 'op-cut', name: '五花肉切块', operation: 'CUT', input: 'Pork_Belly_Raw', device: 'KnifeStation_01', temperature: '室温', duration: '120s', condition: 'size = 30×30×30mm', output: 'Pork_Belly_Cubed' },
  { id: 'CookingFunction_02', nodeId: 'op-boil', name: '冷水焯水', operation: 'BOIL', input: 'Pork_Belly_Cubed', device: 'Pot_01', temperature: '100℃', duration: '180s', condition: 'foam_removed = true', output: 'Pork_Belly_Blanched' },
  { id: 'CookingFunction_03', nodeId: 'op-fry', name: '煸炒上色', operation: 'FRY', input: 'Pork_Belly_Blanched', device: 'SmartPan_01', temperature: '180℃', duration: '240s', speed: '30 rpm', condition: 'surface_color = golden', output: 'Pork_Belly_Fried' },
  { id: 'CookingFunction_04', nodeId: 'op-stew', name: '调味炖煮', operation: 'STEW', input: 'Pork_Belly_Fried', device: 'SmartPan_01', temperature: '95℃', duration: '2400s', speed: '8 rpm', condition: 'texture = tender', output: 'Pork_Belly_Braised' },
  { id: 'CookingFunction_05', nodeId: 'op-reduce', name: '大火收汁', operation: 'REDUCE', input: 'Pork_Belly_Braised', device: 'SmartPan_01', temperature: '200℃', duration: '180s', speed: '20 rpm', condition: 'sauce_viscosity ≥ 65%', output: 'HongShaoRou_Final' }
];

export const hyperNodes: GraphNode[] = [
  { id: 'raw', label: '五花肉', type: 'ingredient', x: 55, y: 130 }, { id: 'op-cut', label: '切块', type: 'operation', x: 165, y: 130 },
  { id: 'cubed', label: '肉块', type: 'state', x: 275, y: 130 }, { id: 'op-boil', label: '焯水', type: 'operation', x: 385, y: 130 },
  { id: 'blanched', label: '焯水肉', type: 'state', x: 495, y: 130 }, { id: 'op-fry', label: '煸炒', type: 'operation', x: 605, y: 130 },
  { id: 'fried', label: '金黄', type: 'state', x: 715, y: 130 }, { id: 'op-stew', label: '炖煮', type: 'operation', x: 825, y: 130 },
  { id: 'op-reduce', label: '收汁', type: 'operation', x: 935, y: 130 }, { id: 'dish', label: '红烧肉', type: 'dish', x: 1045, y: 130 },
  { id: 'knife', label: '切配站', type: 'device', x: 165, y: 45 }, { id: 'water', label: '水', type: 'ingredient', x: 350, y: 220 },
  { id: '100c', label: '100℃', type: 'parameter', x: 420, y: 220 }, { id: 'pan', label: '智能锅', type: 'device', x: 635, y: 45 },
  { id: '180c', label: '180℃', type: 'parameter', x: 570, y: 220 }, { id: '240s', label: '240s', type: 'parameter', x: 650, y: 220 },
  { id: 'sauce', label: '冰糖/酱油', type: 'ingredient', x: 815, y: 45 }, { id: '95c', label: '95℃·40min', type: 'parameter', x: 825, y: 220 }
];

export const hyperEdges: GraphEdge[] = [
  ['raw','op-cut'],['op-cut','cubed'],['cubed','op-boil'],['op-boil','blanched'],['blanched','op-fry'],['op-fry','fried'],['fried','op-stew'],['op-stew','op-reduce'],['op-reduce','dish'],
  ['knife','op-cut'],['water','op-boil'],['100c','op-boil'],['pan','op-fry'],['180c','op-fry'],['240s','op-fry'],['sauce','op-stew'],['95c','op-stew']
].map(([source,target]) => ({ source,target }));

export const monitorSteps = ['食材准备', '五花肉切块', '冷水焯水', '煸炒上色', '加入调味料', '加水炖煮', '大火收汁', '装盘出锅'];

export const traceItems = [
  ['video','原始视频','Video_001.mp4','多模态采集'], ['text1','原始步骤文本','Text_V1','视频解析输出'], ['text2','精细化文本','Text_V2','大模型精细化'],
  ['semantic','结构化语义','SemanticData_001','实体/关系抽取'], ['hyper','超图','HyperGraph_001','25 节点 · 18 超边'], ['cf','烹饪函数','CF_001 ~ CF_018','双向映射'],
  ['dag','步骤 DAG','DAG_001','依赖与并行关系'], ['process','标准工艺','RecipeProcess_V1.2','可导出 YAML'], ['task','机器任务','RobotTask_092','38 条设备指令'],
  ['log','执行记录','CookingLog_092','实时状态反馈']
];
