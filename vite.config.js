import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig(({ command }) => ({
  // Relative asset URLs so GitHub Pages and any static folder can host the build.
  // The dev server keeps root-absolute URLs.
  base: command === 'build' ? './' : '/',
  plugins: [react()],
  server: {
    host: '127.0.0.1',
    port: 5173,
    // Fail instead of silently moving to 5174+ when 5173 is taken.
    strictPort: true,
  },
}));
