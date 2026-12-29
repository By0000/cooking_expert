import { defineConfig, loadEnv } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig(({ mode }) => {
  const env = { ...loadEnv(mode, process.cwd(), ''), ...process.env };
  return {
    plugins: [react()],
    server: {
      host: '127.0.0.1', port: Number(env.CKBMS_PORT || 5174), strictPort: true,
      proxy: { '/api': { target: env.CKBMS_BACKEND_URL || 'http://127.0.0.1:8004', changeOrigin: true } },
    },
    preview: { port: 5174, strictPort: true },
  };
});

