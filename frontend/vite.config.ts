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
      proxy: {
        ...(env.API_PROXY_TARGET ? { '/api': { target: env.API_PROXY_TARGET, changeOrigin: true } } : {}),
        ...(env.SECURITY_API_PROXY_TARGET ? { '/security-api': { target: env.SECURITY_API_PROXY_TARGET, changeOrigin: true, rewrite: (path: string) => path.replace(/^\/security-api(?=\/|$)/, '/api') } } : {}),
      },
    },
  }
})
