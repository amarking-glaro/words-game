import path from 'path';
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

const srcAliases = [
  'api',
  'assets',
  'components',
  'config',
  'entities',
  'mock',
  'pages',
  'store',
  'styles',
  'types',
  'utils',
];

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: Object.fromEntries(
      srcAliases.map((name) => [name, path.resolve(__dirname, `src/${name}`)]),
    ),
  },
  server: {
    proxy: {
      '/game_web': {
        target: 'http://localhost:8080',
        changeOrigin: true,
      },
      '/auth': {
        target: 'http://localhost:8081',
        changeOrigin: true,
      },
    },
  },
});
