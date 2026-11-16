import { useEffect, useState } from 'react';
import { executionTasksChanged, executionTaskStoreKey, loadExecutionTasks } from './executionTaskStore';

export function useExecutionTasks() {
  const [tasks, setTasks] = useState(loadExecutionTasks);
  useEffect(() => {
    const refresh = () => setTasks(loadExecutionTasks());
    const onStorage = (event: StorageEvent) => { if (!event.key || event.key === executionTaskStoreKey) refresh(); };
    window.addEventListener(executionTasksChanged, refresh);
    window.addEventListener('storage', onStorage);
    refresh();
    return () => {
      window.removeEventListener(executionTasksChanged, refresh);
      window.removeEventListener('storage', onStorage);
    };
  }, []);
  return tasks;
}
