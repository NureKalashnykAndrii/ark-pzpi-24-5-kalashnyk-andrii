<script>
  import { locale, t } from '../i18n/index.js';
  import { formatAgo, formatNumber } from '../lib/format.js';
  import { METRICS, STATES } from '../lib/state.js';
  import Badge from './Badge.svelte';
  import Icon from './Icon.svelte';
  import ReadingValue from './ReadingValue.svelte';

  let { card } = $props();
</script>

<a class="card" href={`/aquariums/${card.id}`}>
  {#if card.photo_path}
    <img src={`/media/${card.photo_path}`} alt="" loading="lazy" />
  {:else}
    <div class="no-photo"><Icon name="drop" size={40} /></div>
  {/if}
  <div class="body">
    <div class="title">
      <h2>{card.name}</h2>
      <Badge spec={STATES[card.state]} text={$t(`state.${card.state}`)} />
    </div>
    <p class="note">{$t(`water.${card.water_type}`)}, {formatNumber(card.volume_l, $locale, 0)} {$t('unit.liter')}</p>
    <dl>
      {#each Object.keys(METRICS) as metric}
        <div>
          <dt>{$t(`metric.${metric}`)}</dt>
          <dd><ReadingValue {metric} reading={card.readings[metric]} limits={card.limits} /></dd>
        </div>
      {/each}
    </dl>
    <p class="note foot">
      {#if !card.device}
        {$t('state.no_device')}
      {:else if card.device.online}
        {$t('card.online', { ago: formatAgo(card.device.last_seen_at, $locale) })}
      {:else if card.device.last_seen_at}
        {$t('card.offline', { ago: formatAgo(card.device.last_seen_at, $locale) })}
      {:else}
        {$t('card.neverSeen')}
      {/if}
      {#if card.open_events > 0}<br />{$t('card.openEvents', { count: card.open_events })}{/if}
    </p>
  </div>
</a>

<style>
  .card { display: flex; flex-direction: column; overflow: hidden; border: 1px solid var(--line); border-radius: var(--radius); background: var(--surface); color: inherit; text-decoration: none; }
  .card:hover { border-color: var(--accent); }
  img, .no-photo { width: 100%; height: 9rem; object-fit: cover; }
  .no-photo { display: grid; place-items: center; background: var(--accent-soft); color: var(--accent); }
  .body { display: flex; flex: 1; flex-direction: column; padding: 1rem; }
  .title { display: flex; flex-wrap: wrap; align-items: start; justify-content: space-between; gap: 0.5rem; }
  h2 { margin: 0; overflow-wrap: anywhere; }
  dl { display: grid; grid-template-columns: repeat(3, auto); gap: 0.5rem; margin: 0 0 0.75rem; }
  dt { font-size: 0.82rem; color: var(--muted); }
  dd { margin: 0; }
  .foot { margin-block: auto 0; }
</style>
