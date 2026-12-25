<script>
  import AquariumForm from '../../components/AquariumForm.svelte';
  import Badge from '../../components/Badge.svelte';
  import QrLabel from '../../components/QrLabel.svelte';
  import ReadingValue from '../../components/ReadingValue.svelte';
  import { locale, t, timezone } from '../../i18n/index.js';
  import { api } from '../../lib/api.js';
  import { formatAgo, formatDate, formatDateTime, formatNumber } from '../../lib/format.js';
  import { navigate } from '../../lib/router.js';
  import { METRICS, QUALITY } from '../../lib/state.js';
  import { attempt, confirm } from '../../lib/ui.js';

  let { card, details, onchange } = $props();
  let editing = $state(false);
  let showQr = $state(false);

  const leak = $derived(card.readings.leak);

  async function uploadPhoto(event) {
    const file = event.target.files[0];
    event.target.value = '';
    if (file && (await attempt(() => api.upload(`/aquariums/${card.id}/photo`, { file }), $t('common.saved')))) onchange();
  }

  async function remove() {
    const agreed = await confirm({
      title: $t('aquarium.delete'), text: $t('aquarium.deleteText'), action: $t('common.delete'), typed: card.name,
    });
    if (agreed && (await attempt(() => api.del(`/aquariums/${card.id}`), $t('common.deleted')))) navigate('/');
  }
</script>

<div class="columns">
  <section class="panel">
    <h2>{$t('overview.readings')}</h2>
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>{$t('overview.metric')}</th>
            <th class="number">{$t('overview.value')}</th>
            <th class="number wide-only">{$t('overview.raw')}</th>
            <th class="number">{$t('overview.limits')}</th>
            <th>{$t('overview.quality')}</th>
          </tr>
        </thead>
        <tbody>
          {#each Object.entries(METRICS) as [metric, spec]}
            {@const reading = card.readings[metric]}
            <tr>
              <td>{$t(`metric.${metric}`)}</td>
              <td class="number"><ReadingValue {metric} {reading} limits={card.limits} /></td>
              <td class="number wide-only">{formatNumber(reading?.raw_value, $locale, 2)}</td>
              <td class="number">
                {#if card.limits}
                  {formatNumber(card.limits[spec.min], $locale, spec.digits)}–{formatNumber(card.limits[spec.max], $locale, spec.digits)}
                {:else}—{/if}
              </td>
              <td>{#if reading}<Badge spec={QUALITY[reading.quality]} text={$t(`quality.${reading.quality}`)} />{:else}—{/if}</td>
            </tr>
          {/each}
          <tr>
            <td>{$t('metric.leak')}</td>
            <td colspan="4">{leak ? $t(leak.value ? 'leak.yes' : 'leak.no') : '—'}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <p class="note time">
      {#if card.readings.temperature}
        {$t('overview.measuredAt', { time: formatDateTime(card.readings.temperature.measured_at, $locale, $timezone) })}
        ({formatAgo(card.readings.temperature.measured_at, $locale)})
      {:else}{$t('overview.noReadings')}{/if}
    </p>
  </section>

  <section class="panel stack">
    {#if card.photo_path}<img src={`/media/${card.photo_path}`} alt={card.name} />{/if}
    <dl>
      <dt>{$t('aquarium.water')}</dt><dd>{$t(`water.${card.water_type}`)}</dd>
      <dt>{$t('aquarium.volume')}</dt><dd>{formatNumber(card.volume_l, $locale, 0)}</dd>
      <dt>{$t('aquarium.profile')}</dt><dd>{details.profile?.name ?? $t('aquarium.noProfile')}</dd>
      <dt>{$t('aquarium.created')}</dt><dd>{formatDate(card.created_at, $locale, $timezone)}</dd>
    </dl>
    <div class="row">
      <button class="primary" onclick={() => (editing = true)}>{$t('aquarium.edit')}</button>
      <button onclick={() => (showQr = true)}>{$t('qr.show')}</button>
      <label class="button file">
        {$t('aquarium.photo')}<input type="file" accept="image/jpeg,image/png" onchange={uploadPhoto} />
      </label>
      <button class="danger" onclick={remove}>{$t('common.delete')}</button>
    </div>
  </section>
</div>

{#if editing}<AquariumForm aquarium={details} onclose={() => (editing = false)} onsaved={onchange} />{/if}
{#if showQr}<QrLabel name={card.name} qrToken={card.qr_token} onclose={() => (showQr = false)} />{/if}

<style>
  img { max-height: 18rem; object-fit: cover; border-radius: 8px; width: 100%; }
  dl { display: grid; grid-template-columns: auto 1fr; gap: 0.4rem 1rem; margin: 0; }
  dt { color: var(--muted); }
  dd { margin: 0; overflow-wrap: anywhere; }
  .time { margin-block: 0.75rem 0; }
  .file { color: var(--text); font-size: 1rem; }
  .file input { position: absolute; width: 1px; min-height: 0; height: 1px; opacity: 0; }
  .file:focus-within { outline: 3px solid #5cc4ba; }
</style>
