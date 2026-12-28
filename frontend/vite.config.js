import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import path from 'path'

export default defineConfig({
  plugins: [
    react(),
    tailwindcss(),
  ],
  resolve: {
    alias: {
      '@': path.resolve(import.meta.dirname, './src'),
    },
  },
  server: {
    proxy: {
      '/api': 'http://127.0.0.1:8000'
    }
  },
  // npm run test: Vitest, with a browser-like page (jsdom) for components
  test: {
    environment: 'jsdom',
    setupFiles: './src/test/setup.ts',
    // Node 25 has its own localStorage, which hides the page's one: use the page's
    execArgv: ['--no-experimental-webstorage'],
    // Vitest empties CSS files; src/styles/contrast.test.ts needs the real colors of index.css
    css: { include: [/src\/index\.css/] },
  },
})
