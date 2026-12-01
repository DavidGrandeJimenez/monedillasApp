import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react-swc'

// En desarrollo, /api va a la API local (uvicorn en el puerto 8002).
// En Cloudflare Pages lo atiende la función functions/api/[[path]].js.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5175,
    proxy: { '/api': 'http://127.0.0.1:8002' },
  },
  preview: {
    proxy: { '/api': 'http://127.0.0.1:8002' },
  },
})
