import { loadEnv } from 'vite';
const env = { ...loadEnv('development', process.cwd(), ''), ...process.env };
const target = env.CKBMS_BACKEND_URL || 'http://127.0.0.1:8004';
try {
  const response = await fetch(target + '/api/health', { signal: AbortSignal.timeout(5000) });
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  const value = await response.json();
  console.log(`Backend connected: ${target} (${value.version || value.status})`);
} catch (error) {
  console.error(`Backend unavailable: ${target}\\n${error.message}\\nStart the independent CKBMS backend in another terminal:\\n  cd /d D:\\work\\cookingsystem\\cook-database\\n  set PYTHONPATH=..\\cook-data-core\\src\\;.\\n  python -m backend.main\\nNo database or expert backend process was created.`);
  process.exitCode = 1;
}


