// Переклад інтерфейсу. Мова - з профілю користувача, до входу - з браузера.
import { derived, get } from 'svelte/store';

import { describeError } from '../lib/errors.js';
import { formatNumber } from '../lib/format.js';
import { user } from '../lib/session.js';
import { METRICS } from '../lib/state.js';
import en from './en.json';
import uk from './uk.json';

const MESSAGES = { uk, en };

export function browserLocale(languages = navigator.languages) {
  return languages[0]?.toLowerCase().startsWith('uk') ? 'uk' : 'en';
}

export const locale = derived(user, ($user) => $user?.locale ?? browserLocale());
export const timezone = derived(user, ($user) => $user?.timezone ?? Intl.DateTimeFormat().resolvedOptions().timeZone);

export function translate(lang, key, params = {}) {
  const text = MESSAGES[lang][key];
  if (text === undefined) return key;
  return text.replace(/\{(\w+)\}/g, (_, name) => params[name] ?? '');
}

/** $t('ключ', { параметр }) */
export const t = derived(locale, ($locale) => (key, params) => translate($locale, key, params));

export function translateError(error) {
  const lang = get(locale);
  const { key, params = {} } = describeError(error);
  const metric = params.metric;
  return translate(lang, key, {
    ...params,
    metric: metric && translate(lang, `metric.${metric}`),
    value: params.value && formatNumber(Number(params.value), lang, METRICS[metric]?.digits ?? 1),
  });
}
