<script>
  // Події одного акваріума або всіх: підтвердження й усунення.
  import { locale, t, timezone } from '../i18n/index.js';
  import { api } from '../lib/api.js';
  import { formatDateTime, formatNumber } from '../lib/format.js';
  import { createLoader, every } from '../lib/loader.js';
  import { EVENT_ICONS, EVENT_STATUS, METRICS } from '../lib/state.js';
  import { attempt } from '../lib/ui.js';
  import Badge from './Badge.svelte';
  import Icon from './Icon.svelte';
  import Loaded from './Loaded.svelte';

  const PAGE = 50;
  let { path, showAquarium = false, onchange = () => {} } = $props();
  let status = $state('');
  let limit = $state(PAGE);

  const events = createLoader(() => api.get(path, { status, limit }));

  $effect(() => {
    status;
    limit;
    events.reload();
  });
  every(15000, events.refresh);

  async function act(event, action) {
    await attempt(() => api.post(`/events/${event.id}/${action}`), $t(`event.done.${action}`));
    events.refresh();
    onchange();
  }

  function describe(event) {
    if (event.type === 'leak') return $t('leak.yes');
    const spec = METRICS[event.metric];
    return `${$t(`metric.${event.metric}`)}: ${formatNumber(event.value, $locale, spec.digits)} ${spec.unit}`.trim();
  }
</script>

<div class="row filter">
  <label>
    {$t('event.filter')}
    <select bind:value={status}>
      <option value="">{$t('event.all')}</option>
      {#each Object.keys(EVENT_STATUS) as name}<option value={name}>{$t(`eventStatus.${name}`)}</option>{/each}
    </select>
  </label>
</div>

<Loaded loader={events} empty={$t('event.empty')}>
  {#snippet children(items)}
    <ul>
      {#each items as event (event.id)}
        <li class="panel">
          <Icon name={EVENT_ICONS[event.type]} size={24} />
          <div class="text">
            <strong>{$t(`eventType.${event.type}`)}</strong>
            {#if showAquarium}<a href={`/aquariums/${event.aquarium_id}/events`}>{event.aquarium_name}</a>{/if}
            <span>{describe(event)}</span>
            <span class="note">{formatDateTime(event.created_at, $locale, $timezone)}</span>
          </div>
          <Badge spec={EVENT_STATUS[event.status]} text={$t(`eventStatus.${event.status}`)} />
          {#if event.status !== 'resolved'}
            <div class="row">
              {#if event.status === 'active'}<button class="small" onclick={() => act(event, 'acknowledge')}>{$t('event.acknowledge')}</button>{/if}
              <button class="small" onclick={() => act(event, 'resolve')}>{$t('event.resolve')}</button>
            </div>
          {/if}
        </li>
      {/each}
    </ul>
    {#if items.length === limit && limit < 200}
      <button onclick={() => (limit += PAGE)}>{$t('common.more')}</button>
    {/if}
  {/snippet}
</Loaded>

<style>
  .filter label { min-width: 14rem; }
  .filter { margin-block-end: 1rem; }
  ul { display: grid; gap: 0.75rem; margin: 0 0 1rem; padding: 0; list-style: none; }
  li { display: flex; flex-wrap: wrap; align-items: center; gap: 0.75rem 1rem; }
  .text { display: flex; flex: 1 1 16rem; flex-wrap: wrap; align-items: baseline; gap: 0.15rem 0.75rem; }
</style>
