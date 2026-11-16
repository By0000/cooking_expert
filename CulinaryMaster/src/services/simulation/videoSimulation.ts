import type { StoredVideo } from '../videoStore';
import { publishSimulationEvent } from './simulationEventBus';

export type VideoAnalysisStage = 'loading' | 'recognizing' | 'extracting' | 'complete' | 'cancelled';
export const videoAnalysisLabels: Record<VideoAnalysisStage, string> = {
  loading: '视频加载',
  recognizing: '动作识别',
  extracting: '步骤提取',
  complete: '分析完成',
  cancelled: '分析已暂停',
};

export function isVideoAnalysisStage(stage: string | undefined): stage is VideoAnalysisStage {
  return stage === 'loading' || stage === 'recognizing' || stage === 'extracting' || stage === 'complete' || stage === 'cancelled';
}

const stages: Array<{ stage: VideoAnalysisStage; progress: number; delay: number }> = [
  { stage: 'loading', progress: 12, delay: 0 },
  { stage: 'recognizing', progress: 46, delay: 900 },
  { stage: 'extracting', progress: 78, delay: 1900 },
  { stage: 'complete', progress: 100, delay: 3200 },
];

export function startVideoAnalysis(video: StoredVideo, onStage: (stage: VideoAnalysisStage, progress: number) => void): () => void {
  let complete = false;
  let cancelled = false;
  const timers = stages.map(({ stage, progress, delay }) => window.setTimeout(() => {
    if (cancelled) return;
    if (stage === 'complete') complete = true;
    onStage(stage, progress);
    publishSimulationEvent({
      domain: 'video',
      type: stage === 'loading' ? 'video.analysis-started' : stage === 'complete' ? 'video.analysis-completed' : 'video.analysis-progress',
      recipeId: video.recipeId || undefined,
      recipeName: video.recipeName,
      resourceId: video.id,
      resourceName: video.title,
      phase: stage,
      progress,
      message: videoAnalysisLabels[stage] + '：' + video.title + '（' + progress + '%）',
    });
  }, delay));
  return () => {
    if (complete || cancelled) return;
    cancelled = true;
    timers.forEach(timer => window.clearTimeout(timer));
    onStage('cancelled', 0);
    publishSimulationEvent({
      domain: 'video', type: 'video.analysis-cancelled',
      recipeId: video.recipeId || undefined, recipeName: video.recipeName,
      resourceId: video.id, resourceName: video.title, phase: 'cancelled', progress: 0,
      message: '视频分析已暂停：' + video.title,
    });
  };
}
