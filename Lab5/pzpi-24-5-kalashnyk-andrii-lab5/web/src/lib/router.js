// Маршрути вебклієнта на History API: адреса сторінки → її назва і параметри.
import { writable } from 'svelte/store';

const ROUTES = [
  ['/', 'aquariums'],
  ['/login', 'login'],
  ['/register', 'register'],
  ['/aquariums/:id', 'aquarium'],
  ['/aquariums/:id/:tab', 'aquarium'],
  ['/profiles', 'profiles'],
  ['/events', 'events'],
  ['/settings', 'settings'],
  ['/admin', 'admin'],
  ['/admin/:section', 'admin'],
];

export function match(path) {
  const parts = path.split('/').filter(Boolean);
  for (const [pattern, name] of ROUTES) {
    const expected = pattern.split('/').filter(Boolean);
    if (expected.length !== parts.length) continue;
    const params = {};
    const fits = expected.every((part, i) => {
      if (!part.startsWith(':')) return part === parts[i];
      params[part.slice(1)] = decodeURIComponent(parts[i]);
      return true;
    });
    if (fits) return { name, params };
  }
  return { name: 'notFound', params: {} };
}

export const route = writable(match(location.pathname));

export function navigate(path, { replace = false } = {}) {
  if (path !== location.pathname) history[replace ? 'replaceState' : 'pushState'](null, '', path);
  route.set(match(path));
  window.scrollTo(0, 0);
}

window.addEventListener('popstate', () => route.set(match(location.pathname)));

/** Звичайні посилання <a href="/..."> відкриваються без перезавантаження сторінки. */
document.addEventListener('click', (event) => {
  const link = event.target.closest?.('a[href^="/"]');
  if (!link || link.target || event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey) return;
  event.preventDefault();
  navigate(link.getAttribute('href'));
});
