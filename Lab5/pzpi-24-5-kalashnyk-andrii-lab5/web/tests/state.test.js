import { readFileSync } from 'node:fs';

import { describe, expect, it } from 'vitest';

import uk from '../src/i18n/uk.json';
import { buildConfig, tickFormatter, toPoints, valueRange } from '../src/lib/chart.js';
import { EVENT_ICONS, EVENT_STATUS, isOutside, METRICS, QUALITY, STATES } from '../src/lib/state.js';

const limits = { temp_min: 24, temp_max: 27, ph_min: 6.5, ph_max: 7.5, level_min: 85, level_max: 100 };

describe('стани', () => {
  it('кожен має значок і назву', () => {
    const icons = readFileSync('src/components/Icon.svelte', 'utf8');
    for (const [group, specs] of Object.entries({ state: STATES, quality: QUALITY, eventStatus: EVENT_STATUS })) {
      for (const [name, spec] of Object.entries(specs)) {
        expect(uk).toHaveProperty([`${group}.${name}`]);
        expect(icons).toContain(`${spec.icon}: '`);
      }
    }
    for (const type of Object.keys(EVENT_ICONS)) expect(uk).toHaveProperty([`eventType.${type}`]);
    for (const metric of Object.keys(METRICS)) expect(uk).toHaveProperty([`metric.${metric}`]);
  });

  it('межі включно; недостовірне значення відхиленням не вважається', () => {
    expect(isOutside('temperature', { value: 27, quality: 'valid' }, limits)).toBe(false);
    expect(isOutside('temperature', { value: 27.1, quality: 'suspect' }, limits)).toBe(true);
    expect(isOutside('temperature', { value: -127, quality: 'invalid' }, limits)).toBe(false);
    expect(isOutside('ph', { value: 3, quality: 'valid' }, null)).toBe(false);
  });
});

describe('графік', () => {
  it('недостовірні значення не розтягують вісь', () => {
    const rows = [25, -127, 26].map((value, i) => ({ value, quality: value < 0 ? 'invalid' : 'valid', measured_at: `2026-12-24T10:0${i}:00Z` }));
    const range = valueRange(toPoints(rows, 'raw', 'UTC'), [24, 27]);
    expect(range.min).toBeGreaterThan(23);
    expect(range.max).toBeLessThan(28);
  });

  it('для агрегатів вісь охоплює мінімум і максимум', () => {
    const points = toPoints([{ bucket_start: '2026-12-24T10:00:00Z', avg_value: 25, min_value: 20, max_value: 30 }], 'hour', 'UTC');
    expect(valueRange(points, null).min).toBeLessThan(20);
    expect(valueRange(points, null).max).toBeGreaterThan(30);
  });

  it('позначки якості не обрізаються краєм', () => {
    const points = ['valid', 'suspect', 'invalid'].map((quality, x) => ({ x, y: 25, quality }));
    const { data } = buildConfig({ points, kind: 'raw', limits: null, marks: [], from: 0, to: 2, title: 'T', text: (key) => key });
    const clip = Object.fromEntries(data.datasets.map((set) => [set.label, set.clip]));
    expect(clip).toEqual({ T: undefined, 'quality.suspect': false, 'quality.invalid': false });
  });

  it('під віссю — дата і час, якщо період довший за добу', () => {
    const [from, day] = [new Date(2026, 11, 23), 24 * 3600 * 1000];
    const noon = new Date(2026, 11, 23, 12);
    expect(tickFormatter('uk', +from, +from + 3 * day)(noon)).toEqual(['23 груд.', '12:00']);
    expect(tickFormatter('uk', +from, +from + day)(noon)).toBe('12:00');
  });
});
