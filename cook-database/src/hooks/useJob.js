import { useEffect, useRef, useState } from 'react';
import { job } from '../api/recipes.js';

export default function useJob(onComplete) {
  const [task, setTask] = useState(null), [error, setError] = useState('');
  const callback = useRef(onComplete); callback.current = onComplete;
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    if (!task?.id || !['queued', 'running', 'complete'].includes(task.status)) return;
    let active = true, timer;
    const poll = async () => {
      try {
        const value = await job(task.id);
        if (!active) return;
        setError(''); setTask({ id: task.id, ...value });
        if (value.status === 'complete') await callback.current?.(value.result);
        else if (value.status === 'failed') setError(value.error || '任务失败，草稿已保留。');
        else timer = setTimeout(poll, 1000);
      } catch (e) { if (active) { setError(e.status === 404 ? '任务记录已丢失。请先重新读取菜谱修订核对结果，避免重复提交。' : '进度连接中断。请重查任务或读取最新修订；草稿已保留。'); setTask(old => ({ ...old, status: 'disconnected' })); } }
    };
    poll(); return () => { active = false; clearTimeout(timer); };
  }, [task?.id, retry]);
  return { task, error, start: value => { setError(''); setTask({ id: value.job_id, status: value.status || 'queued' }); setRetry(n => n + 1); }, retry: () => { setTask(old => ({ ...old, status: 'running' })); setRetry(n => n + 1); }, clear: () => setTask(null) };
}
