import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
// @ts-ignore The local launcher is a Node-only CommonJS Vite development plugin.
import createLocalServicePlugin from './vite-local-services.cjs';
export default defineConfig({
    plugins: [react(), createLocalServicePlugin()],
    server: {
        host: '0.0.0.0',
        port: 5173,
        proxy: {
            '/api/r2c': {
                target: 'http://127.0.0.1:5001',
                changeOrigin: true,
                rewrite: (path) => path.replace(/^\/api\/r2c/, '/api'),
            },
            '/api': {
                target: 'http://127.0.0.1:8003',
                changeOrigin: true,
            },
        },
    },
});
