<script>
  import Loaded from '../../components/Loaded.svelte';
  import MeasurementChart from '../../components/MeasurementChart.svelte';
  import { locale, t, timezone } from '../../i18n/index.js';
  import { api } from '../../lib/api.js';
  import { toPoints } from '../../lib/chart.js';
  import { formatDateTime, formatNumber, fromLocalInput, toLocalInput, toWallClock } from '../../lib/format.js';
  import { createLoader } from '../../lib/loader.js';
  import { METRICS } from '../../lib/state.js';

  const RAW_LIMIT = 5000; // більше сервер за один запит не віддає
  const DAY = 24 * 3600 * 1000;
  const PERIODS = { '24h': 1, '3d': 3, '7d': 7, '30d': 30 };

  let { details } = $props();
  let metric = $state('temperature');
  let period = $state('24h');
  let kind = $state('raw');
  let customFrom = $state(toLocalInput(Date.now() - DAY, $timezone));
  let customTo = $state(toLocalInput(Date.now(), $timezone));

  const spec = $derived(METRICS[metric]);
  const title = $derived($t(`metric.${metric}`) + (spec.unit && `, ${spec.unit}`));
  const limits = $derived(details.profile && [details.profile[spec.min], details.profile[spec.max]]);
  const wrongRange = $derived(period === 'custom' && !(customFrom && customTo && customFrom < customTo));

  // Вибрані параметри запиту зберігаються разом із відповіддю, щоб підписи не випереджали дані
  const chart = createLoader(async () => {
    const [shownMetric, shownKind] = [metric, kind];
    const to = period === 'custom' ? fromLocalInput(customTo, $timezone) : new Date().toISOString();
    const from = period === 'custom' ? fromLocalInput(customFrom, $timezone) : new Date(Date.now() - PERIODS[period] * DAY).toISOString();
    const range = { from, to, metric: shownMetric };
    const [rows, maintenance] = await Promise.all([
      shownKind === 'raw'
        ? api.get(`/aquariums/${details.id}/measurements`, { ...range, limit: RAW_LIMIT })
        : api.get(`/aquariums/${details.id}/aggregates`, { ...range, period: shownKind }),
      api.all(`/aquariums/${details.id}/maintenance`),
    ]);
    const marks = maintenance
      .filter((record) => record.performed_at >= from && record.performed_at <= to)
      .reverse()
      .map((record) => ({ ...record, x: +toWallClock(record.performed_at, $timezone) }));
    return {
      kind: shownKind, rows, marks, points: toPoints(rows, shownKind, $timezone),
      from: +toWallClock(from, $timezone), to: +toWallClock(to, $timezone),
    };
  });

  function choosePeriod() {
    // За довгий період сирих показань забагато, тому пропонуємо погодинні
    if (period === '7d' || period === '30d') kind = 'hour';
    if (period === '24h' || period === '3d') kind = 'raw';
  }

  $effect(() => {
    metric; period; kind; customFrom; customTo;
    if (!wrongRange) chart.reload();
  });
</script>

<div class="stack">
  <div class="fields panel">
    <label>
      {$t('overview.metric')}
      <select bind:value={metric}>{#each Object.keys(METRICS) as name}<option value={name}>{$t(`metric.${name}`)}</option>{/each}</select>
    </label>
    <label>
      {$t('chart.period')}
      <select bind:value={period} onchange={choosePeriod}>
        {#each [...Object.keys(PERIODS), 'custom'] as name}<option value={name}>{$t(`period.${name}`)}</option>{/each}
      </select>
    </label>
    <label>
      {$t('chart.data')}
      <select bind:value={kind}>{#each ['raw', 'hour', 'day'] as name}<option value={name}>{$t(`kind.${name}`)}</option>{/each}</select>
    </label>
    {#if period === 'custom'}
      <label>{$t('common.from')}<input type="datetime-local" bind:value={customFrom} /></label>
      <label>{$t('common.to')}<input type="datetime-local" bind:value={customTo} /></label>
    {/if}
  </div>

  {#if wrongRange}
    <p class="error-text" role="alert">{$t('chart.wrongRange')}</p>
  {:else}
    <Loaded loader={chart}>
      {#snippet children(data)}
        {#if data.points.length === 0}
          <p class="panel muted">{$t('chart.empty')}</p>
        {:else}
          <section class="panel">
            <MeasurementChart {...data} {limits} {title} digits={spec.digits} />
            {#if data.rows.length === RAW_LIMIT}<p class="note">{$t('chart.truncated', { count: RAW_LIMIT })}</p>{/if}
            {#if data.marks.length}
              <h3>{$t('chart.maintenance')}</h3>
              <ol>
                {#each data.marks as mark (mark.id)}
                  <li>{$t(`maintenanceType.${mark.type}`)}, {formatDateTime(mark.performed_at, $locale, $timezone)}</li>
                {/each}
              </ol>
            {/if}
          </section>
          <details class="panel">
            <summary>{$t('chart.table')}</summary>
            <div class="table-wrap">
              <table>
                <thead><tr><th>{$t('common.time')}</th><th class="number">{title}</th><th>{$t(data.kind === 'raw' ? 'overview.quality' : 'chart.range')}</th></tr></thead>
                <tbody>
                  <!-- Найновіші зверху; довша таблиця сповільнила б сторінку -->
                  {#each data.rows.slice(-200).reverse() as row}
                    <tr>
                      <td>{formatDateTime(row.measured_at ?? row.bucket_start, $locale, $timezone)}</td>
                      <td class="number">{formatNumber(row.value ?? row.avg_value, $locale, spec.digits)}</td>
                      <td>
                        {#if data.kind === 'raw'}{$t(`quality.${row.quality}`)}
                        {:else}{formatNumber(row.min_value, $locale, spec.digits)}–{formatNumber(row.max_value, $locale, spec.digits)}{/if}
                      </td>
                    </tr>
                  {/each}
                </tbody>
              </table>
            </div>
          </details>
        {/if}
      {/snippet}
    </Loaded>
  {/if}
</div>

<style>
  ol { margin: 0; padding-inline-start: 1.5rem; }
  h3 { margin-block-start: 1rem; }
  summary { cursor: pointer; font-weight: 600; }
</style>
