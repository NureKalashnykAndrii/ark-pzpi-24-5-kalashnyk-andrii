import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: 'e2e',
  workers: 1, // сценарії змінюють спільну базу, тому йдуть по черзі
  timeout: 60_000,
  reporter: 'list',
  use: {
    baseURL: process.env.BASE_URL ?? 'https://localhost:8443',
    ignoreHTTPSErrors: true, // сертифікат самопідписаний
    locale: 'uk-UA',
    timezoneId: 'Europe/Kyiv',
    viewport: { width: 1440, height: 900 },
  },
  projects: [
    { name: 'tests', testIgnore: 'screens.spec.js' },
    // Знімки сторінок для звіту: docker compose run --rm e2e npm run screens
    { name: 'screens', testMatch: 'screens.spec.js' },
  ],
});
