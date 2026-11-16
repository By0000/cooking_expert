import kpStandardized from './pipeline/宫保鸡丁-standardized.json';
import kpRefined from './pipeline/宫保鸡丁-refined.json';
import kpGraph from './pipeline/宫保鸡丁-graph.json';
import teStandardized from './pipeline/西红柿炒鸡蛋-standardized.json';
import teRefined from './pipeline/西红柿炒鸡蛋-refined.json';
import teGraph from './pipeline/西红柿炒鸡蛋-graph.json';
import psStandardized from './pipeline/酸辣土豆肉丝-standardized.json';
import psRefined from './pipeline/酸辣土豆肉丝-refined.json';
import psGraph from './pipeline/酸辣土豆肉丝-graph.json';
import gpStandardized from './pipeline/青椒炒肉丝-standardized.json';
import gpRefined from './pipeline/青椒炒肉丝-refined.json';
import gpGraph from './pipeline/青椒炒肉丝-graph.json';
import kpRobot from './pipeline/宫保鸡丁-robot.txt?raw';
import teRobot from './pipeline/西红柿炒鸡蛋-robot.txt?raw';
import psRobot from './pipeline/酸辣土豆肉丝-robot.txt?raw';
import gpRobot from './pipeline/青椒炒肉丝-robot.txt?raw';

export type PipelineRecipe = {
  standardized: any;
  refined: any;
  graph: any;
  video: string;
  duration: string;
  category: string;
  robot: string;
};

export const pipelineRecipes: Record<string, PipelineRecipe> = {
  宫保鸡丁: { standardized: kpStandardized, refined: kpRefined, graph: kpGraph, robot: kpRobot, video: 'kung-pao-chicken.mp4', duration: '05:25', category: '川菜 · 咸鲜微辣' },
  西红柿炒鸡蛋: { standardized: teStandardized, refined: teRefined, graph: teGraph, robot: teRobot, video: 'tomato-eggs.mp4', duration: '03:40', category: '家常菜' },
  酸辣土豆肉丝: { standardized: psStandardized, refined: psRefined, graph: psGraph, robot: psRobot, video: '酸辣土豆肉丝.txt', duration: '—', category: '家常菜 · 酸辣' },
  青椒炒肉丝: { standardized: gpStandardized, refined: gpRefined, graph: gpGraph, robot: gpRobot, video: '青椒炒肉丝.txt', duration: '—', category: '家常菜' },
};

export function graphCounts(graph: any) {
  const abstracts = Object.values(graph.abstracts ?? {}) as any[][];
  const stepGroups = Object.values(graph.steps ?? {}) as any[][];
  return {
    phases: graph.phases?.length ?? 0,
    abstracts: abstracts.reduce((total, items) => total + items.length, 0),
    steps: stepGroups.reduce((total, items) => total + items.length, 0),
    tags: graph.tags?.length ?? 0,
  };
}

export function graphStepRows(graph: any) {
  const rows: any[] = [];
  for (const phase of graph.phases ?? []) {
    const abstracts = graph.abstracts?.[String(phase.ord)] ?? [];
    abstracts.forEach((abstract: any, index: number) => {
      const abstractId = `${graph.dish.dish_id}_ph${phase.ord}_ab${index}`;
      for (const step of graph.steps?.[abstractId] ?? []) rows.push({ ...step, phase, abstract, abstractId, rowId: `${abstractId}/${step.step_id}` });
    });
  }
  return rows;
}
