// Шлях власника акваріума від реєстрації до видалення облікового запису.
// База справжня, тому тест працює лише з власним користувачем і наприкінці видаляє його.
import { expect, test } from '@playwright/test';

import { deleteUser, history, login, minutesAgo, PASSWORD, send, series, uniqueEmail } from './helpers.js';

const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==', 'base64');
const NAME = 'Тестовий акваріум';

test.describe.configure({ mode: 'serial' });

const email = uniqueEmail();
let page;
let key;
let url;

const dialog = () => page.getByRole('dialog');
const save = () => dialog().getByRole('button', { name: 'Зберегти' }).click();
const tab = async (name) => page.getByRole('navigation', { name: NAME }).getByRole('link', { name, exact: true }).click();

test.beforeAll(async ({ browser }) => {
  page = await browser.newPage();
});

test.afterAll(async () => {
  await deleteUser(page.request, email);
  await page.close();
});

test('реєстрація потребує згоди, вхід — правильного пароля', async () => {
  await page.goto('/register');
  await page.getByLabel("Ім'я").fill('Тест E2E');
  await page.getByLabel('Електронна пошта').fill(email);
  await page.getByLabel('Пароль').fill(PASSWORD);
  await page.getByRole('button', { name: 'Зареєструватися' }).click();
  await expect(page).toHaveURL(/register/); // без згоди форма не надсилається
  await page.getByLabel('Погоджуюся на обробку').check();
  await page.getByRole('button', { name: 'Зареєструватися' }).click();
  await expect(page.getByText('Акваріумів ще немає')).toBeVisible();

  await page.getByRole('button', { name: 'Вийти' }).click();
  await page.getByLabel('Електронна пошта').fill(email);
  await page.getByLabel('Пароль').fill('wrong-password');
  await page.getByRole('button', { name: 'Увійти' }).click();
  await expect(page.getByRole('alert')).toHaveText('Неправильна пошта або пароль');
  await login(page, email, PASSWORD);
});

test('MF-1: створення акваріума, фото і QR-код', async () => {
  await page.getByRole('button', { name: 'Додати акваріум' }).click();
  await dialog().getByLabel('Назва').fill(NAME);
  await dialog().getByLabel("Об'єм").fill('120');
  await save();
  await expect(page.getByRole('heading', { name: NAME })).toBeVisible();
  await expect(page.getByText('Без вузла')).toBeVisible();
  url = new URL(page.url()).pathname;

  await page.getByLabel('Вибрати фото').setInputFiles({ name: 'a.png', mimeType: 'image/png', buffer: PNG });
  await expect(page.getByRole('img', { name: NAME })).toBeVisible();

  await page.getByRole('button', { name: 'QR-код' }).click();
  await expect(dialog().getByRole('img', { name: /QR-код акваріума/ })).toBeVisible();
  await page.keyboard.press('Escape');
});

test('MF-2: профіль меж призначається акваріуму', async () => {
  await page.goto('/profiles');
  await page.getByRole('button', { name: 'Створити профіль' }).click();
  await dialog().getByLabel('Назва').fill('Тестові межі');
  const temperature = dialog().getByRole('group', { name: 'Температура' });
  await temperature.getByLabel('Від').fill('28');
  await expect(dialog().getByText('нижня межа має бути меншою')).toBeVisible();
  await temperature.getByLabel('Від').fill('24');
  await dialog().getByLabel(NAME).check();
  await save();
  await expect(page.getByRole('article').filter({ hasText: 'Тестові межі' })).toContainText(NAME);
  await expect(page.getByText('24,0–27,0 °C')).toBeVisible();
});

test('MF-7: вузол створюється, ключ показується один раз', async () => {
  await page.goto(`${url}/device`);
  await page.getByRole('button', { name: 'Створити вузол' }).click();
  key = await dialog().locator('code').innerText();
  expect(key.length).toBeGreaterThan(30);
  await dialog().getByRole('button', { name: 'Закрити' }).click();
  await page.reload();
  await expect(page.getByRole('heading', { name: 'Вимірювальний вузол' })).toBeVisible();
  await expect(page.locator('body')).not.toContainText(key);

  await page.getByLabel('Інтервал вимірювань').fill('30');
  await page.getByRole('button', { name: 'Зберегти' }).first().click();
  await expect(page.getByText('Збережено')).toBeVisible();
  const config = await page.request.get('/api/device/config', { headers: { 'X-Device-Key': key } });
  expect((await config.json()).interval_s).toBe(30);
});

test('MF-3: показання вузла з\'являються на картці', async () => {
  await send(page.request, key, history());
  await send(page.request, key, [...series('temperature', [25.5], 10), ...series('ph', [7.1], 10), ...series('level', [92], 10), ...series('leak', [0])]);
  await page.goto('/');
  const card = page.getByRole('link', { name: new RegExp(NAME) });
  await expect(card).toContainText('25,5 °C');
  await expect(card).toContainText('Норма');
  await expect(card).toContainText("Вузол на зв'язку");
});

