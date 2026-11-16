export type PageKey = 'home' | 'recipes' | 'videos' | 'devices' | 'processFiles' | 'replication' | 'execution' | 'qa' | 'modeling';
export type RecipeCaseName = '宫保鸡丁' | '西红柿炒鸡蛋' | '酸辣土豆肉丝' | '青椒炒肉丝';
export type Status = 'done' | 'running' | 'pending' | 'error';

export interface CookingStep {
  id: number;
  title: string;
  time: string;
  action: string;
  ingredient: string;
  tool: string;
  state: string;
  text: string;
}

export interface CookingFunction {
  id: string;
  nodeId: string;
  name: string;
  operation: string;
  input: string;
  device: string;
  temperature: string;
  duration: string;
  speed?: string;
  condition: string;
  output: string;
}

export interface GraphNode {
  id: string;
  label: string;
  type: 'dish' | 'ingredient' | 'operation' | 'device' | 'parameter' | 'state' | 'process' | 'file';
  x: number;
  y: number;
  meta?: string;
}

export interface GraphEdge { source: string; target: string; label?: string; }
