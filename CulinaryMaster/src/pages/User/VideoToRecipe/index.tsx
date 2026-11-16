import { useEffect, useState } from 'react';
import type { RecipeCaseName } from '../../../types/cooking';
import type { StoredVideo } from '../../../services/videoStore';
import { loadVideos } from '../../../services/videoStore';
import { loadRecipes } from '../../../services/recipeStore';
import { simulationRefreshEvent } from '../../../services/simulation/simulationEventBus';
import { ResultComparison } from '../../../components/Processing/ResultComparison';
import { Replication } from '../../PagesPipeline';
import { WorkflowNavigation } from '../../../components/Processing/WorkflowNavigation';

interface VideoToRecipeProps {
  caseName: RecipeCaseName;
  selectedVideo?: StoredVideo;
  setCaseName: (name: RecipeCaseName) => void;
  onRecipeSaved?: (recipeId: string) => void;
  onNext: (recipeId?: string) => void;
}

/**
 * The existing replication surface remains the source of truth for video preview,
 * SSE refinement, pause/resume, and local persistence. This page owns the new
 * user-area boundary and workflow hand-off without changing that business logic.
 */
export function VideoToRecipe({ caseName, selectedVideo, setCaseName, onRecipeSaved, onNext }: VideoToRecipeProps) {
  const [videos, setVideos] = useState(loadVideos);
  const [videoId, setVideoId] = useState(selectedVideo?.id ?? '');
  useEffect(() => {
    const refresh = () => setVideos(loadVideos());
    window.addEventListener(simulationRefreshEvent, refresh);
    return () => window.removeEventListener(simulationRefreshEvent, refresh);
  }, []);
  const activeVideo = videos.find(video => video.id === videoId) ?? selectedVideo;
  const recipes = loadRecipes();
  const recipe = recipes.find(item => item.id === activeVideo?.recipeId) ?? recipes.find(item => item.name === caseName);
  const recipeId = recipe?.id;
  return <div className="user-processing-page user-video-to-recipe">
    <label className="processing-select-label">选择参考视频<select value={videoId} onChange={event => {
      const nextId = event.target.value;
      setVideoId(nextId);
      const nextVideo = videos.find(video => video.id === nextId);
      if (nextVideo?.recipeName) setCaseName(nextVideo.recipeName as RecipeCaseName);
    }}><option value="">按菜谱继续，不选择视频</option>{videos.map(video => <option key={video.id} value={video.id}>{video.title}</option>)}</select></label>
    {activeVideo?.source === 'local' && !activeVideo.url && <p className="workspace-note" role="status">此本地视频在刷新后已失效，请重新上传后继续。</p>}
    <Replication go={() => undefined} caseName={caseName} setCaseName={setCaseName} selectedVideo={activeVideo} onRecipeSaved={onRecipeSaved} showExternalPipeline={false} />
    {recipe && recipe.refinedSteps.length > 0 && <ResultComparison originalSteps={recipe.steps} refinedSteps={recipe.refinedSteps} />}
    <WorkflowNavigation label="下一步：生成流程图" onNext={() => onNext(recipeId)} disabled={!recipeId} />
  </div>;
}
