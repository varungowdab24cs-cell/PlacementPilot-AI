import react from '@vitejs/plugin-react';
import { defineConfig, loadEnv } from 'vite';

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '');
  const target = process.env.API_PROXY_TARGET || env.API_PROXY_TARGET || 'http://127.0.0.1:8000';
  const proxy = { '/api': { target, changeOrigin: true, rewrite: (path: string) => path.replace(/^\/api/, '') } };
  return {
    plugins: [react()],
    server: { proxy, host: '127.0.0.1', strictPort: true },
    preview: { proxy, host: '127.0.0.1', strictPort: true },
    test: { environment: 'jsdom', setupFiles: './src/test/setup.ts', clearMocks: true },
  };
});
