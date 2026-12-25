// Єдине місце, звідки вебклієнт звертається до сервера.
import { getToken, logout } from './session.js';

export class ApiError extends Error {
  /** status = 0 - сервер недоступний; detail - пояснення сервера (рядок або список помилок полів). */
  constructor(status, detail) {
    super(typeof detail === 'string' ? detail : `HTTP ${status}`);
    this.status = status;
    this.detail = detail;
  }
}

async function send(method, path, { json, form, query } = {}) {
  const url = query ? `${path}?${buildQuery(query)}` : path;
  const headers = {};
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  let body = form;
  if (json !== undefined) {
    headers['Content-Type'] = 'application/json';
    body = JSON.stringify(json);
  }

  let response;
  try {
    response = await fetch(`/api${url}`, { method, headers, body });
  } catch {
    throw new ApiError(0, null);
  }
  if (response.ok) return response;

  // Токен прострочений або користувача заблоковано: App покаже сторінку входу
  if (response.status === 401 && token) logout();
  const data = await response.json().catch(() => null);
  throw new ApiError(response.status, data?.detail ?? null);
}

/** Параметри запиту без порожніх значень. */
export function buildQuery(query) {
  const filled = Object.entries(query).filter(([, value]) => value !== undefined && value !== null && value !== '');
  return new URLSearchParams(filled).toString();
}

async function request(method, path, options) {
  const response = await send(method, path, options);
  return response.status === 204 ? null : response.json();
}

export const api = {
  get: (path, query) => request('GET', path, { query }),
  post: (path, json) => request('POST', path, { json }),
  put: (path, json) => request('PUT', path, { json }),
  patch: (path, json) => request('PATCH', path, { json }),
  del: (path) => request('DELETE', path),

  login: (email, password) => request('POST', '/auth/login', { form: new URLSearchParams({ username: email, password }) }),

  /** Надсилає файли: { назва поля: File }. */
  upload(path, files) {
    const form = new FormData();
    for (const [name, file] of Object.entries(files)) form.append(name, file);
    return request('POST', path, { form });
  },

  /** Усі сторінки списку: сервер віддає щонайбільше 200 записів за раз. */
  async all(path, query = {}) {
    const items = [];
    for (;;) {
      const page = await request('GET', path, { query: { ...query, limit: 200, offset: items.length } });
      items.push(...page);
      if (page.length < 200) return items;
    }
  },

  /** Завантажує файл через запит із токеном: звичайне посилання не передало б заголовок Authorization. */
  async download(path, filename, query) {
    const response = await send('GET', path, { query });
    const link = document.createElement('a');
    link.href = URL.createObjectURL(await response.blob());
    link.download = filename;
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  },
};
