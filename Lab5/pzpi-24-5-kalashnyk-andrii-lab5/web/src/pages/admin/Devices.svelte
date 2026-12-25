<script>
  import DataTable from '../../components/DataTable.svelte';
  import KeyDialog from '../../components/KeyDialog.svelte';
  import Loaded from '../../components/Loaded.svelte';
  import { locale, t } from '../../i18n/index.js';
  import { api } from '../../lib/api.js';
  import { formatAgo } from '../../lib/format.js';
  import { createLoader, every } from '../../lib/loader.js';
  import { attempt, confirm } from '../../lib/ui.js';

  let apiKey = $state(null);
  const devices = createLoader(() => api.all('/admin/devices'));
  devices.reload();
  every(15000, devices.refresh);

  async function revoke(item) {
    if (!(await confirm({ title: item.name, text: $t('adminDevices.revokeText'), action: $t('adminDevices.revoke') }))) return;
    await attempt(() => api.post(`/admin/devices/${item.id}/revoke`), $t('common.saved'));
    devices.refresh();
  }

  async function rotate(item) {
    if (!(await confirm({ title: item.name, text: $t('adminDevices.rotateText'), action: $t('adminDevices.rotate') }))) return;
    await attempt(async () => (apiKey = (await api.post(`/admin/devices/${item.id}/rotate-key`)).api_key));
    devices.refresh();
  }

  const stateKey = (item) => (!item.is_active ? 'adminDevices.revoked' : item.online ? 'device.online' : 'device.offline');
</script>

<Loaded loader={devices} empty={$t('common.nothing')}>
  {#snippet children(items)}
    <DataTable
      columns={[
        { title: $t('common.name') }, { title: $t('adminDevices.aquarium') }, { title: $t('adminDevices.owner') }, { title: $t('adminDevices.state') },
        { title: $t('adminDevices.seen') }, { title: $t('adminDevices.firmware') }, { title: $t('device.interval'), number: true }, { title: '' },
      ]}
      rows={items}
    >
      {#snippet row(item)}
        <td>{item.name}</td>
        <td>{item.aquarium_name}</td>
        <td>{item.owner_email}</td>
        <td>{$t(stateKey(item))}</td>
        <td>{formatAgo(item.last_seen_at, $locale)}</td>
        <td>{item.firmware_version ?? '—'}</td>
        <td class="number">{item.interval_s}</td>
        <td>
          <div class="row">
            <button class="small" onclick={() => rotate(item)}>{$t('adminDevices.rotate')}</button>
            {#if item.is_active}<button class="small danger" onclick={() => revoke(item)}>{$t('adminDevices.revoke')}</button>{/if}
          </div>
        </td>
      {/snippet}
    </DataTable>
  {/snippet}
</Loaded>

{#if apiKey}<KeyDialog {apiKey} onclose={() => (apiKey = null)} />{/if}
