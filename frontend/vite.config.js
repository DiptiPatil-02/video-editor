import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [
    react(),
    tailwindcss(),
  ],
  server: {
    port: 3000,
    proxy: {
      // Route /upload, /generate, /status, /stats, /output, /projects to backend
      '/upload': { target: 'http://localhost:8001', changeOrigin: true },
      '/generate': { target: 'http://localhost:8001', changeOrigin: true },
      '/status': { target: 'http://localhost:8001', changeOrigin: true },
      '/stats': { target: 'http://localhost:8001', changeOrigin: true },
      '/output': { target: 'http://localhost:8001', changeOrigin: true },
      '/projects': { target: 'http://localhost:8001', changeOrigin: true },
      '/analytics': { target: 'http://localhost:8001', changeOrigin: true },
    }
  }
})
