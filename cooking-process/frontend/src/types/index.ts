// ==================== Recipe2Cooking 类型 ====================

export interface Recipe {
  name: string;
  ingredients: string[];
  steps: string[];
}

export interface ProcessRequest {
  recipe: Recipe;
  model_type: string;
  model_name: string;
  temperature: number;
}

export interface HealthResponse {
  status: string;
  message: string;
}

export interface ExampleRecipe {
  name: string;
  ingredients: string[];
  steps: string[];
}

export type SSEStage = 'formatting' | 'classifying' | 'predicting' | 'step_complete';

export interface SSEStartEvent {
  total_steps: number;
  recipe_name: string;
}

export interface SSEProgressEvent {
  stage: SSEStage;
  step_index: number;
  total_steps: number;
  step_description: string;
  task_category?: string[];
  formatted_recipe?: Recipe;
  completed_step?: string;
  current_steps?: string[];
}

export interface SSECompleteEvent {
  name: string;
  ingredients: string[];
  steps: string[];
}

export interface ProgressState {
  isProcessing: boolean;
  currentStage: SSEStage | null;
  currentStepIndex: number;
  totalSteps: number;
  currentStepDescription: string;
  currentTaskCategory: string[];
  completedSteps: string[];
  error: string | null;
}

// ==================== Cooking2DAG 类型 ====================

export interface Entity {
  id: number;
  type: 'ChefAct' | 'Food' | 'Cond' | 'State' | 'Temp' | 'Dur' | 'Quant' | 'Tool' | 'Container';
  text: string;
  step: number;
}

export interface Relationship {
  from: number;
  to: number;
  type: 'Use' | 'Cond' | 'Attr' | 'Gen' | 'Handle' | 'Seq';
  text?: string;
  step?: number;
}

export interface ParseRecipeResponse {
  success: boolean;
  entities: Entity[];
  relationships: Relationship[];
  dag_data?: {
    nodes: any[];
    edges: any[];
    metadata: { total_nodes: number; total_edges: number };
  };
  dag_image_url: string | null;
  stats?: {
    llm_enabled: boolean;
    model: string;
    provider: string;
  };
  metadata?: {
    recipe_length: number;
    parsing_method: string;
  };
  error?: string;
}

// ==================== DAG2Instruction 类型 ====================

export interface RawDAG {
  schema_version: 'raw_dag_v1';
  recipe_id: number;
  recipe_name?: string;
  original_recipe?: {
    id: number;
    name: string;
    recipeIngredient: string[];
    recipeInstructions: string[];
  };
  entities: Entity[];
  relationships: Relationship[];
}

export interface ActionNode {
  id: number;
  name: string;
  req: Record<string, number>;
  args: ActionArgs;
}

export interface ActionArgs {
  food?: { name: string; quant?: string };
  cond?: { name: string; quant?: string };
  state?: string;
  temperature?: string;
  duration?: string;
}

export interface SchedDAG {
  schema_version: 'sched_dag_v1';
  recipe_id: number;
  action_nodes: ActionNode[];
  deps: number[][];
  indegree: Record<string, number>;
}

export interface ExecutionBlock {
  block_id: number;
  actions: number[];
}

export interface ScheduleExec {
  schema_version: 'schedule_exec_v1';
  recipe_id: number;
  execution_plan: {
    blocks: ExecutionBlock[];
  };
}

export interface PreprocessStats {
  action_count: number;
  dep_count: number;
}

export interface ScheduleStats {
  total_blocks: number;
  total_actions: number;
  actions_per_block: number[];
  max_parallelism: number;
}

export interface Constraints {
  M: number;
  K: Record<string, number>;
}

export interface PipelineResult {
  sched_dag: SchedDAG;
  schedule_exec: ScheduleExec;
  sequence_text: string;
  preprocess_stats: PreprocessStats;
  schedule_stats: ScheduleStats;
  constraints: Constraints;
  output_paths?: {
    sched_dag?: string;
    schedule_exec?: string;
    sequence?: string;
  };
}

export interface ApiResponse<T = any> {
  success: boolean;
  message: string;
  data: T;
}

// ==================== 页面模式类型 ====================

export type PageMode = 'dashboard' | 'workbench' | 'dag' | 'lab' | 'pipeline' | 'logs' | 'settings' | 'help';
