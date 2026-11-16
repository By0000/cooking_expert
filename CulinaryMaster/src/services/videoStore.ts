import type { Video } from '../models/video';
import { pipelineRecipes } from '../mock/pipeline';
import { publishSimulationRefresh } from './simulation/simulationEventBus';

export type StoredVideo = Video & { source: 'sample' | 'local'; recipeName?: string; image?: string };
const STORAGE_KEY = 'culinary-master:videos:v1';
const localVideoUrls = new Map<string, string>();

export function seedVideos(): StoredVideo[] {
  return Object.entries(pipelineRecipes).map(([name, data], index) => {
    const playable = /\.(mp4|webm|mov)$/i.test(data.video);
    return { id: `video-${index + 1}`, recipeId: String(data.standardized?.dish_id ?? ''), title: `${name} · 参考视频`, url: playable ? `/videos/${data.video}` : '', duration: '', source: 'sample', recipeName: name, image: name === '宫保鸡丁' ? '/images/dishes/kung-pao-chicken.png' : name === '西红柿炒鸡蛋' ? '/images/dishes/tomato-eggs.png' : undefined };
  });
}
export function loadVideos(): StoredVideo[] {
  if (typeof window === 'undefined') return seedVideos();
  try {
    const parsed = JSON.parse(window.localStorage.getItem(STORAGE_KEY) ?? '');
    if (!Array.isArray(parsed)) return seedVideos();
    return parsed.map((video: StoredVideo) => ({ ...video, duration: '', url: video.source === 'local' ? localVideoUrls.get(video.id) ?? '' : video.url }));
  } catch { return seedVideos(); }
}
export function saveVideos(videos: StoredVideo[]) {
  if (typeof window === 'undefined') return;
  // Blob URLs only live in this document; persist metadata, not expired URLs.
  window.localStorage.setItem(STORAGE_KEY, JSON.stringify(videos.map(video => video.source === 'local' ? { ...video, url: '' } : video)));
  for (const [id, url] of localVideoUrls) {
    if (!videos.some(video => video.id === id && video.url === url)) { URL.revokeObjectURL(url); localVideoUrls.delete(id); }
  }
  videos.forEach(video => { if (video.source === 'local' && video.url) localVideoUrls.set(video.id, video.url); });
  publishSimulationRefresh();
}
export function makeVideoId() { return `video-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`; }
export const videoStoreKey = STORAGE_KEY;
