<script>
  import DataTable from '../../components/DataTable.svelte';
  import Loaded from '../../components/Loaded.svelte';
  import { locale, t, timezone } from '../../i18n/index.js';
  import { api } from '../../lib/api.js';
  import { formatDateTime, fromLocalInput } from '../../lib/format.js';
  import { createLoader } from '../../lib/loader.js';

  const PAGE = 50;
  const ACTIONS = ['auth.', 'user.', 'admin.', 'event.', 'settings.', 'backup.', 'job.', 'llm.', 'tls.', 'error'];
  let filter = $state({ action: '', from: '', to: '' });
  let page = $state(0);

  const entries = createLoader(() => api.get('/admin/audit-log', {
    action: filter.action,
    from: filter.from && fromLocalInput(filter.from, $timezone),
    to: filter.to && fromLocalInput(filter.to, $timezone),
    limit: PAGE, offset: page * PAGE,
  }));

  $effect(() => {
    filter.action; filter.from; filter.to; page;
    entries.reload();
  });
</script>

<div class="fields panel">
  <label>
    {$t('audit.action')}
    <select bind:value={filter.action} onchange={() => (page = 0)}>
      <option value="">{$t('common.any')}</option>
      {#each ACTIONS as action}<option value={action}>{$t(`auditGroup.${action.replace('.', '')}`)}</option>{/each}
    </select>
  </label>
  <label>{$t('common.from')}<input type="datetime-local" bind:value={filter.from} onchange={() => (page = 0)} /></label>
  <label>{$t('common.to')}<input type="datetime-local" bind:value={filter.to} onchange={() => (page = 0)} /></label>
</div>

<Loaded loader={entries}>
  {#snippet children(items)}
    {#if items.length === 0}<p class="muted">{$t('common.nothing')}</p>{:else}
      <DataTable columns={[{ title: $t('common.time') }, { title: $t('audit.action') }, { title: $t('audit.user') }, { title: $t('audit.details') }]} rows={items}>
        {#snippet row(item)}
          <td class="time">{formatDateTime(item.created_at, $locale, $timezone)}</td>
          <td><code>{item.action}</code></td>
          <td>{item.user_email ?? '—'}</td>
          <td class="details">{item.details ?? ''}</td>
        {/snippet}
      </DataTable>
    {/if}
    <div class="row">
      <button disabled={page === 0} onclick={() => (page -= 1)}>{$t('common.newer')}</button>
      <button disabled={items.length < PAGE} onclick={() => (page += 1)}>{$t('common.older')}</button>
    </div>
  {/snippet}
</Loaded>

<style>
  .fields { margin-block-end: 1rem; }
  .row { margin-block-start: 1rem; }
  .time { white-space: nowrap; }
  .details { min-width: 14rem; overflow-wrap: anywhere; }
</style>
