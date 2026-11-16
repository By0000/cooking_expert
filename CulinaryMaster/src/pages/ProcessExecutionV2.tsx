import { useEffect, useState } from 'react';
import { FileDown, Play, Plus, Square } from 'lucide-react';
import type { RecipeCaseName } from '../types/cooking';
import type { ExecutionTask } from '../models/task';
import { Badge, Button, Card, EmptyState, PageHeader, Progress, SectionTitle } from '../components/UI';
import { deviceDispatchIssue, deviceStatusLabels, deviceStoreKey, loadDevices, MIDEA_API_CAPABILITY, ROBOT_API_CAPABILITY } from '../services/deviceStore';
import { loadRecipes, recipeStoreKey } from '../services/recipeStore';
import { findExecutableProcess, findProcess, generateMockProcess, loadProcesses, processStoreKey, type StoredProcessFile } from '../services/processStore';
import { advanceExecutionStep, cancelExecutionTask, createExecutionTask, startExecutionTask, taskStatusLabels } from '../services/executionTaskStore';
import { useExecutionTasks } from '../services/useExecutionTasks';
import { publishSimulationEvent } from '../services/simulation/simulationEventBus';
import '../styles/execution.css';

const toneForTask = (task?: ExecutionTask) => task?.status === 'completed' ? 'success' as const
  : task?.status === 'failed' ? 'danger' as const : task?.status === 'running' ? 'blue' as const : 'neutral' as const;
const formatTime = (value: string) => new Date(value).toLocaleString('zh-CN', { hour12: false });
type Props = { caseName?: RecipeCaseName; setCaseName: (name: RecipeCaseName) => void; recipeId?: string; deviceId?: string; processId?: string };

