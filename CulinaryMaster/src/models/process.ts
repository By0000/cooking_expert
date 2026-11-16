export type ProcessFileStatus = 'draft' | 'generated' | 'review' | 'failed' | 'published' | 'archived';
import type { DeviceType } from './device';

export interface MideaWorkflowStep {
  step_id: string;
  action: 'PREHEAT' | 'COOK' | 'OPERATOR_CONFIRM';
  executor: 'DEVICE' | 'HUMAN' | 'SYSTEM';
  instruction: string;
  parameters: { mode?: string | null; temperature_c?: number | null; duration_seconds?: number | null; note?: string };
  requires_confirmation: boolean;
  preconditions?: string[];
  completion_condition?: string;
  source_step_numbers?: number[];
}

export interface ProcessFile {
  id: string;
  recipeId: string;
  deviceId: string;
  deviceType: DeviceType;
  version: string;
  commands: string[];
  status: ProcessFileStatus;
}
