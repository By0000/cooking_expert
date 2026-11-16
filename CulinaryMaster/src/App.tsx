import { useState } from 'react';
import type { SectionKey } from './types/routing';
import { MainLayout } from './components/Layout/MainLayout';
import { Home } from './pages/Home/index';
import { ErrorBoundary } from './components/ErrorBoundary';
import { UserArea } from './areas/UserArea';
import { AdminArea } from './areas/AdminArea';

export default function App() {
  const [currentSection, setCurrentSection] = useState<SectionKey>('home');
  return <>
    {currentSection === 'home' && <ErrorBoundary><MainLayout><Home onNavigate={setCurrentSection} /></MainLayout></ErrorBoundary>}
    <UserArea
      active={currentSection === 'user'}
      onExitToHome={() => setCurrentSection('home')}
    />
    <AdminArea
      active={currentSection === 'admin'}
      onExitToHome={() => setCurrentSection('home')}
    />
  </>;
}
