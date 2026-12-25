// Дати й числа через Intl. Сервер віддає час в UTC, показуємо - у часовому поясі профілю.

export function formatNumber(value, locale, digits = 1) {
  if (value === null || value === undefined) return '—';
  return new Intl.NumberFormat(locale, { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(value);
}

export function formatDateTime(iso, locale, timeZone) {
  if (!iso) return '—';
  return new Intl.DateTimeFormat(locale, { dateStyle: 'medium', timeStyle: 'short', timeZone }).format(new Date(iso));
}

export function formatDate(iso, locale, timeZone) {
  if (!iso) return '—';
  return new Intl.DateTimeFormat(locale, { dateStyle: 'medium', timeZone }).format(new Date(iso));
}

const UNITS = [['day', 86400], ['hour', 3600], ['minute', 60], ['second', 1]];

/** «3 хвилини тому». */
export function formatAgo(iso, locale, now = Date.now()) {
  if (!iso) return '—';
  const seconds = Math.round((new Date(iso).getTime() - now) / 1000);
  const [unit, size] = UNITS.find(([, s]) => Math.abs(seconds) >= s) ?? UNITS.at(-1);
  return new Intl.RelativeTimeFormat(locale, { numeric: 'auto' }).format(Math.round(seconds / size), unit);
}

export function formatBytes(bytes, locale) {
  const [value, unit] = bytes < 1024 * 1024 ? [bytes / 1024, 'kilobyte'] : [bytes / 1024 / 1024, 'megabyte'];
  return new Intl.NumberFormat(locale, { style: 'unit', unit, maximumFractionDigits: 1 }).format(value);
}

/** Складники часу в поясі: { year, month, day, hour, minute, second }. */
function zonedParts(date, timeZone) {
  const parts = new Intl.DateTimeFormat('en-US', {
    timeZone, hourCycle: 'h23', year: 'numeric', month: 'numeric', day: 'numeric',
    hour: 'numeric', minute: 'numeric', second: 'numeric',
  }).formatToParts(date);
  return Object.fromEntries(parts.map((p) => [p.type, Number(p.value)]));
}

/** Дата, чий *місцевий* час збігається з часом у поясі профілю: Chart.js уміє показувати лише місцевий. */
export function toWallClock(iso, timeZone) {
  const p = zonedParts(new Date(iso), timeZone);
  return new Date(p.year, p.month - 1, p.day, p.hour, p.minute, p.second);
}

const pad = (n) => String(n).padStart(2, '0');

/** Значення для <input type="datetime-local"> у поясі профілю. */
export function toLocalInput(date, timeZone) {
  const p = zonedParts(new Date(date), timeZone);
  return `${p.year}-${pad(p.month)}-${pad(p.day)}T${pad(p.hour)}:${pad(p.minute)}`;
}

/** Значення <input type="datetime-local"> у поясі профілю → ISO в UTC. */
export function fromLocalInput(value, timeZone) {
  const wanted = Date.parse(`${value}Z`);
  let guess = wanted;
  // Два кроки: перший знаходить зсув поясу, другий уточнює його біля переходу на літній час
  for (let i = 0; i < 2; i++) {
    const p = zonedParts(new Date(guess), timeZone);
    guess += wanted - Date.UTC(p.year, p.month - 1, p.day, p.hour, p.minute);
  }
  return new Date(guess).toISOString();
}

/** Сортування за назвою з урахуванням абетки мови. */
export function sortByName(items, locale) {
  const collator = new Intl.Collator(locale, { numeric: true });
  return [...items].sort((a, b) => collator.compare(a.name, b.name));
}
