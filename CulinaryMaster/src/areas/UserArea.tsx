import { forwardRef, useImperativeHandle, useState } from 'react';
import type { Ref } from 'react';
import type { PageKey, RecipeCaseName } from '../types/cooking';
import type { UserPageKey } from '../types/routing';
import { UserLayout } from '../components/Layout/UserLayout';
import { ErrorBoundary } from '../components/ErrorBoundary';
import { VideoToRecipe } from '../pages/User/VideoToRecipe';
import { RecipeToGraph } from '../pages/User/RecipeToGraph';
import { RecipeToProcess } from '../pages/User/RecipeToProcess';
import { CookingQA } from '../pages/CookingQA';
import { ProcessExecutionV2 } from '../pages/ProcessExecutionV2';
import type { StoredProcessFile } from '../services/processStore';
import type { StoredVideo } from '../services/videoStore';
import { createUserNav } from '../navigation/areaNav';

type ExecutionTarget = { recipeId?: string; deviceId?: string; processId?: string };

export interface UserAreaHandle {
  chooseCase: (name: RecipeCaseName) => void;
  selectVideo: (video: StoredVideo) => void;
  openPage: (page: UserPageKey) => void;
}

interface UserAreaProps {
  active: boolean;
  onExitToHome: () => void;
}

function UserAreaView({ active, onExitToHome }: UserAreaProps, ref: Ref<UserAreaHandle>) {
  const [currentUserPage, setCurrentUserPage] = useState<UserPageKey>('video-to-recipe');
  const [caseName, setCaseName] = useState<RecipeCaseName>('宫保鸡丁');
  const [selectedVideo, setSelectedVideo] = useState<StoredVideo | undefined>();
  const [executionTarget, setExecutionTarget] = useState<ExecutionTarget>({});
  const userNav = createUserNav(setCurrentUserPage);

  const chooseCase = (name: RecipeCaseName) => {
    setSelectedVideo(undefined);
    setCaseName(name);
  };

  useImperativeHandle(ref, () => ({
    chooseCase,
    selectVideo: setSelectedVideo,
    openPage: userNav.go,
  }), []);

  if (!active) return null;

  const renderUserPage = () => {
    switch (currentUserPage) {
      case 'video-to-recipe':
        return <VideoToRecipe
          caseName={caseName}
          setCaseName={chooseCase}
          selectedVideo={selectedVideo}
          onRecipeSaved={recipeId => {
            setExecutionTarget({ recipeId });
            userNav.go('recipe-to-graph');
          }}
          onNext={recipeId => {
            if (recipeId) setExecutionTarget({ recipeId });
            userNav.go('recipe-to-graph');
          }}
        />;
      case 'recipe-to-graph':
        return <RecipeToGraph
          preloadRecipeId={executionTarget.recipeId}
          onRecipeSelected={recipeId => setExecutionTarget({ recipeId })}
          onNext={recipeId => {
            setExecutionTarget(target => ({ ...target, recipeId }));
            userNav.go('recipe-to-process');
          }}
        />;
      case 'recipe-to-process':
        return <RecipeToProcess
          preloadRecipeId={executionTarget.recipeId}
          onRecipeSelected={recipeId => setExecutionTarget({ recipeId })}
          onProcessSaved={(process: StoredProcessFile) => setExecutionTarget(target => ({ ...target, recipeId: process.recipeId, deviceId: process.deviceId, processId: process.id }))}
          onNext={(process: StoredProcessFile) => {
            setExecutionTarget({ recipeId: process.recipeId, deviceId: process.deviceId, processId: process.id });
            userNav.go('execution');
          }}
        />;
      case 'cooking-qa':
        return <CookingQA caseName={caseName} />;
      case 'execution':
        return <ProcessExecutionV2
          caseName={caseName}
          setCaseName={chooseCase}
          {...executionTarget}
        />;
    }
  };

  return <ErrorBoundary><UserLayout currentPage={currentUserPage} onNavigate={userNav.go} onBackToHome={onExitToHome} caseName={caseName}>{renderUserPage()}</UserLayout></ErrorBoundary>;
}

export const UserArea = forwardRef(UserAreaView);
