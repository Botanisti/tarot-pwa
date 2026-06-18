import { defineConfig } from 'vite'
import { svelte } from '@sveltejs/vite-plugin-svelte'
import { VitePWA } from 'vite-plugin-pwa'

// Backendin osoite. Devissä proxytetaan /api → localhost:8000.
// Tuotannossa aseta VITE_API_BASE (esim. "" jos Caddy reitittää /api samaan originiin).
const API_BASE = process.env.VITE_API_BASE ?? ''

export default defineConfig({
  plugins: [
    svelte(),
    VitePWA({
      registerType: 'autoUpdate',
      includeAssets: ['icons/favicon.svg'],
      manifest: {
        name: 'Tarot — korttien kirja',
        short_name: 'Tarot',
        description: 'Selaa tarot-pakkaa ja tunnista kortti kameralla.',
        lang: 'fi',
        theme_color: '#0b0b0e',
        background_color: '#0b0b0e',
        display: 'standalone',
        orientation: 'portrait',
        start_url: '/',
        icons: [
          { src: 'icons/icon-192.png', sizes: '192x192', type: 'image/png' },
          { src: 'icons/icon-512.png', sizes: '512x512', type: 'image/png' },
          { src: 'icons/icon-512.png', sizes: '512x512', type: 'image/png', purpose: 'maskable' },
        ],
      },
      workbox: {
        // Esivälimuistitetaan sovelluskuori + cards.json (sisältö offline heti).
        globPatterns: ['**/*.{js,css,html,svg,json,woff2}'],
        navigateFallback: 'index.html',
        runtimeCaching: [
          {
            // Korttikuvat: lataa kerran, sitten välimuistista (offline-selailu).
            urlPattern: ({ url }) => url.pathname.startsWith('/cards/'),
            handler: 'CacheFirst',
            options: {
              cacheName: 'card-images',
              expiration: { maxEntries: 90, maxAgeSeconds: 60 * 60 * 24 * 365 },
            },
          },
          {
            // Google Fonts -tyylit (Playfair Display, EB Garamond).
            urlPattern: ({ url }) => url.origin === 'https://fonts.googleapis.com',
            handler: 'StaleWhileRevalidate',
            options: { cacheName: 'google-fonts-css' },
          },
          {
            // Google Fonts -fonttitiedostot (offline ensimmäisen latauksen jälkeen).
            urlPattern: ({ url }) => url.origin === 'https://fonts.gstatic.com',
            handler: 'CacheFirst',
            options: {
              cacheName: 'google-fonts-files',
              expiration: { maxEntries: 12, maxAgeSeconds: 60 * 60 * 24 * 365 },
            },
          },
        ],
      },
      devOptions: { enabled: false },
    }),
  ],
  server: {
    host: true, // saatavilla LAN:issa (puhelintestaus)
    proxy: {
      '/api': {
        target: process.env.VITE_API_TARGET ?? 'http://localhost:8000',
        changeOrigin: true,
        rewrite: (p) => p.replace(/^\/api/, ''),
      },
    },
  },
  define: {
    __API_BASE__: JSON.stringify(API_BASE),
  },
  build: { target: 'es2020' },
})

// HUOM: kamera vaatii suojatun kontekstin. localhost on OK ilman HTTPS:ää,
// mutta puhelintestaukseen LAN-IP:llä tarvitset HTTPS:n. Helpoin:
//   npm i -D @vitejs/plugin-basic-ssl  ja lisää basicSsl() plugineihin.
