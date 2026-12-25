<script>
  import DataTable from '../../components/DataTable.svelte';
  import Loaded from '../../components/Loaded.svelte';
  import { locale, t, timezone } from '../../i18n/index.js';
  import { api } from '../../lib/api.js';
  import { formatBytes, formatDateTime } from '../../lib/format.js';
  import { createLoader } from '../../lib/loader.js';
  import { logout } from '../../lib/session.js';
  import { attempt, confirm } from '../../lib/ui.js';

  let busy = $state(false);
  const backups = createLoader(() => api.get('/admin/backups'));
  backups.reload();

  async function act(action, text) {
    busy = true;
    const ok = await attempt(action, text);
    busy = false;
    if (ok) backups.refresh();
    return ok;
  }

  function upload(event) {
    const file = event.target.files[0];
    event.target.value = '';
    if (file) act(() => api.upload('/admin/backups/upload', { file }), $t('backups.uploaded'));
  }

  async function restore(item) {
    const agreed = await confirm({ title: $t('backups.restore'), text: $t('backups.restoreText'), action: $t('backups.restore'), typed: item.name });
    // Токен міг належати користувачу, якого в копії немає, тому після відновлення входимо знову
    if (agreed && (await act(() => api.post(`/admin/backups/${item.name}/restore`), $t('backups.restored')))) logout();
  }

  async function remove(item) {
    const agreed = await confirm({ title: $t('backups.delete'), text: item.name, action: $t('common.delete') });
    if (agreed) act(() => api.del(`/admin/backups/${item.name}`), $t('common.deleted'));
  }
</script>

<div class="row actions">
  <button class="primary" disabled={busy} onclick={() => act(() => api.post('/admin/backups'), $t('backups.created'))}>{$t('backups.create')}</button>
  <label>{$t('backups.import')}<input type="file" accept=".gz" disabled={busy} onchange={upload} /></label>
</div>
<p class="note">{$t('backups.note')}</p>

<Loaded loader={backups} empty={$t('backups.empty')}>
  {#snippet children(items)}
    <DataTable columns={[{ title: $t('backups.file') }, { title: $t('common.time') }, { title: $t('backups.size'), number: true }, { title: '' }]} rows={items}>
      {#snippet row(item)}
        <td>{item.name}</td>
        <td class="nowrap">{formatDateTime(item.modified_at, $locale, $timezone)}</td>
        <td class="number">{formatBytes(item.size_bytes, $locale)}</td>
        <td>
          <div class="row">
            <button class="small" onclick={() => attempt(() => api.download(`/admin/backups/${item.name}`, item.name))}>{$t('common.download')}</button>
            <button class="small danger" disabled={busy} onclick={() => restore(item)}>{$t('backups.restore')}</button>
            <button class="small danger" disabled={busy} onclick={() => remove(item)}>{$t('common.delete')}</button>
          </div>
        </td>
      {/snippet}
    </DataTable>
  {/snippet}
</Loaded>

<style>
  .actions { align-items: end; margin-block-end: 1rem; }
</style>
