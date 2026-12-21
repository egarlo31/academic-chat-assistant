import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// Por defecto el servidor de desarrollo escucha solo en loopback: las
// vulnerabilidades conocidas de Vite/Vitest afectan al dev server y no debe
// quedar expuesto a la red local. Para exponerlo a propósito:
//   VITE_DEV_HOST=0.0.0.0 npm run dev
const devHost = process.env.VITE_DEV_HOST || '127.0.0.1';

export default defineConfig({
  plugins: [react()],
  server: {
    host: devHost,
    port: 5173,
    strictPort: true,
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
        secure: false,
      },
      '/health': {
        target: 'http://localhost:8000',
        changeOrigin: true,
        secure: false,
      },
    },
  },
  preview: {
    host: devHost,
    port: 4173,
  },
});