export function ProcessExecutionV2({ caseName = '宫保鸡丁', setCaseName, recipeId: initialRecipeId, deviceId: initialDeviceId, processId }: Props) {
  const tasks = useExecutionTasks();
  const [recipes, setRecipes] = useState(loadRecipes);
  const [devices, setDevices] = useState(loadDevices);
  const [processes, setProcesses] = useState(loadProcesses);
  const [recipeId, setRecipeId] = useState(() => processes.find(file => file.id === processId)?.recipeId ?? initialRecipeId ?? recipes.find(item => item.sourceName === caseName)?.id ?? recipes[0]?.id ?? '');
  const [deviceId, setDeviceId] = useState(() => processes.find(file => file.id === processId)?.deviceId ?? initialDeviceId ?? tasks.find(item => item.recipeId === recipeId)?.deviceId
    ?? devices.find(item => !deviceDispatchIssue(item))?.id ?? devices[0]?.id ?? '');
  const [selectedTaskId, setSelectedTaskId] = useState(() => tasks.find(item => item.recipeId === recipeId)?.id ?? '');
  const [loadedFile, setLoadedFile] = useState<StoredProcessFile>();
  const [selectedProcessId, setSelectedProcessId] = useState(processId ?? '');
  const [tab, setTab] = useState<'steps' | 'file'>('steps');
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');
  const [acknowledged, setAcknowledged] = useState(false);
  const [generationStage, setGenerationStage] = useState(0);
  const [generationBusy, setGenerationBusy] = useState(false);
  const recipe = recipes.find(item => item.id === recipeId);
  const device = devices.find(item => item.id === deviceId);
  const task = tasks.find(item => item.id === selectedTaskId);
  const matchingFile = recipe ? findProcess(processes, recipe, deviceId) : undefined;
  const selectableProcesses = recipe ? processes.filter(item => item.recipeId === recipe.id && item.deviceId === deviceId
    && (item.status === 'generated' || item.status === 'published')
    && findExecutableProcess(processes, recipe, deviceId, item.id)) : [];
  const effectiveProcessId = selectedProcessId || loadedFile?.id || matchingFile?.id || '';
  const readyFile = recipe && effectiveProcessId ? findExecutableProcess(processes, recipe, deviceId, effectiveProcessId) : undefined;
  const file = task ? undefined : readyFile;
  const commands = task?.commands ?? file?.commands ?? [];
  const rows = task?.steps ?? file?.steps ?? [];
  const completed = task?.completedSteps ?? 0;
  const progress = rows.length ? Math.round(completed / rows.length * 100) : 0;
  const dispatchIssue = deviceDispatchIssue(device);
  const hasWarnings = commands.some(line => /警告|忽略|人工核对/.test(line));
  const activeStep = task?.status === 'running' ? rows[completed] : undefined;
  const runningOnDevice = tasks.some(item => item.deviceId === deviceId && item.status === 'running');

  useEffect(() => {
    const refresh = () => { setRecipes(loadRecipes()); setDevices(loadDevices()); setProcesses(loadProcesses()); };
    const onStorage = (event: StorageEvent) => {
      if (!event.key || [recipeStoreKey, deviceStoreKey, processStoreKey].includes(event.key)) refresh();
    };
    window.addEventListener('focus', refresh);
    window.addEventListener('storage', onStorage);
    const onSimulationError = () => setError('进度暂未保存，请检查浏览器本地存储权限或剩余空间。任务保留上次成功保存的进度。');
    window.addEventListener('culinary-master:simulation-error', onSimulationError);
    return () => {
      window.removeEventListener('focus', refresh); window.removeEventListener('storage', onStorage);
      window.removeEventListener('culinary-master:simulation-error', onSimulationError);
    };
  }, []);

  useEffect(() => {
    if (!task || task.status !== 'running') return;
    const dueAt = Date.parse(task.nextStepAt ?? '');
    if (!Number.isFinite(dueAt)) return;
    const timer = window.setTimeout(() => {
      try {
        advanceExecutionStep(task.id);
      } catch (cause) {
        setError(cause instanceof Error ? `自动推进未完成：${cause.message}` : '自动推进未完成，请检查浏览器本地存储。');
      }
    }, Math.max(0, dueAt - Date.now()));
    return () => window.clearTimeout(timer);
  }, [task?.id, task?.status, task?.nextStepAt]);

  useEffect(() => {
    if (!processId) return;
    const selected = loadProcesses().find(item => item.id === processId);
    if (!selected) { setError('所选工艺文件已不存在，请返回工艺文件库重新选择。'); return; }
    if (selected.status !== 'generated' && selected.status !== 'published') {
      setError('所选工艺文件尚未通过流水线或审核，不能创建执行任务。');
      return;
    }
    setProcesses(loadProcesses());
    setRecipeId(selected.recipeId); setDeviceId(selected.deviceId);
    setLoadedFile(selected); setSelectedProcessId(selected.id); setSelectedTaskId(''); setAcknowledged(false); setTab('file');
    setNotice(`已从工艺文件库加载 ${selected.version}；仅进行本地任务，不会向设备发送指令。`);
  }, [processId]);

  const attempt = (action: () => void) => {
    setError('');
    try { action(); } catch (cause) {
      setError(cause instanceof Error ? `操作未完成：${cause.message}` : '操作未完成，请检查浏览器是否允许本地存储。');
    }
  };
  const clearSelection = () => {
    setSelectedTaskId(''); setLoadedFile(undefined); setSelectedProcessId(''); setAcknowledged(false); setError(''); setNotice('');
  };
  const loadFile = () => attempt(() => {
    if (!recipe) throw new Error('请先选择菜谱。');
    const files = loadProcesses();
    const existing = findProcess(files, recipe, deviceId);
    setProcesses(files);
    if (!existing) throw new Error('没有匹配的工艺文件，请先生成工艺。');
    setLoadedFile(existing); setSelectedProcessId(existing.id); setSelectedTaskId(''); setAcknowledged(false); setTab('file');
    setNotice(`已加载 ${existing.version} 工艺文件；未向设备发送任何指令。`);
  });
  const generateFile = () => attempt(() => {
    if (!recipe || !device) throw new Error('请先选择菜谱和设备。');
    if (generationBusy) return;
    setGenerationBusy(true); setGenerationStage(1); setNotice('正在分析菜谱…');
    const stages = ['分析菜谱', '匹配设备能力', '生成动作序列', '生成工艺文件'];
    stages.forEach((stage, index) => window.setTimeout(() => {
      setGenerationStage(index + 1);
      publishSimulationEvent({ domain: 'process', type: 'process.generation-stage', recipeId: recipe.id, recipeName: recipe.name, phase: stage, progress: Math.round((index + 1) / stages.length * 100), message: stage + '：' + recipe.name });
      if (index === stages.length - 1) {
        const generated = generateMockProcess(recipe, device);
        setProcesses(loadProcesses()); setLoadedFile(generated); setSelectedProcessId(generated.id); setSelectedTaskId(''); setAcknowledged(false); setTab('file'); setGenerationBusy(false);
        setNotice('已生成并保存 ' + generated.version + ' 工艺，可创建执行任务。');
      } else setNotice(stages[index] + '：' + recipe.name + '…');
    }, index * 850));
  });
  const createTask = () => attempt(() => {
    if (!recipe || !device || !readyFile) throw new Error('请先加载有效工艺文件。');
    if (hasWarnings && !acknowledged) throw new Error('请先确认已阅读人工核对警告。');
    const created = createExecutionTask(recipe, device, readyFile);
    setSelectedTaskId(created.id); setTab('steps'); setNotice('任务已保存，状态为等待执行。');
  });
  const openTask = (selected: ExecutionTask) => {
    setSelectedTaskId(selected.id); setRecipeId(selected.recipeId); setDeviceId(selected.deviceId);
    setLoadedFile(undefined); setAcknowledged(false); setError(''); setNotice(''); setTab('steps');
    const sourceName = recipes.find(item => item.id === selected.recipeId)?.sourceName;
    if (sourceName) setCaseName(sourceName as RecipeCaseName);
  };

  return <>
    <PageHeader eyebrow='PROCESS EXECUTION / TASK CENTER' title='执行中心'
      description='选择菜谱与设备，加载匹配工艺，创建任务并查看执行状态。'
      action={<Badge tone='warning'>本地任务 · 无真实设备通信</Badge>} />
    <Card className='execution-task-setup'>
      <SectionTitle title='任务准备' hint='菜谱 → 设备 → 工艺文件 → 执行任务' />
      <div className='execution-task-selectors'>
        <label><span>选择菜谱</span><select value={recipeId} onChange={event => {
          clearSelection(); setRecipeId(event.target.value);
          const selected = recipes.find(item => item.id === event.target.value);
          if (selected?.sourceName) setCaseName(selected.sourceName as RecipeCaseName);
        }}><option value=''>选择菜谱</option>{!recipe && recipeId && <option value={recipeId}>历史菜谱（已删除）</option>}
          {recipes.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
        </select></label>
        <label><span>选择设备</span><select value={deviceId} onChange={event => { clearSelection(); setDeviceId(event.target.value); }}>
          <option value=''>选择设备</option>{!device && deviceId && <option value={deviceId}>历史设备（已删除）</option>}
          {devices.map(item => <option key={item.id} value={item.id}>{item.name} · {deviceStatusLabels[item.status]}</option>)}
        </select></label>
        <label><span>选择工艺版本</span><select value={effectiveProcessId} onChange={event => { clearSelection(); setSelectedProcessId(event.target.value); setLoadedFile(undefined); }}>
          <option value=''>自动匹配最新可用版本</option>{selectableProcesses.map(item => <option key={item.id} value={item.id}>{item.version} · {item.status === 'published' ? '已发布' : '已生成'}</option>)}
        </select></label>
        <div className='execution-task-file-status'><span>匹配工艺文件</span><strong>{readyFile ? `${readyFile.version} · ${readyFile.id}` : '暂无匹配文件'}</strong></div>
      </div>
      <div className='execution-task-buttons'>
        <Button variant='secondary' icon={FileDown} disabled={!matchingFile} onClick={loadFile}>加载已有工艺文件</Button>
        {!matchingFile && <Button variant='secondary' disabled={generationBusy || !recipe || !device || !device.capability.includes(device.deviceType === 'steam_roast' ? MIDEA_API_CAPABILITY : ROBOT_API_CAPABILITY)} onClick={generateFile}>{generationBusy ? `生成中 ${generationStage}/4` : '生成工艺文件'}</Button>}
        <Button icon={Plus} disabled={Boolean(dispatchIssue) || !readyFile || Boolean(task) || (hasWarnings && !acknowledged)} onClick={createTask}>创建执行任务</Button>
        {task && <Button variant='ghost' onClick={clearSelection}>准备新任务</Button>}
      </div>
      {!matchingFile && <p className='execution-task-note'>当前菜谱与设备没有有效工艺，或菜谱内容已改变。请先生成工艺，不会调用 AI 或真实设备。</p>}
      {!recipes.length && <p className='dispatch-device-warning'>当前没有可用菜谱。请先在用户端菜谱流程录入菜谱，再返回执行中心。</p>}
      {dispatchIssue && <p className='dispatch-device-warning'>{dispatchIssue}</p>}
      {notice && <p className='execution-task-notice' role='status'>{notice}</p>}
      {error && <p className='execution-task-error' role='alert'>{error}</p>}
    </Card>
    <div className='dispatch-overview'>
      <Card className='dispatch-task-card'>
        <SectionTitle title='当前任务' hint={task?.id ?? '尚未创建任务'} />
        <div className='dispatch-task-dish'><span>菜品</span><strong>{task?.recipeName ?? recipe?.name ?? '未选择'}</strong>
          <Badge tone={toneForTask(task)}>{task ? taskStatusLabels[task.status] : '待创建'}</Badge></div>
        <p className='execution-task-note'>设备：{task?.deviceName ?? device?.name ?? '未选择'} · 工艺：{task?.processVersion ?? file?.version ?? '未加载'}</p>
        <div className='dispatch-progress-head'><span>执行进度</span><strong>{completed} / {rows.length}</strong></div>
        <Progress value={progress} color={task?.status === 'completed' ? 'green' : 'blue'} />
        <div className='dispatch-progress-label'><span>{progress}%</span><small>{activeStep ? `当前步骤：${activeStep.name}` : task?.status === 'completed' ? '执行完成' : '尚未运行'}</small></div>
      </Card>
      <Card className='dispatch-flow-card'><SectionTitle title='任务关系' hint='已创建任务保存独立快照' />
        <div className='dispatch-flow'><div><span>01</span><strong>菜谱</strong><small>{task?.recipeName ?? recipe?.name ?? '请选择菜谱'}</small></div>
          <i>→</i><div><span>02</span><strong>工艺文件</strong><small>{task?.processId ?? file?.id ?? '等待加载'}</small></div>
          <i>→</i><div className='active'><span>03</span><strong>设备执行</strong><small>{task?.deviceName ?? device?.name ?? '请选择设备'}</small></div></div>
      </Card>
    </div>
    <div className='dispatch-main-grid'>
      <Card className='dispatch-steps-card'>
        <div className='result-tabs dispatch-tabs'><button className={tab === 'steps' ? 'active' : ''} onClick={() => setTab('steps')}>执行步骤</button>
          <button className={tab === 'file' ? 'active' : ''} onClick={() => setTab('file')}>执行文件</button><Badge tone='blue'>{task?.processVersion ?? file?.version ?? '未加载'}</Badge></div>
        {tab === 'steps' ? <>
          <SectionTitle title='执行步骤' hint={`${rows.length} 个步骤 · ${completed} 已完成`} />
          {!rows.length ? <EmptyState text='请加载工艺文件或选择历史任务。' /> : <div className='dispatch-steps-table'>
            <div className='dispatch-step-row table-head'><span>步骤</span><span>操作描述</span><span>对应动作</span><span>执行设备</span><span>状态</span></div>
            {rows.map((row, index) => {
              const status = index < completed ? 'completed' : task?.status === 'running' && index === completed ? 'running' : 'waiting';
              return <div className={`dispatch-step-row ${status === 'running' ? 'current' : ''}`} key={row.id}>
                <span><b>{String(index + 1).padStart(2, '0')}</b></span><span>{row.name}</span><span><code>{row.actions.join(' · ') || '步骤'}</code></span>
                <span>{task?.deviceName ?? device?.name}</span><span className={`dispatch-step-status ${status}`}>{status === 'completed' ? '已完成' : status === 'running' ? '执行中' : '未执行'}</span></div>;
            })}</div>}
        </> : <><SectionTitle title='完整工艺文件' hint='包含原始人工核对警告、忽略说明与名称映射' />
          <pre className='instruction-code dispatch-instruction-code'>{commands.length ? commands.join('\n') : '请先加载已有工艺文件，或生成工艺文件。'}</pre></>}
        {hasWarnings && <label className='execution-warning-ack'><input type='checkbox' checked={acknowledged} onChange={event => setAcknowledged(event.target.checked)} />
          <span>我已阅读执行文件中的人工核对警告。本操作仅在本地执行，不代表设备适配审核通过。</span></label>}
        <div className='dispatch-actions dispatch-steps-actions'>
          <Button icon={Play} disabled={!task || task.status !== 'pending' || Boolean(dispatchIssue) || runningOnDevice || (hasWarnings && !acknowledged)}
            onClick={() => attempt(() => { if (task) { startExecutionTask(task.id); setNotice('执行已开始，后续步骤将自动推进。'); } })}>开始执行</Button>
          <Button variant='secondary' icon={Square} disabled={!task || (task.status !== 'pending' && task.status !== 'running')}
            onClick={() => attempt(() => { if (task) { cancelExecutionTask(task.id); setNotice('任务已取消，记录与日志已保留。'); } })}>取消任务</Button>
        </div>
        {task?.status === 'pending' && runningOnDevice && <p className='dispatch-device-warning'>该设备已有任务执行中，完成后才能开始此任务。</p>}
      </Card>
      <div className='dispatch-side'>
        <Card className='dispatch-device-card'><SectionTitle title='任务详情' hint='任务状态 · 非设备遥测' />
          <div className='dispatch-device-selected'><span className='dispatch-device-symbol'>◉</span><div><strong>{task?.deviceName ?? device?.name ?? '未选择设备'}</strong>
            <small>{device ? `${deviceStatusLabels[device.status]} · 设备库手动登记` : '设备未登记或已删除'}</small></div><Badge tone={toneForTask(task)}>{task ? taskStatusLabels[task.status] : '待创建'}</Badge></div>
          <dl className='execution-task-details'><dt>任务编号</dt><dd>{task?.id ?? '—'}</dd><dt>菜谱 ID</dt><dd>{(task?.recipeId ?? recipeId) || '—'}</dd>
            <dt>设备 ID</dt><dd>{(task?.deviceId ?? deviceId) || '—'}</dd><dt>工艺 ID</dt><dd>{task?.processId ?? file?.id ?? '—'}</dd>
            <dt>登记能力</dt><dd>{device?.capability.join('、') || '无'}</dd><dt>创建时间</dt><dd>{task ? formatTime(task.createdAt) : '—'}</dd></dl>
          <p className='execution-task-note'>点击开始后，步骤会按设定时间自动推进；历史任务使用创建时快照，不会发送真实指令。</p>
        </Card>
        <Card><SectionTitle title='执行日志' hint={task ? `${task.logs.length} 条 · 本地持久化` : '等待创建任务'} />
          <div className='execution-task-logs' aria-live='polite'>{task?.logs.length ? task.logs.map(log => <div className={log.level ?? 'info'} key={log.id}>
            <time dateTime={log.timestamp}>{formatTime(log.timestamp)}</time><p>{log.message}</p></div>) : <EmptyState text='暂无执行日志' />}</div>
        </Card>
      </div>
    </div>
    <Card className='execution-task-history'><SectionTitle title='任务记录' hint={`${tasks.length} 个任务 · 仅存于当前浏览器`} />
       {!tasks.length ? <EmptyState text='创建第一个任务后，任务记录将在这里显示。' /> : <div className='execution-task-history-list'>
        {tasks.map(item => <button key={item.id} className={item.id === selectedTaskId ? 'selected' : ''} onClick={() => openTask(item)}>
          <span><strong>{item.recipeName} · {item.deviceName}</strong><code>{item.id}</code><small>{formatTime(item.createdAt)} · {item.processVersion}</small></span>
          <span>{item.completedSteps} / {item.steps.length}</span><Badge tone={toneForTask(item)}>{taskStatusLabels[item.status]}</Badge></button>)}
      </div>}
    </Card>
  </>;
}
