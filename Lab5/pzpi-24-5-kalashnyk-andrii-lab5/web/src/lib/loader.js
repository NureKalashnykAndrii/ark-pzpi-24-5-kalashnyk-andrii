// Завантаження даних сторінки: стани «завантаження», «помилка», «готово» і тихе оновлення.
import { onMount } from 'svelte';
import { writable } from 'svelte/store';

export function createLoader(fetcher) {
  const store = writable({ data: null, error: null, loading: true });
  let last = 0;

  async function reload({ silent = false } = {}) {
    const current = ++last; // відповідь на застарілий запит не має затерти новішу
    if (!silent) store.set({ data: null, error: null, loading: true });
    try {
      const data = await fetcher();
      if (current === last) store.set({ data, error: null, loading: false });
    } catch (error) {
      // Під час тихого оновлення старі дані лишаються на екрані разом із повідомленням
      if (current === last) store.update((s) => ({ data: silent ? s.data : null, error, loading: false }));
    }
  }

  return { subscribe: store.subscribe, reload, refresh: () => reload({ silent: true }) };
}

/** Повторює дію, доки сторінка відкрита й видима. Викликати під час створення компонента. */
export function every(ms, action) {
  onMount(() => {
    const timer = setInterval(() => {
      if (!document.hidden) action();
    }, ms);
    return () => clearInterval(timer);
  });
}
