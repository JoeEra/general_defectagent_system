import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'

const DEFAULT_API_GATEWAY = 'http://127.0.0.1:8080'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  const apiGateway = env.VITE_API_GATEWAY ?? DEFAULT_API_GATEWAY

  return {
    plugins: [react()],
    server: {
      port: 5173,
      proxy: {
        '/api': {
          target: apiGateway,
          changeOrigin: true
        }
      }
    }
  }
})
