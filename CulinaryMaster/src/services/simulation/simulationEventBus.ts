export const simulationEventName = 'culinary-master:simulation-event';
export const simulationRefreshEvent = 'culinary-master:simulation-refresh';
const eventStorageKey = 'culinary-master:simulation-events:v1';
const maxStoredEvents = 60;

export type SimulationEventDomain = 'system' | 'recipe' | 'video' | 'replication' | 'process' | 'device' | 'task';
export type SimulationEventType =
  | 'system.ready' | 'system.demo-mode'
  | 'recipe.analysis-started' | 'recipe.analysis-recognized' | 'recipe.optimized' | 'recipe.saved' | 'recipe.refined-saved'
  | 'video.analysis-started' | 'video.analysis-progress' | 'video.analysis-completed' | 'video.analysis-cancelled'
  | 'replication.stage'
  | 'process.generation-stage' | 'process.generated'
  | 'device.runtime'
  | 'task.created' | 'task.started' | 'task.step-completed' | 'task.completed' | 'task.cancelled' | 'task.failed';

export interface SimulationEvent {
  id: string;
  occurredAt: string;
  domain: SimulationEventDomain;
  type: SimulationEventType;
  message: string;
  recipeId?: string;
  recipeName?: string;
  resourceId?: string;
  resourceName?: string;
  phase?: string;
  progress?: number;
}

export type SimulationEventInput = Omit<SimulationEvent, 'id' | 'occurredAt'> & { occurredAt?: string };

const domains: readonly SimulationEventDomain[] = ['system', 'recipe', 'video', 'replication', 'process', 'device', 'task'];
const types: readonly SimulationEventType[] = [
  'system.ready', 'system.demo-mode',
  'recipe.analysis-started', 'recipe.analysis-recognized', 'recipe.optimized', 'recipe.saved', 'recipe.refined-saved',
  'video.analysis-started', 'video.analysis-progress', 'video.analysis-completed', 'video.analysis-cancelled', 'replication.stage',
  'process.generation-stage', 'process.generated', 'device.runtime',
  'task.created', 'task.started', 'task.step-completed', 'task.completed', 'task.cancelled', 'task.failed',
];

function isSimulationEvent(value: unknown): value is SimulationEvent {
  if (!value || typeof value !== 'object') return false;
  const event = value as Partial<SimulationEvent>;
  return typeof event.id === 'string' && typeof event.occurredAt === 'string'
    && typeof event.domain === 'string' && domains.includes(event.domain as SimulationEventDomain)
    && typeof event.type === 'string' && types.includes(event.type as SimulationEventType)
    && typeof event.message === 'string'
    && (event.progress === undefined || (typeof event.progress === 'number' && Number.isFinite(event.progress)));
}

export function loadSimulationEvents(): SimulationEvent[] {
  if (typeof window === 'undefined') return [];
  try {
    const parsed: unknown = JSON.parse(window.localStorage.getItem(eventStorageKey) ?? '[]');
    return Array.isArray(parsed) ? parsed.filter(isSimulationEvent).slice(0, maxStoredEvents) : [];
  } catch {
    return [];
  }
}

export function publishSimulationRefresh() {
  if (typeof window !== 'undefined') window.dispatchEvent(new Event(simulationRefreshEvent));
}

export function publishSimulationEvent(input: SimulationEventInput): SimulationEvent {
  const event: SimulationEvent = {
    ...input,
    id: 'simulation-' + Date.now() + '-' + crypto.randomUUID().slice(0, 8),
    occurredAt: input.occurredAt ?? new Date().toISOString(),
  };
  if (typeof window === 'undefined') return event;
  try {
    window.localStorage.setItem(eventStorageKey, JSON.stringify([event, ...loadSimulationEvents()].slice(0, maxStoredEvents)));
  } catch {
    // The in-memory event still reaches active pages if storage is full or unavailable.
  }
  window.dispatchEvent(new CustomEvent<SimulationEvent>(simulationEventName, { detail: event }));
  publishSimulationRefresh();
  return event;
}
