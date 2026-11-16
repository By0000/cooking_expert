import { useEffect, useMemo, useState } from 'react';
import { Film, Link2, Play, Search, Trash2, Upload } from 'lucide-react';
import { loadRecipes, type StoredRecipe } from '../../../services/recipeStore';
import { loadVideos, makeVideoId, saveVideos, type StoredVideo } from '../../../services/videoStore';
import { Badge, Button, Card, Modal, PageHeader } from '../../../components/UI';
import { ConfirmDialog } from '../../../components/ConfirmDialog';
import { startVideoAnalysis, videoAnalysisLabels, type VideoAnalysisStage } from '../../../services/simulation/videoSimulation';
import { useSimulationEvents } from '../../../services/simulation/useSimulationEvents';

export function VideoLibrary() {
  const [videos, setVideos] = useState<StoredVideo[]>([]);
  const [recipes, setRecipes] = useState<StoredRecipe[]>([]);
  const [query, setQuery] = useState('');
  const [preview, setPreview] = useState<StoredVideo | null>(null);
  const [notice, setNotice] = useState('');
  const [deleteDialog, setDeleteDialog] = useState<StoredVideo | null>(null);
  const [analysis, setAnalysis] = useState<{ stage: VideoAnalysisStage; progress: number } | null>(null);
  const events = useSimulationEvents();
  useEffect(() => {
    if (!preview) { setAnalysis(null); return undefined; }
    return startVideoAnalysis(preview, (stage, progress) => setAnalysis({ stage, progress }));
  }, [preview]);
  useEffect(() => {
    const currentRecipes = loadRecipes();
    setRecipes(currentRecipes);
    setVideos(loadVideos().map(video => ({ ...video, recipeName: currentRecipes.find(recipe => recipe.id === video.recipeId)?.name })));
  }, []);
  const filtered = useMemo(() => videos.filter(video => `${video.title} ${video.recipeName ?? ''}`.toLowerCase().includes(query.toLowerCase().trim())), [videos, query]);
  const latestAnalysis = new Map<string, { stage: VideoAnalysisStage; progress: number }>();
  events.forEach(event => {
    if (event.domain === 'video' && event.resourceId && !latestAnalysis.has(event.resourceId)
      && (event.phase === 'loading' || event.phase === 'recognizing' || event.phase === 'extracting' || event.phase === 'complete' || event.phase === 'cancelled')) {
      latestAnalysis.set(event.resourceId, { stage: event.phase, progress: event.progress ?? 0 });
    }
  });
  const persist = (next: StoredVideo[]) => {
    try { saveVideos(next); setVideos(next); return true; }
    catch { notify('保存失败，请检查浏览器本地存储空间'); return false; }
  };
  const notify = (message: string) => { setNotice(message); window.setTimeout(() => setNotice(''), 2400); };
  const bindRecipe = (video: StoredVideo, recipeId: string) => {
    const recipe = recipes.find(item => item.id === recipeId);
    if (persist(videos.map(item => item.id === video.id ? { ...item, recipeId, recipeName: recipe?.name } : item))) notify('视频与菜谱关联已保存');
  };
  const remove = (video: StoredVideo) => setDeleteDialog(video);
  const confirmRemove = () => {
    if (!deleteDialog) return;
    persist(videos.filter(item => item.id !== deleteDialog.id));
    setDeleteDialog(null);
    notify('视频已删除。');
  };
  const upload = (file?: File, existing?: StoredVideo) => {
    if (!file) return;
    if (!(file.type.startsWith('video/') || (!file.type && /\.(mp4|webm|mov|m4v|ogv)$/i.test(file.name)))) { notify('请选择视频文件'); return; }
    const url = URL.createObjectURL(file);
    const video: StoredVideo = { ...existing, id: existing?.id ?? makeVideoId(), recipeId: existing?.recipeId ?? '', title: file.name, url, duration: '', source: 'local' };
    if (persist(existing ? videos.map(item => item.id === existing.id ? video : item) : [video, ...videos])) notify('本地视频已加入当前会话；刷新页面后需重新上传');
    else URL.revokeObjectURL(url);
  };
  return <>
    <PageHeader eyebrow="VIDEO LIBRARY / 02" title="视频库" description="管理视频样本并选择它对应的菜谱；本地上传仅在当前浏览器会话中预览。" action={<label className="btn primary video-upload-button"><Upload size={15} />上传视频<input type="file" accept="video/*" onChange={event => { upload(event.target.files?.[0]); event.target.value = ''; }} /></label>} />
    <div className="video-library-toolbar"><div><strong>视频资产 <Badge tone="blue">{videos.length} 条</Badge></strong><span>绑定菜谱以维护视频资源关联</span></div><label className="recipe-search"><Search size={15} /><input value={query} onChange={event => setQuery(event.target.value)} placeholder="搜索视频或菜谱" /></label></div>
    {notice && <div className="recipe-library-notice">{notice}</div>}
    <div className="video-library-grid">{filtered.map(video => <VideoCard key={video.id} video={video} recipes={recipes} analysis={latestAnalysis.get(video.id)} onPreview={() => setPreview(video)} onBind={recipeId => bindRecipe(video, recipeId)} onDelete={() => remove(video)} onRestore={file => upload(file, video)} />)}</div>
    {!filtered.length && <Card className="recipe-library-empty"><Film size={24} /><strong>暂无匹配视频</strong><span>可以上传一个本地视频开始复刻</span></Card>}
    {preview && <Modal title={preview.title} onClose={() => setPreview(null)} footer={<Button variant="secondary" onClick={() => setPreview(null)}>关闭</Button>}><div className="video-preview-modal">{preview.url ? <video src={preview.url} poster={preview.image} controls playsInline /> : <div className="replica-video-empty"><Film size={34} /><strong>{preview.source === 'local' ? '请重新上传本地视频' : '该样本没有可播放视频'}</strong><span>视频信息仍保留，本地文件不在刷新后持久化</span></div>}<div className="video-analysis-status"><strong>{analysis ? videoAnalysisLabels[analysis.stage] : '准备分析'}</strong><span>{analysis?.progress ?? 0}% · 动作识别与步骤提取用于步骤参考</span></div>{analysis?.stage === 'complete' && <div className="video-detection-grid"><span>切肉动作 <b>96%</b></span><span>调味动作 <b>92%</b></span><span>翻炒动作 <b>94%</b></span></div>}<small>{preview.source === 'local' ? '本地预览，不触发真实算法解析' : '参考工程视频资产；分析结果为参考数据'}</small></div></Modal>}
    <ConfirmDialog open={Boolean(deleteDialog)} title="删除视频" message={deleteDialog ? `确认删除视频“${deleteDialog.title}”？此操作只影响当前浏览器中的视频记录。` : ''} confirmText="删除" onConfirm={confirmRemove} onCancel={() => setDeleteDialog(null)} variant="danger" />
  </>;
}
function VideoCard({ video, recipes, analysis, onPreview, onBind, onDelete, onRestore }: { video: StoredVideo; recipes: StoredRecipe[]; analysis?: { stage: VideoAnalysisStage; progress: number }; onPreview: () => void; onBind: (id: string) => void; onDelete: () => void; onRestore: (file?: File) => void }) {
  const [duration, setDuration] = useState('');
  const recipe = recipes.find(item => item.id === video.recipeId);
  useEffect(() => setDuration(''), [video.url]);
  return <Card className="video-library-card">
    <button className="video-thumb" onClick={onPreview} aria-label={`预览${video.title}`}>
      {video.url ? <video src={video.url} poster={video.image} preload="metadata" onError={() => setDuration('读取失败')} onLoadedMetadata={event => {
        const seconds = event.currentTarget.duration;
        setDuration(Number.isFinite(seconds) ? `${Math.floor(seconds / 60).toString().padStart(2, '0')}:${Math.floor(seconds % 60).toString().padStart(2, '0')}` : '未知');
      }} /> : <div><Film size={28} /><span>{video.source === 'local' ? '需重新上传' : '无可播放视频'}</span></div>}
      <i><Play size={13} fill="currentColor" /></i>
    </button>
    <div className="video-library-card-body">
      <div className="video-library-title"><strong>{video.title}</strong><Badge tone={video.source === 'sample' ? 'blue' : 'neutral'}>{video.source === 'sample' ? '样本' : '本地'}</Badge></div>
      <span className="video-library-meta">{video.url ? duration || '时长待读取' : '未提供时长'} · {recipe ? `已绑定：${recipe.name}` : '未绑定有效菜谱'}</span>
      {analysis && <span className="video-card-analysis"><i className={analysis.stage === 'complete' ? 'complete' : analysis.stage === 'cancelled' ? 'paused' : ''} />{videoAnalysisLabels[analysis.stage]} · {analysis.progress}%</span>}
      <label className="video-bind"><Link2 size={13} /><select aria-label={`选择${video.title}对应的菜谱`} value={recipe ? video.recipeId : ''} onChange={event => onBind(event.target.value)}><option value="">选择此视频对应的菜谱</option>{recipes.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
      {video.source === 'local' && !video.url && <label className="btn secondary video-upload-button"><Upload size={13} />重新上传<input type="file" accept="video/*" onChange={event => { onRestore(event.target.files?.[0]); event.target.value = ''; }} /></label>}
      <div className="video-card-actions"><button onClick={onDelete} aria-label={`删除${video.title}`}><Trash2 size={14} /></button></div>
    </div>
  </Card>;
}
