<script>
  import DataTable from '../../components/DataTable.svelte';
  import Loaded from '../../components/Loaded.svelte';
  import { locale, t, timezone } from '../../i18n/index.js';
  import { api } from '../../lib/api.js';
  import { formatDateTime } from '../../lib/format.js';
  import { createLoader } from '../../lib/loader.js';
  import { attempt } from '../../lib/ui.js';

  let values = $state({});
  const settings = createLoader(async () => {
    const items = await api.get('/admin/settings');
    values = Object.fromEntries(items.map((s) => [s.key, s.value]));
    return items;
  });
  settings.reload();

  async function save(event, item) {
    event.preventDefault();
    if (await attempt(() => api.put(`/admin/settings/${item.key}`, { value: values[item.key] }), $t('common.saved'))) settings.refresh();
  }
</script>

<Loaded loader={settings}>
  {#snippet children(items)}
    <DataTable columns={[{ title: $t('parameters.name') }, { title: $t('parameters.value') }, { title: $t('parameters.range') }, { title: $t('parameters.changed') }]} rows={items}>
      {#snippet row(item)}
        <td>{$t(`parameter.${item.key}`)}</td>
        <td>
          <form onsubmit={(event) => save(event, item)}>
            <input type="number" aria-label={$t(`parameter.${item.key}`)} bind:value={values[item.key]} min={item.min} max={item.max} step="1" required />
            <button class="small" disabled={values[item.key] === item.value}>{$t('common.save')}</button>
          </form>
        </td>
        <td>{$t('parameters.rangeText', { min: item.min, max: item.max, default: item.default })}</td>
        <td class="note">{item.updated_by_email ? `${formatDateTime(item.updated_at, $locale, $timezone)}, ${item.updated_by_email}` : '—'}</td>
      {/snippet}
    </DataTable>
  {/snippet}
</Loaded>

<style>
  form { display: flex; align-items: center; gap: 0.5rem; }
  input { width: 7rem; }
</style>
