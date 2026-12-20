import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { resolve } from 'path'

// API_KEY se lee del .env del backend (carpeta padre)
const apiKey = loadEnv('', resolve(__dirname, '..'), '').API_KEY || process.env.API_KEY || ''
const BACKEND_URL = 'http://localhost:8000'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: {
      '@': resolve(__dirname, 'src'),
      '@components': resolve(__dirname, 'src/components'),
      '@hooks': resolve(__dirname, 'src/hooks'),
      '@stores': resolve(__dirname, 'src/stores'),
    },
  },
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: ['./src/test/setup.ts'],
  },
  build: {
    target: 'es2022',
    sourcemap: true,
    rollupOptions: {
      output: {
        manualChunks: {
          vendor: ['react', 'react-dom'],
          router: ['react-router-dom'],
          query: ['@tanstack/react-query'],
          state: ['zustand'],
        },
      },
    },
  },
  server: {
    port: 3000,
    proxy: Object.fromEntries(
      [
        '/auth', '/gmail', '/drive', '/command', '/agents', '/skills', '/hooks',
        '/steering', '/mcp', '/ai', '/quick-actions', '/providers', '/connections',
      ].map((path) => [
        path,
        // La API key se añade aquí (lado servidor) y nunca llega al navegador
        { target: BACKEND_URL, headers: apiKey ? { 'X-API-Key': apiKey } : {} },
      ]),
    ),
  },
})
