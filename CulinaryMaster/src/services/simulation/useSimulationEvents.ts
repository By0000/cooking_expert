import { useEffect, useState } from 'react';
import { loadSimulationEvents, simulationEventName } from './simulationEventBus';

export function useSimulationEvents() {
  const [events, setEvents] = useState(loadSimulationEvents);
  useEffect(() => {
    const refresh = () => setEvents(loadSimulationEvents());
    const onStorage = (event: StorageEvent) => {
      if (!event.key || event.key === 'culinary-master:simulation-events:v1') refresh();
    };
    window.addEventListener(simulationEventName, refresh);
    window.addEventListener('storage', onStorage);
    refresh();
    return () => {
      window.removeEventListener(simulationEventName, refresh);
      window.removeEventListener('storage', onStorage);
    };
  }, []);
  return events;
}
