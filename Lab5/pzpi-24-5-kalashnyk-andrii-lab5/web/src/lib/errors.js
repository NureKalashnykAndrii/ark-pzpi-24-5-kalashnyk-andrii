// Помилки сервера → зрозумілий текст мовою користувача.
// Сервер пояснює відмови українською, тому відомі повідомлення впізнаємо й беремо з файлів перекладу.
const KNOWN = [
  [/^Email уже зареєстровано/, 'emailTaken'],
  [/^Невірний email або пароль/, 'badCredentials'],
  [/^Невірний поточний пароль/, 'badPassword'],
  [/^Профіль із такою назвою/, 'profileNameTaken'],
  [/^В акваріума вже є вузол/, 'deviceExists'],
  [/^Подію вже усунено/, 'alreadyResolved'],
  [/^Подію вже підтверджено/, 'alreadyAcknowledged'],
  [/^Параметр (?<metric>\w+) досі поза межами профілю \(останнє значення (?<value>[-\d.]+)\)/, 'stillOutOfRange'],
  [/^Датчик досі фіксує протікання/, 'stillLeaking'],
  [/^Датчик (?<metric>\w+) досі передає недостовірні/, 'stillFaulty'],
  [/^Вікно порівняння ще не завершене/, 'windowNotComplete'],
  [/^Не можна заблокувати себе/, 'cannotChangeSelf'],
  [/^Фото більше/, 'photoTooLarge'],
  [/^Дозволені лише JPEG/, 'photoType'],
  [/^Файл не є резервною копією|^Невідомі таблиці в копії/, 'badBackup'],
  [/^Файл сертифіката не є/, 'badCert'],
  [/^Файл ключа не є/, 'badKey'],
  [/^Сертифікат і ключ не утворюють пару/, 'certMismatch'],
  [/^Строк дії сертифіката вже минув/, 'certExpired'],
  [/^Сертифікат не знайдено/, 'certMissing'],
  [/не знайдено$/, 'notFound'],
];

/** Повертає { key, params } для функції перекладу. */
export function describeError(error) {
  if (error?.status === 0) return { key: 'error.offline' };
  if (error?.status === undefined) return { key: 'error.unknown' };
  if (typeof error.detail === 'string') {
    for (const [pattern, key] of KNOWN) {
      const match = error.detail.match(pattern);
      if (match) return { key: `error.${key}`, params: { ...match.groups } };
    }
  }
  if (error.status === 422) return { key: 'error.invalid' };
  if (error.status === 401) return { key: 'error.session' };
  if (error.status === 403) return { key: 'error.forbidden' };
  if (error.status === 413) return { key: 'error.tooLarge' };
  return { key: 'error.server', params: { status: error.status } };
}
