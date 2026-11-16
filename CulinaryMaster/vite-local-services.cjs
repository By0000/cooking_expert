const { spawn } = require('node:child_process');
const fs = require('node:fs');
const net = require('node:net');
const path = require('node:path');

const secretsFile = path.resolve(process.env.CULINARY_LOCAL_SECRETS_FILE || path.join(__dirname, 'local-secrets.json'));

function readLocalSecrets() {
  try {
    return JSON.parse(fs.readFileSync(secretsFile, 'utf8'));
  } catch (error) {
    if (error.code !== 'ENOENT') console.warn(`无法读取本地密钥文件 ${secretsFile}: ${error.message}`);
    return {};
  }
}

const serviceDefinitions = [
  {
    id: 'recipe',
    name: '菜谱细化服务',
    port: 5001,
    healthUrl: 'http://127.0.0.1:5001/api/health',
    directoryEnv: 'CULINARY_RECIPE_SERVICE_DIR',
    defaultDirectory: path.resolve(__dirname, '..', 'cooking-process', 'backend', 'services', 'recipe'),
    script: 'app.py',
    args: ['-m', 'uvicorn', 'app:app', '--host', '127.0.0.1', '--port', '5001'],
  },
  {
    id: 'pipeline',
    name: '工艺与图谱服务',
    port: 8003,
    healthUrl: 'http://127.0.0.1:8003/api/health/live',
    dependencyHealthUrl: 'http://127.0.0.1:8003/api/health/dependencies',
    directoryEnv: 'CULINARY_PIPELINE_SERVICE_DIR',
    defaultDirectory: path.resolve(__dirname, '..', '20260707-cooking-v3', 'cooking'),
    script: 'server.py',
    args: ['-m', 'uvicorn', 'server:app', '--host', '127.0.0.1', '--port', '8003'],
  },
];

function serviceDirectory(service) {
  return path.resolve(process.env[service.directoryEnv] || service.defaultDirectory);
}

function pythonExecutable(directory) {
  if (process.env.CULINARY_PYTHON_EXECUTABLE) return process.env.CULINARY_PYTHON_EXECUTABLE;
  const localCandidates = process.platform === 'win32'
    ? [path.join(directory, 'venv', 'Scripts', 'python.exe')]
    : [path.join(directory, 'venv', 'bin', 'python')];
  const localPython = localCandidates.find(candidate => fs.existsSync(candidate));
  return localPython || process.env.PYTHON || 'python';
}

function isLoopback(address) {
  return address === '127.0.0.1' || address === '::1' || address === '::ffff:127.0.0.1';
}

function sendJson(response, status, body) {
  response.statusCode = status;
  response.setHeader('Content-Type', 'application/json; charset=utf-8');
  response.setHeader('Cache-Control', 'no-store');
  response.end(JSON.stringify(body));
}

function delay(ms) {
  return new Promise(resolve => setTimeout(resolve, ms));
}

function canConnectNeo4j() {
  return new Promise(resolve => {
    const socket = net.createConnection({ host: '127.0.0.1', port: 7687 });
    const finish = running => {
      socket.destroy();
      resolve(running);
    };
    socket.setTimeout(700);
    socket.once('connect', () => finish(true));
    socket.once('timeout', () => finish(false));
    socket.once('error', () => finish(false));
  });
}

