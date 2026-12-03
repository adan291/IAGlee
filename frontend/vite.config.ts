import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { resolve } from 'path'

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
    proxy: {
      '/auth': 'http://localhost:8000',
      '/gmail': 'http://localhost:8000',
      '/drive': 'http://localhost:8000',
      '/command': 'http://localhost:8000',
      '/agents': 'http://localhost:8000',
      '/skills': 'http://localhost:8000',
      '/hooks': 'http://localhost:8000',
      '/steering': 'http://localhost:8000',
      '/mcp': 'http://localhost:8000',
      '/ai': 'http://localhost:8000',
      '/quick-actions': 'http://localhost:8000',
      '/providers': 'http://localhost:8000',
      '/connections': 'http://localhost:8000',
    },
  },
})
