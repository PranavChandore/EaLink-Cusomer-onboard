import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
        configure: (proxy, _options) => {
          proxy.on('error', (err, _req, _res) => {
            if (err.code === 'ECONNRESET' || err.code === 'EPIPE') return;
            console.error('API proxy error:', err);
          });
        },
      },
      '/ws': {
        target: 'ws://localhost:8000',
        ws: true,
        configure: (proxy, _options) => {
          proxy.on('error', (err, _req, _res) => {
            if (err.code === 'ECONNRESET' || err.code === 'EPIPE') return;
            console.error('WS proxy error:', err);
          });
        },
      },
    },
  },
  build: {
    chunkSizeWarningLimit: 600,
    rollupOptions: {
      output: {
        manualChunks: {
          // MUI core
          'mui-core': ['@mui/material', '@emotion/react', '@emotion/styled'],
          // MUI icons (large)
          'mui-icons': ['@mui/icons-material'],
          // AG Grid
          'ag-grid': ['ag-grid-react', 'ag-grid-community'],
          // Monaco editor
          'monaco': ['@monaco-editor/react'],
          // Charts
          'charts': ['recharts'],
          // React router + React Flow
          'routing': ['react-router-dom', 'reactflow'],
          // Utilities
          'utils': ['axios', 'zustand', 'date-fns', 'lodash', 'react-hot-toast'],
        },
      },
    },
  },
})