function createLocalServicePlugin() {
  const managedProcesses = new Map();
  const neo4jDefinition = {
    id: 'neo4j',
    name: 'Neo4j 图数据库',
    port: 7687,
    directoryEnv: 'CULINARY_NEO4J_HOME',
  };
  const services = serviceDefinitions.map(service => ({
    ...service,
    directory: serviceDirectory(service),
  }));

  function stopManaged(ids = [...managedProcesses.keys()]) {
    for (const id of ids) {
      const child = managedProcesses.get(id);
      if (!child) continue;
      managedProcesses.delete(id);
      if (child.exitCode === null && child.signalCode === null) child.kill();
    }
  }

  async function probe(service) {
    if (service.id === 'neo4j') {
      const running = await canConnectNeo4j();
      return {
        id: service.id,
        name: service.name,
        port: service.port,
        running,
        managed: managedProcesses.has(service.id),
        ...(!running ? { warning: 'Neo4j 未就绪；请配置 CULINARY_NEO4J_HOME 或安装并启动 Neo4j 服务' } : {}),
      };
    }
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 1200);
    try {
      const response = await fetch(service.healthUrl, { signal: controller.signal });
      let health;
      try {
        health = await response.json();
      } catch {
        health = undefined;
      }
      let warning;
      if (health?.status === 'degraded') warning = '接口已启动，但图数据库暂不可用';
      if (health?.status === 'warning') warning = health.message || '接口已启动，但菜谱细化模型配置不完整';
      if (response.ok && service.dependencyHealthUrl) {
        const dependencyController = new AbortController();
        const dependencyTimeout = setTimeout(() => dependencyController.abort(), 1800);
        try {
          const dependencyResponse = await fetch(service.dependencyHealthUrl, { signal: dependencyController.signal });
          const dependencyHealth = await dependencyResponse.json();
          if (!dependencyResponse.ok || dependencyHealth?.status !== 'ok') warning = '服务已启动，但图数据库暂不可用';
        } catch {
          warning = '服务已启动，但图数据库状态暂时无法确认';
        } finally {
          clearTimeout(dependencyTimeout);
        }
      }
      return {
        id: service.id,
        name: service.name,
        port: service.port,
        running: response.ok,
        managed: managedProcesses.has(service.id),
        warning,
      };
    } catch {
      return {
        id: service.id,
        name: service.name,
        port: service.port,
        running: false,
        managed: managedProcesses.has(service.id),
      };
    } finally {
      clearTimeout(timeout);
    }
  }

  async function collectStatus() {
    return Promise.all([...services, neo4jDefinition].map(probe));
  }

  function launch(service) {
    const secrets = readLocalSecrets();
    const recipeConfig = secrets.recipe_refinement || {};
    const recipeProvider = (process.env.RECIPE_LLM_PROVIDER || recipeConfig.provider || 'tongyi').trim().toLowerCase();
    const recipeApiKey = process.env[recipeProvider === 'deepseek' ? 'DEEPSEEK_API_KEY' : 'DASHSCOPE_API_KEY']
      || recipeConfig.api_key;
    const serviceEnv = {
      ...process.env,
      CULINARY_LOCAL_SECRETS_FILE: secretsFile,
    };
    if (service.id === 'recipe') {
      serviceEnv.RECIPE_LLM_PROVIDER = recipeProvider;
      if (recipeConfig.model_name && !process.env.RECIPE_LLM_MODEL) serviceEnv.RECIPE_LLM_MODEL = recipeConfig.model_name;
      if (recipeApiKey) serviceEnv[recipeProvider === 'deepseek' ? 'DEEPSEEK_API_KEY' : 'DASHSCOPE_API_KEY'] = recipeApiKey;
    }
    const child = spawn(pythonExecutable(service.directory), service.args, {
      cwd: service.directory,
      env: serviceEnv,
      stdio: 'ignore',
      windowsHide: true,
    });
    managedProcesses.set(service.id, child);
    const removeOnExit = () => {
      if (managedProcesses.get(service.id) === child) managedProcesses.delete(service.id);
    };
    child.once('error', removeOnExit);
    child.once('exit', removeOnExit);
    return child;
  }

  async function waitUntilReady(service, child, timeoutMs = 20000) {
    const deadline = Date.now() + timeoutMs;
    while (Date.now() < deadline) {
      if (child.exitCode !== null || child.signalCode !== null) return false;
      if ((await probe(service)).running) return true;
      await delay(400);
    }
    return (await probe(service)).running;
  }

  async function startNeo4j() {
    if (await canConnectNeo4j()) return { running: true };

    if (process.platform === 'win32') {
      const serviceName = process.env.CULINARY_NEO4J_SERVICE || 'neo4j';
      await new Promise(resolve => {
        const child = spawn('sc.exe', ['start', serviceName], { stdio: 'ignore', windowsHide: true });
        child.once('error', resolve);
        child.once('exit', resolve);
      });
      for (let i = 0; i < 15; i += 1) {
        if (await canConnectNeo4j()) return { running: true };
        await delay(400);
      }
    }

    const home = process.env.CULINARY_NEO4J_HOME || readLocalSecrets().neo4j?.home;
    const command = home && path.join(home, 'bin', process.platform === 'win32' ? 'neo4j.bat' : 'neo4j');
    if (command && fs.existsSync(command)) {
      const child = spawn(command, ['console'], {
        cwd: home,
        env: process.env,
        stdio: 'ignore',
        windowsHide: true,
        ...(process.platform === 'win32' ? { shell: true } : {}),
      });
      managedProcesses.set('neo4j', child);
      const removeOnExit = () => {
        if (managedProcesses.get('neo4j') === child) managedProcesses.delete('neo4j');
      };
      child.once('error', removeOnExit);
      child.once('exit', removeOnExit);
      for (let i = 0; i < 120; i += 1) {
        if (await canConnectNeo4j()) return { running: true };
        if (child.exitCode !== null || child.signalCode !== null) break;
        await delay(500);
      }
    }

    return { running: await canConnectNeo4j() };
  }

  async function startServices() {
    const current = await collectStatus();
    const activeIds = new Set(current.filter(service => service.running).map(service => service.id));
    const pending = services.filter(service => !activeIds.has(service.id));
    const missing = pending.find(service => !fs.existsSync(path.join(service.directory, service.script)));
    if (missing) {
      return {
        ok: false,
        message: `找不到${missing.name}的程序目录。请检查本机项目位置，或设置 ${missing.directoryEnv}。`,
        services: current,
      };
    }

    const neo4jStartup = startNeo4j();
    const started = pending.map(service => ({ service, child: launch(service) }));
    const readiness = await Promise.all(started.map(({ service, child }) => waitUntilReady(service, child)));
    const neo4jResult = await neo4jStartup;
    if (readiness.some(ready => !ready)) {
      const failedNames = started.filter((_, index) => !readiness[index]).map(({ service }) => service.name);
      return {
        ok: false,
        message: `${failedNames.join('、')}未能启动。请检查对应 Python 环境和 requirements.txt 依赖；菜谱细化还需要配置 API Key。其他已启动服务会继续运行。${neo4jResult.running ? '' : ' Neo4j 未就绪，不影响 Python 服务。'}`,
        services: await collectStatus(),
      };
    }

    return {
      ok: true,
      message: neo4jResult.running ? '本地服务与 Neo4j 已就绪。' : 'Python 后端已启动；Neo4j 未就绪，可稍后单独启动图数据库。',
      services: await collectStatus(),
    };
  }

  return {
    name: 'local-python-service-launcher',
    apply: 'serve',
    configureServer(server) {
      server.watcher.once('close', () => stopManaged());
      process.once('exit', () => stopManaged());

      server.middlewares.use((request, response, next) => {
        let url;
        try {
          url = new URL(request.url || '/', `http://${request.headers.host || 'localhost'}`);
        } catch {
          next();
          return;
        }
        if (!['/__local-services/status', '/__local-services/start', '/__local-services/stop'].includes(url.pathname)) {
          next();
          return;
        }

        const host = request.headers.host;
        let hostName = '';
        try {
          hostName = host ? new URL(`http://${host}`).hostname : '';
        } catch {
          hostName = '';
        }
        const origin = request.headers.origin;
        let originAllowed = true;
        if (origin) {
          try {
            const parsedOrigin = new URL(origin);
            originAllowed = parsedOrigin.host.toLowerCase() === String(host).toLowerCase()
              && ['localhost', '127.0.0.1', '::1'].includes(parsedOrigin.hostname);
          } catch {
            originAllowed = false;
          }
        }
        if (!isLoopback(request.socket.remoteAddress) || !['localhost', '127.0.0.1', '::1'].includes(hostName) || !originAllowed) {
          sendJson(response, 403, { ok: false, message: '本地服务控制接口仅允许本机访问。' });
          return;
        }

        if (url.pathname === '/__local-services/status') {
          if (request.method !== 'GET') {
            sendJson(response, 405, { ok: false, message: 'Method not allowed' });
            return;
          }
          void collectStatus().then(servicesStatus => sendJson(response, 200, { ok: true, services: servicesStatus }));
          return;
        }

        if (request.method !== 'POST') {
          sendJson(response, 405, { ok: false, message: 'Method not allowed' });
          return;
        }
        if (url.pathname === '/__local-services/start') {
          void startServices().then(result => sendJson(response, result.ok ? 200 : 503, result));
          return;
        }

        stopManaged();
        void collectStatus().then(servicesStatus => sendJson(response, 200, {
          ok: true,
          message: '已停止由此页面启动的后端服务。',
          services: servicesStatus,
        }));
      });
    },
  };
}

module.exports = createLocalServicePlugin;
