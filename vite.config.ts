import fs from 'fs';
import { fileURLToPath, URL } from 'node:url';
import { defineConfig } from 'vite';
import vue from '@vitejs/plugin-vue';
import vueJsx from '@vitejs/plugin-vue-jsx';
import { getSSL, getFrontendIP, getBackendIP, OS, detectOS } from './config/vite/OS';
import tailwindcss from '@tailwindcss/vite'

const withPortfolioTitle = (html: string) =>
  html.replace(/<title>.*<\/title>/, '<title>Okan | Software Developer</title>');

export default defineConfig({
  plugins: [
    vue(),
    vueJsx(),
    tailwindcss(),
    // Serves /portfolio with the correct <title> from the start, so it is right even without JS
    // and does not flash "Project Vocab" before the router sets it.
    // Dev server: per request. Build: an extra dist/portfolio/index.html, which nginx serves for /portfolio.
    // Keep the title in sync with meta.title of the portfolio route in router/index.ts.
    {
      name: 'route-title',
      // After Vite's own HTML plugin, so index.html is already in the bundle.
      enforce: 'post',
      transformIndexHtml(html, ctx) {
        if (ctx.originalUrl?.startsWith('/portfolio')) return withPortfolioTitle(html);
      },
      generateBundle(_, bundle) {
        const index = bundle['index.html'];
        if (index?.type === 'asset')
          this.emitFile({ type: 'asset', fileName: 'portfolio/index.html', source: withPortfolioTitle(String(index.source)) });
      },
    },
  ],
  optimizeDeps: {
    include: ['vue', 'vue-router', 'pinia', '@fontsource/nunito']
  },
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./main/src/frontend', import.meta.url))
    }
  },
  css: {
    preprocessorOptions: {
      scss: {
        additionalData: `@use "/main/src/frontend/junk/scss/color-palette.scss" as *;\n@use "/main/src/frontend/junk/scss/variables.scss" as *;\n`
      }
    }
  },
  server: {
    host: true,
    port: 443,
    hmr: {
      host: getFrontendIP(), // your public IP / nip.io hostname
      protocol: 'wss',               // force WebSocket over HTTPS
      port: 443,
      overlay: false
    },
    https: {
      key: fs.readFileSync(getSSL().key),
      cert: fs.readFileSync(getSSL().cert)
    },
    proxy: {
      '/api': {
        target: `https://${getBackendIP()}:5174`, // Uvicorn backend
        changeOrigin: true,
        secure: false,
        ws: true, // practice session websocket (/api/ws/...)
        rewrite: (path) => path.replace(/^\/api/, '')
      }
    },
  }
});
