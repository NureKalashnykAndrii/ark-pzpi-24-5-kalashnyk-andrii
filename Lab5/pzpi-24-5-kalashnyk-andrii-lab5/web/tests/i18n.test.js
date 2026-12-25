import { readdirSync, readFileSync } from 'node:fs';

import { describe, expect, it } from 'vitest';

import en from '../src/i18n/en.json';
import uk from '../src/i18n/uk.json';
import { describeError } from '../src/lib/errors.js';

const params = (text) => [...text.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort();

const sources = readdirSync('src', { recursive: true })
  .filter((name) => /\.(svelte|js)$/.test(name))
  .map((name) => readFileSync(`src/${name}`, 'utf8'))
  .join('\n')
  .replace(/^\s*(import|\}) .*from '.*';$/gm, ''); // назви модулів схожі на ключі перекладу

describe('переклади', () => {
  it('мають однакові ключі обома мовами', () => {
    expect(Object.keys(en).sort()).toEqual(Object.keys(uk).sort());
  });

  it('мають однакові параметри й не мають порожніх текстів', () => {
    for (const key of Object.keys(uk)) {
      expect([key, new Set(params(en[key]))]).toEqual([key, new Set(params(uk[key]))]);
      expect(uk[key] && en[key], key).toBeTruthy();
    }
  });

  it('містять кожен ключ, ужитий у коді', () => {
    const used = [...sources.matchAll(/'([a-zA-Z]+\.[a-zA-Z_.]+)'/g)].map((m) => m[1]);
    const groups = new Set(Object.keys(uk).map((key) => key.split('.')[0]));
    const missing = used.filter((key) => groups.has(key.split('.')[0]) && !(key in uk) && !key.endsWith('.'));
    expect(missing).toEqual([]);
    expect(used.length).toBeGreaterThan(100);
  });
});

describe('describeError', () => {
  it('пояснює відмову усунути подію', () => {
    const detail = 'Параметр temperature досі поза межами профілю (останнє значення 28.100)';
    expect(describeError({ status: 409, detail })).toEqual({ key: 'error.stillOutOfRange', params: { metric: 'temperature', value: '28.100' } });
  });

  it('розрізняє відсутність зв\'язку, перевірку полів і невідомі помилки', () => {
    expect(describeError({ status: 0 }).key).toBe('error.offline');
    expect(describeError({ status: 422, detail: [{ msg: 'x' }] }).key).toBe('error.invalid');
    expect(describeError({ status: 500, detail: 'щось нове' })).toEqual({ key: 'error.server', params: { status: 500 } });
    expect(describeError(new TypeError('x')).key).toBe('error.unknown');
  });

  it('має переклад для кожного повідомлення', () => {
    const errors = readFileSync('src/lib/errors.js', 'utf8');
    for (const [, key] of errors.matchAll(/\/, '(\w+)'\]/g)) expect(uk, key).toHaveProperty([`error.${key}`]);
  });
});
