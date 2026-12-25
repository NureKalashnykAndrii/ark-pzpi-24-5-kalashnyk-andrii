// Спільні для всіх сторінок повідомлення і вікно підтвердження.
import { writable } from 'svelte/store';

import { translateError } from '../i18n/index.js';

export const toasts = writable([]);
let nextId = 1;

export function notify(text, tone = 'success') {
  const id = nextId++;
  toasts.update((items) => [...items, { id, text, tone }]);
  setTimeout(() => toasts.update((items) => items.filter((t) => t.id !== id)), tone === 'danger' ? 8000 : 4000);
}

/** Виконує дію; про невдачу повідомляє на екрані. Повертає true, якщо дія вдалася. */
export async function attempt(action, successText) {
  try {
    await action();
    if (successText) notify(successText);
    return true;
  } catch (error) {
    notify(translateError(error), 'danger');
    return false;
  }
}

export const confirmation = writable(null);

/** Питає підтвердження. typed - рядок, який треба ввести для найнебезпечніших дій. */
export function confirm({ title, text, action, typed = null }) {
  return new Promise((resolve) => confirmation.set({ title, text, action, typed, resolve }));
}

/** Прокручує вузьке меню так, щоб поточний пункт було видно. */
export function showCurrent(nav) {
  nav.querySelector('[aria-current]')?.scrollIntoView({ block: 'nearest', inline: 'center' });
}
