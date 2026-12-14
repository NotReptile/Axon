import { defineConfig } from 'vite'
export default defineConfig({
  server: {
    strictPort: true,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8765',
        changeOrigin: true,
        configure(p) {
          p.on('proxyReq', (req) => {
            const origin = req.getHeader('origin')
            if (origin === 'http://127.0.0.1:5173' || origin === 'http://localhost:5173')
              req.setHeader('origin', 'http://127.0.0.1:8765')
          })
        },
      },
    },
  },
  build: {
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (id.includes('/node_modules/three/build/three.core')) return 'math'
          if (id.includes('/node_modules/three/')) return 'scene'
        },
      },
    },
  },
})
