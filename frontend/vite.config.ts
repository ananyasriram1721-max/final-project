import { defineConfig, loadEnv } from 'vite'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')

  return {
    base: process.env.GITHUB_ACTIONS
      ? `/${process.env.GITHUB_REPOSITORY?.split('/')[1]}/`
      : '/',
    define: {
      __SENSOR_API_URL__: JSON.stringify(env.VITE_API_URL || '')
    },
    server: {
      port: 5173,
      proxy: {
        '/api': {
          target: 'http://localhost:8000',
          changeOrigin: true
        }
      }
    }
  }
})
