export type DeviceTelemetryPhase = 'idle' | 'preparing' | 'executing' | 'complete';

export interface DeviceTelemetry {
  phase: DeviceTelemetryPhase;
  runtimeLabel: string;
  temperature: number;
  progress: number;
}

const telemetryCycle: readonly DeviceTelemetry[] = [
  { phase: 'idle', runtimeLabel: '空闲', temperature: 25, progress: 0 },
  { phase: 'preparing', runtimeLabel: '准备', temperature: 80, progress: 25 },
  { phase: 'executing', runtimeLabel: '执行中', temperature: 160, progress: 68 },
  { phase: 'complete', runtimeLabel: '完成', temperature: 160, progress: 100 },
];

const phaseDurationMs = 6000;

export function getDeviceTelemetry(now: number): DeviceTelemetry {
  const phaseIndex = Math.floor(now / phaseDurationMs) % telemetryCycle.length;
  return telemetryCycle[phaseIndex];
}
