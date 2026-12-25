<script>
  // Калібрування датчиків за однією або двома точками, історія і нагадування.
  import { locale, t, timezone } from '../i18n/index.js';
  import { api } from '../lib/api.js';
  import { formatAgo, formatDate, formatDateTime, formatNumber } from '../lib/format.js';
  import { createLoader, every } from '../lib/loader.js';
  import { METRICS } from '../lib/state.js';
  import { attempt, confirm } from '../lib/ui.js';
  import Badge from './Badge.svelte';
  import Loaded from './Loaded.svelte';

  let { deviceId } = $props();
  const empty = () => ({ metric: 'ph', points: 2, ref1: 7, raw1: null, ref2: 4, raw2: null });
  let form = $state(empty());
  let busy = $state(false);

  const latest = createLoader(() => api.get(`/devices/${deviceId}/latest`));
  const history = createLoader(async () => {
    const [items, due] = await Promise.all([api.all(`/devices/${deviceId}/calibrations`), api.get('/calibrations/due')]);
    return { items, due: due.filter((d) => d.device_id === deviceId) };
  });
  latest.reload();
  history.reload();
  every(5000, latest.refresh);

  const reading = $derived($latest.data?.find((r) => r.metric === form.metric));
  const raw = $derived(reading?.raw_value ?? null);

  function chooseMetric() {
    // Для температури звично вистачає однієї точки, для pH потрібні два розчини
    Object.assign(form, form.metric === 'ph' ? { ...empty() } : { points: 1, ref1: 25, raw1: null, ref2: 35, raw2: null });
  }

  async function save(event) {
    event.preventDefault();
    busy = true;
    const body = { metric: form.metric, ref1: form.ref1, raw1: form.raw1 };
    if (form.points === 2) Object.assign(body, { ref2: form.ref2, raw2: form.raw2 });
    if (await attempt(() => api.post(`/devices/${deviceId}/calibrations`, body), $t('common.saved'))) {
      form.raw1 = form.raw2 = null;
      history.refresh();
    }
    busy = false;
  }

  async function remove(item) {
    const agreed = await confirm({ title: $t('calibration.delete'), text: $t('calibration.deleteText'), action: $t('common.delete') });
    if (agreed && (await attempt(() => api.del(`/calibrations/${item.id}`), $t('common.deleted')))) history.refresh();
  }
</script>

<div class="columns">
  <section class="panel">
    <h2>{$t('calibration.title')}</h2>
    <form onsubmit={save}>
      <div class="fields">
        <label>
          {$t('overview.metric')}
          <select bind:value={form.metric} onchange={chooseMetric}>
            {#each ['ph', 'temperature'] as metric}<option value={metric}>{$t(`metric.${metric}`)}</option>{/each}
          </select>
        </label>
        <label>
          {$t('calibration.points')}
          <select bind:value={form.points}><option value={1}>1</option><option value={2}>2</option></select>
        </label>
      </div>
      <p class="live">
        {$t('calibration.now')} <strong>{formatNumber(raw, $locale, 3)}</strong>
        {#if reading}<span class="note">({formatAgo(reading.measured_at, $locale)})</span>{/if}
      </p>
      {#each form.points === 2 ? [1, 2] : [1] as n}
        <div class="point">
          <label>{$t('calibration.ref', { n })}<input type="number" step="0.001" min="-99" max="999" bind:value={form[`ref${n}`]} required /></label>
          <label>{$t('calibration.raw', { n })}<input type="number" step="0.001" min="-99999" max="99999" bind:value={form[`raw${n}`]} required /></label>
          <button type="button" class="small" disabled={raw === null} onclick={() => (form[`raw${n}`] = raw)}>{$t('calibration.take')}</button>
        </div>
      {/each}
      <p class="note">{$t('calibration.hint')}</p>
      <div><button class="primary" disabled={busy}>{$t('common.save')}</button></div>
    </form>
  </section>

  <section class="panel">
    <h2>{$t('calibration.history')}</h2>
    <Loaded loader={history}>
      {#snippet children({ items, due })}
        {#each due as item}
          <p class="row">
            <Badge
              spec={item.overdue ? { tone: 'warning', icon: 'warning' } : { tone: 'success', icon: 'check' }}
              text={$t(item.overdue ? 'calibration.overdue' : 'calibration.ok')}
            />
            {$t(`metric.${item.metric}`)}: {item.next_due_at ? $t('calibration.next', { date: formatDate(item.next_due_at, $locale, $timezone) }) : $t('calibration.never')}
          </p>
        {/each}
        {#if items.length}
          <div class="table-wrap">
            <table>
              <thead><tr><th>{$t('common.time')}</th><th>{$t('overview.metric')}</th><th class="number">{$t('calibration.slope')}</th><th class="number">{$t('calibration.offset')}</th><th></th></tr></thead>
              <tbody>
                {#each items as item (item.id)}
                  <tr>
                    <td class="nowrap">{formatDateTime(item.performed_at, $locale, $timezone)}</td>
                    <td>{$t(`metric.${item.metric}`)}{METRICS[item.metric].unit && `, ${METRICS[item.metric].unit}`}</td>
                    <td class="number">{formatNumber(item.slope, $locale, 4)}</td>
                    <td class="number">{formatNumber(item.offset, $locale, 3)}</td>
                    <td><button class="small danger" onclick={() => remove(item)}>{$t('common.delete')}</button></td>
                  </tr>
                {/each}
              </tbody>
            </table>
          </div>
        {/if}
      {/snippet}
    </Loaded>
  </section>
</div>

<style>
  .point { display: grid; grid-template-columns: 1fr 1fr auto; align-items: end; gap: 0.6rem; }
  .point button { min-height: 2.5rem; }
  .live { margin: 0; padding: 0.7rem 0.9rem; border-radius: 8px; background: var(--accent-soft); }
  .live strong { font-size: 1.2rem; }
  @media (max-width: 480px) { .point { grid-template-columns: 1fr 1fr; } }
</style>
