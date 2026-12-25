// Знімки всіх сторінок на ширині комп'ютера й телефона (test-results/screens).
// Дані - власного користувача; наприкінці він видаляється.
import { expect, test } from '@playwright/test';

import { deleteUser, history, login, minutesAgo, PASSWORD, send, series, uniqueEmail } from './helpers.js';

const { ADMIN_EMAIL, ADMIN_PASSWORD } = process.env;
const WIDTHS = [1440, 390];

async function shoot(page, path, name) {
  for (const width of WIDTHS) {
    await page.setViewportSize({ width, height: 900 });
    await page.goto(path);
    await page.waitForLoadState('networkidle');
    await page.waitForTimeout(400); // анімація графіків
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
    expect.soft(overflow, `${path} на ${width} px ширша за екран`).toBeLessThanOrEqual(0);
    await page.screenshot({ path: `test-results/screens/${name}-${width}.png`, fullPage: true });
  }
}

test('сторінки власника', async ({ page, request }) => {
  test.setTimeout(180_000);
  const email = uniqueEmail();
  await shoot(page, '/login', 'login');
  await shoot(page, '/register', 'register');
  try {
    await request.post('/api/auth/register', {
      data: { email, password: PASSWORD, full_name: 'Марія', consent: true },
    });
    const token = (await (await request.post('/api/auth/login', { form: { username: email, password: PASSWORD } })).json()).access_token;
    const post = async (path, data) => {
      const response = await request.post(`/api${path}`, { headers: { Authorization: `Bearer ${token}` }, data });
      expect(response.ok(), `${path}: ${await response.text()}`).toBeTruthy();
      return response.json();
    };
    const profile = await post('/profiles', { name: 'Тропічний прісноводний', temp_min: 24, temp_max: 27, ph_min: 6.5, ph_max: 7.5, level_min: 80, level_max: 100 });
    const reef = await post('/aquariums', { name: 'Вітальня', volume_l: 120, water_type: 'fresh', profile_id: profile.id });
    await post('/aquariums', { name: 'Дуже довга назва акваріума для перевірки перенесення рядків', volume_l: 60, water_type: 'marine' });
    const { id: device, api_key: key } = await post('/devices', { aquarium_id: reef.id, name: 'ESP32 вітальня' });
    await send(request, key, history());
    await send(request, key, [...series('temperature', [28.6, 28.8, 29.1]), ...series('ph', [7.12]), ...series('level', [91.5]), ...series('leak', [1])]);
    await post(`/devices/${device}/calibrations`, { metric: 'ph', ref1: 7, raw1: 7.1, ref2: 4, raw2: 4.1 });

    const maintenance = await request.post(`/api/aquariums/${reef.id}/maintenance`, {
      headers: { Authorization: `Bearer ${token}` }, data: { type: 'water_change', performed_at: minutesAgo(25 * 60), note: 'Підміна 25% води' },
    });
    expect(maintenance.ok(), await maintenance.text()).toBeTruthy();
    await login(page, email, PASSWORD);
    const base = `/aquariums/${reef.id}`;
    for (const [path, name] of [
      ['/', 'aquariums'], [base, 'overview'], [`${base}/charts`, 'charts'], [`${base}/maintenance`, 'maintenance'],
      [`${base}/device`, 'device'], ['/profiles', 'profiles'], ['/events', 'events'], ['/settings', 'settings'], ['/no-such-page', 'not-found'],
    ]) await shoot(page, path, name);
  } finally {
    await deleteUser(request, email);
  }
});

test('сторінки адміністратора', async ({ page }) => {
  test.skip(!ADMIN_PASSWORD, 'Не задано ADMIN_PASSWORD');
  test.setTimeout(180_000);
  await login(page, ADMIN_EMAIL, ADMIN_PASSWORD);
  await shoot(page, '/admin', 'admin-stats');
  for (const name of ['users', 'devices', 'parameters', 'audit', 'jobs', 'backups', 'export', 'certificate']) {
    await shoot(page, `/admin/${name}`, `admin-${name}`);
  }
});
