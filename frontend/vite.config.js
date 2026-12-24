import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

export default defineConfig(({ command }) => ({
  plugins: [react()],
  // Django serves the built files under /static/.
  base: command === 'build' ? '/static/' : '/',
  server: { proxy: { '/api': 'http://localhost:8000' } },
}));
