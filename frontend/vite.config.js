import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// Django serves the built files from /static/frontend/bundle/ (collectstatic
// picks them up from frontend/static). In development, `npm run dev` serves
// them with hot reload when Django runs with VITE_DEV_SERVER set.
export default defineConfig(({ command }) => ({
  plugins: [react(), tailwindcss()],
  base: command === 'build' ? '/static/frontend/bundle/' : '/',
  build: {
    outDir: 'static/frontend/bundle',
    emptyOutDir: true,
    manifest: true,
    rollupOptions: { input: 'src/main.jsx' },
  },
  server: {
    port: 5173,
    strictPort: true,
    origin: 'http://localhost:5173',
    cors: true,
  },
}))
