import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// Separate from vite.config.js so `npm run build` never picks up test-only
// config. Run with: npm test
export default defineConfig({
  plugins: [react()],
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: './src/tests/setupTests.js',
    css: true,
  },
});
