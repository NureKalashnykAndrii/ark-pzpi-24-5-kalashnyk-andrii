<script>
  // Запис журналу: фото, порівняння «до/після» і текстовий підсумок.
  import { locale, t, timezone } from '../i18n/index.js';
  import { api } from '../lib/api.js';
  import { formatDateTime, formatNumber } from '../lib/format.js';
  import { createLoader } from '../lib/loader.js';
  import { METRICS } from '../lib/state.js';
  import { attempt, confirm } from '../lib/ui.js';
  import Loaded from './Loaded.svelte';

  let { record, onedit, onchange } = $props();
  let open = $state(false);
  let busy = $state(false);
  const comparison = createLoader(() => api.get(`/maintenance/${record.id}/comparison`));

  function toggle() {
    open = !open;
    if (open) comparison.reload();
  }

  async function summarize() {
    busy = true;
    if (await attempt(() => api.post(`/maintenance/${record.id}/summary`), $t('common.saved'))) onchange();
    busy = false;
  }

  async function remove() {
    const agreed = await confirm({ title: $t('maintenance.delete'), text: $t('maintenance.deleteText'), action: $t('common.delete') });
    if (agreed && (await attempt(() => api.del(`/maintenance/${record.id}`), $t('common.deleted')))) onchange();
  }

  const average = (stats, digits) => (stats ? formatNumber(stats.avg, $locale, digits) : '—');
  const range = (stats, digits) => (stats ? `${formatNumber(stats.min, $locale, digits)}–${formatNumber(stats.max, $locale, digits)}` : '');
  const signed = (value, digits) => (value === null ? '—' : (value > 0 ? '+' : '') + formatNumber(value, $locale, digits));
</script>

<article class="panel">
  <div class="head">
    {#if record.photo_path}<a href={`/media/${record.photo_path}`} target="_blank"><img src={`/media/${record.photo_path}`} alt={$t('maintenance.photo')} /></a>{/if}
    <div class="main">
      <h2>{$t(`maintenanceType.${record.type}`)}</h2>
      <p class="note">{formatDateTime(record.performed_at, $locale, $timezone)}</p>
      {#if record.note}<p class="text">{record.note}</p>{/if}
    </div>
    <div class="row">
      <button class="small" onclick={toggle} aria-expanded={open}>{$t('comparison.title')}</button>
      <button class="small" onclick={onedit}>{$t('common.edit')}</button>
      <button class="small danger" onclick={remove}>{$t('common.delete')}</button>
    </div>
  </div>

  {#if record.llm_summary}
    <div class="summary"><h3>{$t('summary.title')}</h3><p class="text">{record.llm_summary}</p></div>
  {/if}

  {#if open}
    <Loaded loader={comparison}>
      {#snippet children(data)}
        <p class="note">{$t(data.complete ? 'comparison.window' : 'comparison.incomplete', { hours: data.window_hours })}</p>
        <div class="table-wrap">
          <table>
            <thead>
              <tr><th>{$t('overview.metric')}</th><th class="number">{$t('comparison.before')}</th><th class="number">{$t('comparison.after')}</th><th class="number">{$t('comparison.change')}</th></tr>
            </thead>
            <tbody>
              {#each Object.entries(METRICS) as [metric, spec]}
                {@const row = data.metrics[metric]}
                <tr>
                  <td>{$t(`metric.${metric}`)}{spec.unit && `, ${spec.unit}`}</td>
                  <td class="number"><strong>{average(row.before, 2)}</strong><br /><span class="note">{range(row.before, spec.digits)}</span></td>
                  <td class="number"><strong>{average(row.after, 2)}</strong><br /><span class="note">{range(row.after, spec.digits)}</span></td>
                  <td class="number">{signed(row.delta_avg, 2)}</td>
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
        {#if data.complete}
          <button class="small create" onclick={summarize} disabled={busy}>
            {$t(busy ? 'summary.wait' : record.llm_summary ? 'summary.again' : 'summary.create')}
          </button>
        {/if}
      {/snippet}
    </Loaded>
  {/if}
</article>

<style>
  .head { display: flex; flex-wrap: wrap; align-items: start; gap: 1rem; }
  .main { flex: 1 1 14rem; min-width: 0; }
  h2, .main p { margin-block-end: 0.25rem; }
  img { width: 7rem; height: 5.5rem; object-fit: cover; border-radius: 8px; }
  .text { white-space: pre-line; overflow-wrap: anywhere; }
  .summary { margin-block: 1rem 0.5rem; padding: 0.9rem 1rem; border-inline-start: 4px solid var(--accent); background: var(--accent-soft); }
  .summary p { margin: 0; }
  .create { margin-block-start: 0.75rem; }
</style>
