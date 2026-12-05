import { defineConfig } from 'vite';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import react from '@vitejs/plugin-react';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const sharedContractsDir = path.resolve(__dirname, '../../shared/contracts');

const createProxyConfig = () => ({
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
  '/api/marketing': {
    target: process.env.VITE_MARKETING_API_URL || 'http://127.0.0.1:5002',
    changeOrigin: true,
  },
  '/api/social': {
    target: process.env.VITE_MARKETING_API_URL || 'http://127.0.0.1:5002',
    changeOrigin: true,
  },
  '/api': {
    target: process.env.VITE_API_GATEWAY_URL || 'http://127.0.0.1:5000',
    changeOrigin: true,
  },
});

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      '@contracts': sharedContractsDir,
    },
  },
  server: {
    host: '127.0.0.1',
    port: 5173,
    proxy: createProxyConfig(),
    fs: { allow: [path.resolve(__dirname, '../..')] },
  },
  preview: {
    host: '127.0.0.1',
    port: 4173,
    proxy: createProxyConfig(),
  },
  build: {
    outDir: 'dist',
    sourcemap: false,
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (id.includes('node_modules')) {
            return 'vendor-react';
          }
        },
      },
    },
  },
});
