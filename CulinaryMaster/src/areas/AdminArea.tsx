import { forwardRef, useImperativeHandle, useState } from 'react';
import type { Ref } from 'react';
import type { AdminPageKey } from '../types/routing';
import { AdminLayout } from '../components/Layout/AdminLayout';
import { ErrorBoundary } from '../components/ErrorBoundary';
import { RecipeLibrary } from '../pages/Admin/RecipeLibrary';
import { VideoLibrary } from '../pages/Admin/VideoLibrary';
import { ProcessLibrary } from '../pages/Admin/ProcessLibrary';
import { DeviceLibrary } from '../pages/Admin/DeviceLibrary';
import { createAdminNav } from '../navigation/areaNav';

export interface AdminAreaHandle {
  openPage: (page: AdminPageKey) => void;
}

interface AdminAreaProps {
  active: boolean;
  onExitToHome: () => void;
}

function AdminAreaView({ active, onExitToHome }: AdminAreaProps, ref: Ref<AdminAreaHandle>) {
  const [currentAdminPage, setCurrentAdminPage] = useState<AdminPageKey>('recipe-library');
  const adminNav = createAdminNav(setCurrentAdminPage);

  useImperativeHandle(ref, () => ({
    openPage: adminNav.go,
  }), []);

  if (!active) return null;

  const renderAdminPage = () => {
    switch (currentAdminPage) {
      case 'recipe-library':
        return <RecipeLibrary />;
      case 'video-library':
        return <VideoLibrary />;
      case 'process-library':
        return <ProcessLibrary />;
      case 'device-library':
        return <DeviceLibrary />;
    }
  };

  return <ErrorBoundary><AdminLayout currentPage={currentAdminPage} onNavigate={adminNav.go} onBackToHome={onExitToHome}>{renderAdminPage()}</AdminLayout></ErrorBoundary>;
}

export const AdminArea = forwardRef(AdminAreaView);
