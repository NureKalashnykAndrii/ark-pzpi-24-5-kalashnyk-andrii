<script>
  import { t } from '../../i18n/index.js';
  import { api } from '../../lib/api.js';
  import { attempt } from '../../lib/ui.js';

  const TABLES = ['aquariums', 'limit_profiles', 'measurements', 'maintenance_records', 'system_settings'];
  let table = $state('measurements');
  let format = $state('csv');
  let busy = $state(false);

  async function submit(event) {
    event.preventDefault();
    busy = true;
    const day = new Date().toISOString().slice(0, 10);
    await attempt(() => api.download('/admin/export', `${table}-${day}.${format}`, { table, format }));
    busy = false;
  }
</script>

<form class="panel" onsubmit={submit}>
  <div class="fields">
    <label>{$t('export.table')}<select bind:value={table}>{#each TABLES as name}<option value={name}>{$t(`table.${name}`)}</option>{/each}</select></label>
    <label>{$t('export.format')}<select bind:value={format}><option value="csv">CSV</option><option value="json">JSON</option></select></label>
  </div>
  <div><button class="primary" disabled={busy}>{$t('common.download')}</button></div>
</form>
