import type { AppPageKey, SectionKey } from '../types/routing';

export function sectionOf(key: AppPageKey): SectionKey {
  if (key === 'home') return 'home';
  return key.startsWith('user:') ? 'user' : 'admin';
}

export function isCrossDomain(from: SectionKey, to: SectionKey): boolean {
  return from !== 'home' && to !== 'home' && from !== to;
}

export function guardNavigation(from: SectionKey, to: SectionKey):
    { allowed: boolean; reason?: string } {
  return isCrossDomain(from, to)
    ? { allowed: false, reason: `禁止 ${from} -> ${to} 跨端跳转，请返回首页后重新进入` }
    : { allowed: true };
}
