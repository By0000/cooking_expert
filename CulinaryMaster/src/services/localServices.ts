export type LocalServiceStatus = {
  id: string;
  name: string;
  port: number;
  running: boolean;
  managed: boolean;
  warning?: string;
};

export type LocalServicesResponse = {
  ok: boolean;
  message?: string;
  services: LocalServiceStatus[];
};

async function requestLocalServices(path: string, method: 'GET' | 'POST' = 'GET'): Promise<LocalServicesResponse> {
  let response: Response;
  try {
    response = await fetch(path, { method });
  } catch {
    throw new Error('此按钮需要在本机 Vite 开发环境中使用，请通过 npm run dev 打开系统。');
  }

  const contentType = response.headers.get('content-type') ?? '';
  if (!contentType.includes('application/json')) {
    throw new Error('本地服务启动器不可用，请重启前端开发服务器后重试。');
  }

  const result = await response.json() as LocalServicesResponse;
  if (!response.ok && !result.message) throw new Error(`本地服务操作失败（HTTP ${response.status}）`);
  return result;
}

export function getLocalServices() {
  return requestLocalServices('/__local-services/status');
}

export function startLocalServices() {
  return requestLocalServices('/__local-services/start', 'POST');
}

export function stopLocalServices() {
  return requestLocalServices('/__local-services/stop', 'POST');
}
