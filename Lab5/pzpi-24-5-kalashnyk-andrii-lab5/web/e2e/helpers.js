// Дії, спільні для наскрізних тестів: власний користувач, вузол і його показання.
import { expect } from '@playwright/test';

export const PASSWORD = 'E2e-password-1';

export const uniqueEmail = () => `e2e-${Date.now()}@example.com`;

export async function login(page, email, password) {
  await page.goto('/login');
  await page.getByLabel('Електронна пошта').fill(email);
  await page.getByLabel('Пароль').fill(password);
  await page.getByRole('button', { name: 'Увійти' }).click();
  await expect(page.getByRole('heading', { name: 'Акваріуми' })).toBeVisible();
}

/** Видаляє тестового користувача разом з усіма його даними. */
export async function deleteUser(request, email, password = PASSWORD) {
  const response = await request.post('/api/auth/login', { form: { username: email, password } });
  if (!response.ok()) return; // уже видалений самим тестом
  const headers = { Authorization: `Bearer ${(await response.json()).access_token}` };
  expect((await request.delete('/api/users/me', { headers })).status()).toBe(204);
}

/** Надсилає показання ключем вузла, як справжній ESP32. */
export async function send(request, key, readings) {
  const response = await request.post('/api/device/measurements', {
    headers: { 'X-Device-Key': key }, data: { firmware_version: 'e2e', readings },
  });
  expect(response.status(), await response.text()).toBe(200);
  return response.json();
}

export const minutesAgo = (minutes) => new Date(Date.now() - minutes * 60_000).toISOString();

/** Кілька показань одного параметра поспіль; останнє - endMinutesAgo хвилин тому. */
export function series(metric, values, endMinutesAgo = 0) {
  return values.map((value, i) => ({
    metric, value, raw_value: value, measured_at: minutesAgo(endMinutesAgo + (values.length - 1 - i)),
  }));
}

/** Дві доби звичайних показань раз на 20 хвилин: для графіків і порівняння «до/після». */
export function history() {
  const readings = [];
  for (let minutes = 50 * 60; minutes > 30; minutes -= 20) {
    const after = minutes < 25 * 60 ? 1 : 0; // після «обслуговування» вода трохи тепліша
    const measured_at = minutesAgo(minutes);
    readings.push(
      { metric: 'temperature', value: 25 + after * 0.6 + Math.sin(minutes / 200) * 0.3, raw_value: 24.7, measured_at },
      { metric: 'ph', value: 7 + Math.cos(minutes / 300) * 0.1, raw_value: 7.15, measured_at },
      { metric: 'level', value: 95 - (3000 - minutes) / 1000, measured_at },
    );
  }
  return readings.map((r) => ({ ...r, value: Number(r.value.toFixed(3)) }));
}
