// MF-11: сторінки адміністратора лише відкриваються й читаються; єдина зміна - резервна копія, яку тест сам видаляє.
import { expect, test } from '@playwright/test';

import { login } from './helpers.js';

const { ADMIN_EMAIL, ADMIN_PASSWORD } = process.env;

test.skip(!ADMIN_PASSWORD, 'Не задано ADMIN_PASSWORD');

test.beforeEach(async ({ page }) => {
  await login(page, ADMIN_EMAIL, ADMIN_PASSWORD);
});

const SECTIONS = {
  '/admin': "На зв'язку",
  '/admin/users': ADMIN_EMAIL,
  '/admin/devices': 'Прошивка',
  '/admin/parameters': 'Скільки діб зберігати сирі показання',
  '/admin/audit': 'auth.login',
  '/admin/jobs': 'Повтор сповіщень про непідтверджені події',
  '/admin/export': 'Формат',
  '/admin/certificate': 'самопідписаний',
};

test('усі розділи відкриваються і показують дані', async ({ page }) => {
  for (const [path, text] of Object.entries(SECTIONS)) {
    await page.goto(path);
    await expect(page.getByRole('main').getByText(text).first(), path).toBeVisible();
    await expect(page.getByRole('alert'), path).toHaveCount(0);
  }
});

test('резервна копія створюється і завантажується, відновлення вимагає назви', async ({ page }) => {
  await page.goto('/admin/backups');
  await page.getByRole('button', { name: 'Створити копію' }).click();
  await expect(page.getByText('Копію створено')).toBeVisible();
  const first = page.getByRole('row').nth(1);
  const name = await first.getByRole('cell').first().innerText();
  expect(name).toMatch(/^aquastar-.*\.json\.gz$/);

  const download = page.waitForEvent('download');
  await first.getByRole('button', { name: 'Завантажити' }).click();
  expect((await download).suggestedFilename()).toBe(name);

  await first.getByRole('button', { name: 'Відновити' }).click();
  const confirm = page.getByRole('dialog');
  await confirm.getByLabel('Щоб підтвердити').fill('не та назва');
  await expect(confirm.getByRole('button', { name: 'Відновити' })).toBeDisabled();
  await confirm.getByRole('button', { name: 'Скасувати' }).click();

  // Сервер зберігає лише кілька останніх копій, тож тестова не має витісняти справжні
  await first.getByRole('button', { name: 'Видалити' }).click();
  await confirm.getByRole('button', { name: 'Видалити' }).click();
  await expect(page.getByRole('cell', { name, exact: true })).toHaveCount(0);
});

test('звичайний користувач не бачить адміністрування', async ({ page, request }) => {
  await page.route('**/api/users/me', async (route) => {
    const response = await route.fetch();
    await route.fulfill({ response, json: { ...(await response.json()), role: 'user' } });
  });
  await page.goto('/admin');
  await expect(page.getByText('Потрібні права адміністратора')).toBeVisible();
  expect((await request.get('/api/admin/stats')).status()).toBe(401);
});
