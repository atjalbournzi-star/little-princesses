import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  server: {
    host: '127.0.0.1',
    port: 5173,
    proxy: {
      '/api/v1/studio': {
        target: process.env.VITE_STUDIO_API_URL || 'http://127.0.0.1:5001',
        changeOrigin: true,
      },
      '/api/measurements/studio': {
        target: process.env.VITE_STUDIO_API_URL || 'http://127.0.0.1:5001',
        changeOrigin: true,
      },
      '/api/v1/marketing': {
        target: process.env.VITE_MARKETING_API_URL || 'http://127.0.0.1:5002',
        changeOrigin: true,
      },
      '/api/v1/social': {
        target: process.env.VITE_MARKETING_API_URL || 'http://127.0.0.1:5002',
        changeOrigin: true,
      },
      '/api': {
        target: process.env.VITE_API_GATEWAY_URL || 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
    },
  },
  preview: {
    host: '127.0.0.1',
    port: 4173,
  },
  build: {
    outDir: 'dist',
    sourcemap: false,
  },
});
