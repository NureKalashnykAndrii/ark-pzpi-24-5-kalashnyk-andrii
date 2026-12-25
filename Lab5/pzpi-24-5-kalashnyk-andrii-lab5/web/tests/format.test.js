import { describe, expect, it } from 'vitest';

import {
  formatAgo, formatBytes, formatDateTime, formatNumber, fromLocalInput, sortByName, toLocalInput, toWallClock,
} from '../src/lib/format.js';

const KYIV = 'Europe/Kyiv';

describe('числа', () => {
  it('мають десятковий знак своєї мови', () => {
    expect(formatNumber(25.5, 'uk')).toBe('25,5');
    expect(formatNumber(25.5, 'en')).toBe('25.5');
    expect(formatNumber(7, 'uk', 2)).toBe('7,00');
  });

  it('порожнє значення показано рискою, а нуль — числом', () => {
    expect(formatNumber(null, 'uk')).toBe('—');
    expect(formatNumber(0, 'uk')).toBe('0,0');
  });

  it('розмір файла', () => {
    expect(formatBytes(2048, 'en')).toBe('2 kB');
    expect(formatBytes(3 * 1024 * 1024, 'en')).toBe('3 MB');
  });
});

describe('час', () => {
  it('переводиться з UTC у пояс профілю', () => {
    expect(formatDateTime('2026-12-24T22:30:00Z', 'uk', KYIV)).toMatch(/25 груд.*2026.*00:30/);
    expect(toLocalInput('2026-07-01T09:05:00Z', KYIV)).toBe('2026-07-01T12:05');
  });

  it('введений у поясі профілю повертається в UTC взимку, влітку й біля переходу', () => {
    expect(fromLocalInput('2026-12-24T12:00', KYIV)).toBe('2026-12-24T10:00:00.000Z');
    expect(fromLocalInput('2026-07-01T12:05', KYIV)).toBe('2026-07-01T09:05:00.000Z');
    expect(fromLocalInput('2026-03-29T04:30', KYIV)).toBe('2026-03-29T01:30:00.000Z');
    expect(fromLocalInput('2026-03-29T02:30', KYIV)).toBe('2026-03-29T00:30:00.000Z');
  });

  it('на графіку місцевий час дорівнює часу профілю', () => {
    const date = toWallClock('2026-12-24T22:30:15Z', KYIV);
    expect([date.getDate(), date.getHours(), date.getMinutes(), date.getSeconds()]).toEqual([25, 0, 30, 15]);
  });

  it('відносний час', () => {
    const now = Date.parse('2026-12-24T10:00:00Z');
    expect(formatAgo('2026-12-24T09:57:00Z', 'uk', now)).toBe('3 хвилини тому');
    expect(formatAgo('2026-12-24T08:00:00Z', 'en', now)).toBe('2 hours ago');
    expect(formatAgo(null, 'uk', now)).toBe('—');
  });
});

it('назви сортуються за українською абеткою', () => {
  const names = sortByName([{ name: 'Їжак' }, { name: 'Яр 10' }, { name: 'Ґава' }, { name: 'Яр 9' }, { name: 'Гай' }], 'uk').map((x) => x.name);
  expect(names).toEqual(['Гай', 'Ґава', 'Їжак', 'Яр 9', 'Яр 10']);
});
