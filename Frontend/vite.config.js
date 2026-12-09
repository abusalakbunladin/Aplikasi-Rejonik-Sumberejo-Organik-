import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { defineConfig } from 'vite'
import { readFileSync } from 'node:fs'
import process from 'node:process'

const { version } = JSON.parse(readFileSync(new URL('./package.json', import.meta.url), 'utf-8'))

// Backend yang menerima permintaan /api saat `npm run dev` / `npm run preview` (ubah lewat VITE_PROXY_TARGET).
const targetBackend = process.env.VITE_PROXY_TARGET || 'http://127.0.0.1:8000'
const proxy = { '/api': { target: targetBackend, changeOrigin: true } }

// https://vite.dev/config/
export default defineConfig({
  plugins: [
    tailwindcss(),
    react()],
  // Nomor versi rilis (dari package.json) tersedia di kode sebagai import.meta.env.VITE_APP_VERSION.
  define: { 'import.meta.env.VITE_APP_VERSION': JSON.stringify(version) },
  // Dengan proxy, situs dan API satu asal (origin) juga saat pengembangan, jadi tidak perlu CORS.
  server: { proxy },
  preview: { proxy },
})
