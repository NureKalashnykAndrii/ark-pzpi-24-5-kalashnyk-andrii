// Підготовка графіка показань для Chart.js: лінія, межі профілю, позначки якості та обслуговування.
import {
  Chart, Filler, Legend, LinearScale, LineController, LineElement, PointElement, TimeScale, Tooltip,
} from 'chart.js';
import 'chartjs-adapter-date-fns';

import { toWallClock } from './format.js';

Chart.register(Filler, Legend, LinearScale, LineController, LineElement, PointElement, TimeScale, Tooltip);

const COLORS = { line: '#0f766e', band: 'rgb(15 118 110 / 14%)', limit: '#55666b', suspect: '#b36b00', invalid: '#b3261e', ink: '#16262a', grid: '#e3eaeb' };
const HOUR = 3600 * 1000;
const DAY = 24 * HOUR;
// Довший проміжок без показань - розрив лінії: вузол не працював
const MAX_GAP = { raw: HOUR, hour: 3 * HOUR, day: 3 * DAY };

/** Рядки сервера (показання або агрегати) → точки зі спільними полями. */
export function toPoints(rows, kind, timeZone) {
  return rows.map((row) => (kind === 'raw'
    ? { x: +toWallClock(row.measured_at, timeZone), y: row.value, quality: row.quality }
    : { x: +toWallClock(row.bucket_start, timeZone), y: row.avg_value, min: row.min_value, max: row.max_value, quality: 'valid' }));
}

/** Межі осі Y. Недостовірні значення (−127 °C) не враховуємо, щоб вони не стиснули графік. */
export function valueRange(points, limits) {
  const values = points.filter((p) => p.quality !== 'invalid').flatMap((p) => [p.min ?? p.y, p.max ?? p.y]);
  if (limits) values.push(...limits);
  if (!values.length) return { min: 0, max: 1 };
  const low = Math.min(...values);
  const high = Math.max(...values);
  const margin = (high - low || 1) * 0.08;
  return { min: low - margin, max: high + margin };
}

/** Підпис позначки осі часу. Для періоду, довшого за добу, - два рядки: дата і час. */
export function tickFormatter(locale, from, to) {
  const dayMonth = new Intl.DateTimeFormat(locale, { day: 'numeric', month: 'short' });
  const hours = new Intl.DateTimeFormat(locale, { hour: '2-digit', minute: '2-digit' });
  return (value) => {
    const date = new Date(value);
    if (to - from > DAY) return [dayMonth.format(date), hours.format(date)];
    return date.getHours() || date.getMinutes() ? hours.format(date) : dayMonth.format(date);
  };
}

/** Вертикальні лінії з номерами в моменти обслуговування. */
const maintenanceMarks = {
  id: 'maintenanceMarks',
  afterDatasetsDraw(chart, _, { marks }) {
    const { ctx, chartArea: area, scales } = chart;
    ctx.save();
    ctx.font = '600 12px system-ui, sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    marks.forEach((mark, index) => {
      const x = scales.x.getPixelForValue(mark.x);
      if (x < area.left || x > area.right) return;
      ctx.strokeStyle = ctx.fillStyle = COLORS.ink;
      ctx.setLineDash([2, 3]);
      ctx.beginPath();
      ctx.moveTo(x, area.top);
      ctx.lineTo(x, area.bottom);
      ctx.stroke();
      ctx.beginPath();
      ctx.arc(x, area.top + 10, 9, 0, 2 * Math.PI);
      ctx.fill();
      ctx.fillStyle = '#fff';
      ctx.fillText(String(index + 1), x, area.top + 10);
    });
    ctx.restore();
  },
};

function markDataset(label, points, style, color, y) {
  return {
    label, data: points.map((p) => ({ ...p, y: y ?? p.y, real: p.y })), showLine: false,
    clip: false, // позначка біля краю малюється повністю
    pointStyle: style, pointRadius: 6, pointHoverRadius: 8, pointHitRadius: 10, borderColor: color, backgroundColor: color, pointBorderWidth: 2,
  };
}

function limitDataset(label, value, from, to) {
  return { label, data: [{ x: from, y: value, real: value }, { x: to, y: value, real: value }], borderColor: COLORS.limit, borderDash: [7, 5], borderWidth: 1.5, pointRadius: 0, pointHitRadius: 0 };
}

/**
 * Налаштування Chart.js.
 * text - функція перекладу, number і time - форматування значення й моменту часу мовою користувача.
 */
export function buildConfig({ points, kind, limits, marks, from, to, title, text, number, time, tick }) {
  const range = valueRange(points, limits);
  const good = points.filter((p) => p.quality !== 'invalid');
  const datasets = [{
    label: kind === 'raw' ? title : text('chart.average'), data: good.map((p) => ({ ...p, real: p.y })),
    borderColor: COLORS.line, backgroundColor: COLORS.line, borderWidth: 2, pointRadius: good.length === 1 ? 4 : 0, pointHitRadius: 8, spanGaps: MAX_GAP[kind],
  }];
  if (kind !== 'raw') {
    const edge = { borderWidth: 0, pointRadius: 0, pointHitRadius: 0, spanGaps: MAX_GAP[kind] };
    datasets.push(
      { ...edge, label: text('chart.range'), data: good.map((p) => ({ x: p.x, y: p.max, real: p.max, low: p.min })), fill: '+1', backgroundColor: COLORS.band },
      { ...edge, label: 'min', data: good.map((p) => ({ x: p.x, y: p.min, real: p.min })) },
    );
  }
  const suspect = points.filter((p) => p.quality === 'suspect');
  const invalid = points.filter((p) => p.quality === 'invalid');
  if (suspect.length) datasets.push(markDataset(text('quality.suspect'), suspect, 'triangle', COLORS.suspect));
  // Недостовірна точка стоїть на нижньому краї, справжнє значення - у підказці
  if (invalid.length) datasets.push(markDataset(text('quality.invalid'), invalid, 'crossRot', COLORS.invalid, range.min));
  if (limits) {
    datasets.push(limitDataset(text('chart.lowerLimit'), limits[0], from, to), limitDataset(text('chart.upperLimit'), limits[1], from, to));
  }

  return {
    type: 'line',
    data: { datasets },
    options: {
      animation: false,
      maintainAspectRatio: false,
      parsing: false,
      layout: { padding: { right: 10 } },
      interaction: { mode: 'nearest', axis: 'x', intersect: false },
      scales: {
        x: { type: 'time', min: from, max: to, grid: { color: COLORS.grid }, ticks: { color: COLORS.limit, maxRotation: 0, autoSkipPadding: 24, callback: tick } },
        y: { ...range, grid: { color: COLORS.grid }, title: { display: true, text: title, color: COLORS.limit }, ticks: { color: COLORS.limit, includeBounds: false, callback: number } },
      },
      plugins: {
        maintenanceMarks: { marks },
        legend: { position: 'bottom', labels: { color: COLORS.ink, usePointStyle: false, boxHeight: 6, filter: (item) => item.text !== 'min' } },
        tooltip: {
          filter: (item) => item.dataset.label !== 'min',
          callbacks: { title: (items) => (items.length ? time(items[0].raw.x) : ''), label: ({ dataset, raw }) => `${dataset.label}: ${raw.low === undefined ? '' : `${number(raw.low)}–`}${number(raw.real)}` },
        },
      },
    },
    plugins: [maintenanceMarks],
  };
}

export { Chart };