test('MF-8: графіки за різні періоди й види даних', async () => {
  await page.goto(`${url}/charts`);
  await expect(page.getByRole('img', { name: 'Температура, °C' })).toBeVisible();
  await page.getByText('Показати таблицею').click();
  await expect(page.getByRole('cell', { name: 'Достовірне' }).first()).toBeVisible();
  await page.getByLabel('Період').selectOption('7d');
  await expect(page.getByLabel('Дані')).toHaveValue('hour');
  await page.getByLabel('Період').selectOption('custom');
  await page.getByLabel('Від', { exact: true }).fill('2020-01-01T00:00');
  await page.getByLabel('До', { exact: true }).fill('2020-01-02T00:00');
  await expect(page.getByText('За цей період даних немає')).toBeVisible();
  await page.getByLabel('До', { exact: true }).fill('2019-01-02T00:00');
  await expect(page.getByText('Початок періоду має бути раніше')).toBeVisible();
});

test('MF-5: подію не можна усунути, доки параметр не в нормі', async () => {
  await send(page.request, key, series('temperature', [29, 29.1, 29.2]));
  await page.goto('/events');
  const event = page.getByRole('listitem').filter({ hasText: 'Вихід за межі' });
  await expect(event).toContainText('Активна');
  await event.getByRole('button', { name: 'Підтвердити' }).click();
  await expect(event).toContainText('Підтверджена');
  await event.getByRole('button', { name: 'Усунено' }).click();
  await expect(page.getByText('Ще не можна усунути: Температура досі поза межами')).toBeVisible();

  await send(page.request, key, series('temperature', [25.4]));
  await event.getByRole('button', { name: 'Усунено' }).click();
  await expect(event).toContainText('Усунена');
});

test('MF-7: калібрування pH за двома точками', async () => {
  await page.goto(`${url}/device`);
  await expect(page.getByText('Час калібрувати')).toBeVisible();
  await page.getByRole('button', { name: 'Узяти поточне' }).first().click();
  await expect(page.getByLabel('Сире значення 1')).toHaveValue('7.1');
  await page.getByLabel('Сире значення 2').fill('4.1');
  await page.getByRole('button', { name: 'Зберегти' }).last().click();
  await expect(page.getByText('Чинне')).toBeVisible();
  await expect(page.getByRole('cell', { name: '1,0000' })).toBeVisible();
  const config = await (await page.request.get('/api/device/config', { headers: { 'X-Device-Key': key } })).json();
  expect(config.calibrations.ph).toMatchObject({ slope: 1, offset: -0.1 });
});

test('MF-6, MF-8, MF-9: запис обслуговування, порівняння і підсумок', async () => {
  await page.goto(`${url}/maintenance`);
  await page.getByRole('button', { name: 'Додати запис' }).click();
  // Поле часу - у поясі профілю (Київ), як і браузер у цьому тесті
  const local = new Date(Date.parse(minutesAgo(25 * 60))).toLocaleString('sv-SE', { timeZone: 'Europe/Kyiv' }).slice(0, 16).replace(' ', 'T');
  await dialog().getByLabel('Час').fill(local);
  await dialog().getByLabel('Примітка').fill('Підміна 25% води');
  await dialog().getByLabel('Фото').setInputFiles({ name: 'm.png', mimeType: 'image/png', buffer: PNG });
  await save();
  const record = page.getByRole('article');
  await expect(record).toContainText('Підміна 25% води');
  await expect(record.getByRole('img')).toBeVisible();
  await record.getByRole('button', { name: 'Порівняти' }).click();
  await expect(record.getByRole('row', { name: /Температура/ })).toContainText('+0,');
  await record.getByRole('button', { name: 'Створити підсумок' }).click();
  await expect(record.getByRole('heading', { name: 'Підсумок' })).toBeVisible({ timeout: 45_000 });
});

test('мова, пароль, копія даних і видалення облікового запису', async () => {
  await page.goto('/settings');
  await page.getByLabel('Мова').selectOption('en');
  await page.getByRole('button', { name: 'Зберегти' }).click();
  await expect(page.getByRole('heading', { name: 'Settings' })).toBeVisible();
  await page.goto('/');
  await expect(page.getByRole('link', { name: new RegExp(NAME) })).toContainText('25.4 °C');

  await page.goto('/settings');
  await page.getByLabel('Current password').fill('wrong-password');
  await page.getByLabel('New password').fill(PASSWORD);
  await page.getByRole('button', { name: 'Change password' }).click();
  await expect(page.getByText('The current password is wrong')).toBeVisible();

  const download = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Download my data' }).click();
  expect((await download).suggestedFilename()).toBe('aquastar-my-data.json');

  await page.getByRole('button', { name: 'Delete account' }).click();
  await expect(dialog().getByRole('button', { name: 'Delete' })).toBeDisabled();
  await dialog().getByLabel('To confirm').fill(email);
  await dialog().getByRole('button', { name: 'Delete' }).click();
  await expect(page).toHaveURL(/login/);
  const response = await page.request.post('/api/auth/login', { form: { username: email, password: PASSWORD } });
  expect(response.status()).toBe(401);
});
