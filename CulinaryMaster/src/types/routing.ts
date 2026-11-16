import type { PageKey } from './cooking';

export type SectionKey = 'home' | 'user' | 'admin';

export type UserPageKey =
  | 'video-to-recipe'
  | 'recipe-to-graph'
  | 'recipe-to-process'
  | 'cooking-qa'
  | 'execution';

export type AdminPageKey =
  | 'recipe-library'
  | 'video-library'
  | 'process-library'
  | 'device-library';

export type AppPageKey = 'home' | `user:${UserPageKey}` | `admin:${AdminPageKey}`;

export const legacyPageKeyMap: Record<PageKey, AppPageKey> = {
  home: 'home',
  replication: 'user:video-to-recipe',
  recipes: 'user:recipe-to-graph',
  videos: 'admin:video-library',
  devices: 'admin:device-library',
  processFiles: 'user:recipe-to-process',
  execution: 'user:execution',
  modeling: 'user:execution',
  qa: 'user:cooking-qa',
};
