<script>
  import Loaded from '../../components/Loaded.svelte';
  import { locale, t, timezone } from '../../i18n/index.js';
  import { api } from '../../lib/api.js';
  import { formatDateTime, formatNumber } from '../../lib/format.js';
  import { createLoader, every } from '../../lib/loader.js';

  const stats = createLoader(() => api.get('/admin/stats'));
  stats.reload();
  every(15000, stats.refresh);

  const tiles = (s) => [
    ['stats.users', s.users_total, $t('stats.activeUsers', { count: s.users_active })],
    ['stats.aquariums', s.aquariums, ''],
    ['stats.devices', s.devices_total, $t('stats.online', { online: s.devices_online, offline: s.devices_offline })],
    ['stats.measurements', s.measurements_24h, $t('stats.last24h')],
    ['stats.events', Object.values(s.open_events).reduce((a, b) => a + b, 0),
      Object.entries(s.open_events).map(([type, count]) => `${$t(`eventType.${type}`)}: ${count}`).join('; ')],
    ['stats.llm', s.llm_calls_today, $t('stats.today')],
  ];
</script>

<Loaded loader={stats}>
  {#snippet children(data)}
    <div class="tiles">
      {#each tiles(data) as [title, value, note]}
        <div class="panel"><p class="muted">{$t(title)}</p><strong>{formatNumber(value, $locale, 0)}</strong><p class="note">{note}</p></div>
      {/each}
    </div>
    <p class="note">{$t('stats.serverTime', { time: formatDateTime(data.server_time, $locale, $timezone) })}</p>
  {/snippet}
</Loaded>

<style>
  .tiles { display: grid; gap: 1rem; grid-template-columns: repeat(auto-fit, minmax(min(100%, 15rem), 1fr)); margin-block-end: 1rem; }
  .tiles p { margin: 0; }
  strong { font-size: 1.9rem; line-height: 1.3; }
</style>
