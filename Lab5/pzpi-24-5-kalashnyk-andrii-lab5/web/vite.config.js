import { svelte } from '@sveltejs/vite-plugin-svelte';
import { defineConfig } from 'vitest/config';

export default defineConfig({
  plugins: [svelte()],
  // Модульні тести - лише з tests/; наскрізні в e2e/ запускає Playwright
  test: { include: ['tests/**/*.test.js'] },
});
