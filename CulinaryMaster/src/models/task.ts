export type ExecutionTaskStatus = 'pending' | 'running' | 'completed' | 'failed' | 'cancelled';

export interface ExecutionLog {
  id: string;
  message: string;
  timestamp: string;
  level?: 'info' | 'warning' | 'error';
}

export interface ExecutionTask {
  id: string;
  recipeId: string;
  deviceId: string;
  processId: string;
  status: ExecutionTaskStatus;
  logs: ExecutionLog[];
  createdAt: string;
  updatedAt: string;
  recipeName: string;
  deviceName: string;
  processVersion: string;
  commands: string[];
  steps: ExecutionTaskStep[];
  completedSteps: number;
  nextStepAt?: string;
}

export interface ExecutionTaskStep {
  id: string;
  name: string;
  actions: string[];
}
