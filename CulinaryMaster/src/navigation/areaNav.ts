import type { Dispatch, SetStateAction } from 'react';
import type { AdminPageKey, AppPageKey, SectionKey, UserPageKey } from '../types/routing';
import type { PageKey } from '../types/cooking';
import { guardNavigation, sectionOf } from './contract';
import { legacyPageKeyMap } from '../types/routing';

type PageSetter<T> = Dispatch<SetStateAction<T>>;

export function createUserNav(setPage: PageSetter<UserPageKey>) {
  return { go: (page: UserPageKey) => setPage(page) };
}

export function createAdminNav(setPage: PageSetter<AdminPageKey>) {
  return { go: (page: AdminPageKey) => setPage(page) };
}

interface HomeNavOptions {
  setSection: (section: SectionKey) => void;
  setUserPage: (page: UserPageKey) => void;
  setAdminPage: (page: AdminPageKey) => void;
}

export function createHomeNav({ setSection, setUserPage, setAdminPage }: HomeNavOptions) {
  const go = (target: AppPageKey) => {
    const destination = sectionOf(target);
    if (!guardNavigation('home', destination).allowed) return;
    if (destination === 'home') {
      setSection('home');
      return;
    }
    setSection(destination);
    if (target !== 'home' && target.startsWith('user:')) setUserPage(target.slice(5) as UserPageKey);
    else if (target !== 'home' && target.startsWith('admin:')) setAdminPage(target.slice(6) as AdminPageKey);
  };

  return {
    go,
    goLegacy: (page: PageKey) => go(legacyPageKeyMap[page]),
  };
}
