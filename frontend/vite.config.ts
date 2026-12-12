import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  return {
    plugins: [react(), tailwindcss()],
    server: {
      host: '0.0.0.0',
      allowedHosts: ['.e2b.app'],
      ...(env.API_PROXY_TARGET ? { proxy: { '/api': { target: env.API_PROXY_TARGET, changeOrigin: true } } } : {}),
    },
  }
})
