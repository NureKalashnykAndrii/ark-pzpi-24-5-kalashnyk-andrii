// Вхід користувача: токен у localStorage, профіль - у пам'яті.
import { get, writable } from 'svelte/store';

const KEY = 'aquastar.token';

export const token = writable(localStorage.getItem(KEY));
export const user = writable(null);

token.subscribe((value) => (value ? localStorage.setItem(KEY, value) : localStorage.removeItem(KEY)));

export function getToken() {
  return get(token);
}

export function logout() {
  token.set(null);
  user.set(null);
}
