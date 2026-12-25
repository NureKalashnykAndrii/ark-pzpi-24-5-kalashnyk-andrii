<script>
  import DataTable from '../../components/DataTable.svelte';
  import Loaded from '../../components/Loaded.svelte';
  import { locale, t, timezone } from '../../i18n/index.js';
  import { api } from '../../lib/api.js';
  import { formatDate } from '../../lib/format.js';
  import { createLoader } from '../../lib/loader.js';
  import { user } from '../../lib/session.js';
  import { attempt, confirm } from '../../lib/ui.js';

  let filter = $state({ q: '', role: '', is_active: '' });
  const users = createLoader(() => api.all('/admin/users', filter));
  users.reload();

  function search(event) {
    event?.preventDefault();
    users.reload();
  }

  async function change(item, changes, question) {
    if (question && !(await confirm({ title: item.email, text: question, action: $t('common.continue') }))) return;
    await attempt(() => api.patch(`/admin/users/${item.id}`, changes), $t('common.saved'));
    users.refresh();
  }
</script>

<form class="fields panel" onsubmit={search}>
  <label>{$t('users.search')}<input type="search" bind:value={filter.q} /></label>
  <label>
    {$t('users.role')}
    <select bind:value={filter.role} onchange={() => search()}>
      <option value="">{$t('common.any')}</option><option value="user">{$t('role.user')}</option><option value="admin">{$t('role.admin')}</option>
    </select>
  </label>
  <label>
    {$t('users.access')}
    <select bind:value={filter.is_active} onchange={() => search()}>
      <option value="">{$t('common.any')}</option><option value="true">{$t('users.active')}</option><option value="false">{$t('users.blocked')}</option>
    </select>
  </label>
  <button class="find">{$t('common.find')}</button>
</form>

<Loaded loader={users} empty={$t('common.nothing')}>
  {#snippet children(items)}
    <DataTable
      columns={[{ title: $t('user.email') }, { title: $t('user.name') }, { title: $t('users.role') }, { title: $t('users.access') }, { title: $t('users.since') }, { title: '' }]}
      rows={items}
    >
      {#snippet row(item)}
        {@const self = item.id === $user.id}
        <td>{item.email}</td>
        <td>{item.full_name}</td>
        <td>{$t(`role.${item.role}`)}</td>
        <td>{$t(item.is_active ? 'users.active' : 'users.blocked')}</td>
        <td class="nowrap">{formatDate(item.created_at, $locale, $timezone)}</td>
        <td>
          {#if !self}
            <div class="row">
              {#if item.role === 'admin'}
                <button class="small" onclick={() => change(item, { role: 'user' }, $t('users.demoteText'))}>{$t('users.demote')}</button>
              {:else}
                <button class="small" onclick={() => change(item, { role: 'admin' }, $t('users.promoteText'))}>{$t('users.promote')}</button>
              {/if}
              {#if item.is_active}
                <button class="small danger" onclick={() => change(item, { is_active: false }, $t('users.blockText'))}>{$t('users.block')}</button>
              {:else}
                <button class="small" onclick={() => change(item, { is_active: true })}>{$t('users.unblock')}</button>
              {/if}
            </div>
          {/if}
        </td>
      {/snippet}
    </DataTable>
  {/snippet}
</Loaded>

<style>
  form { margin-block-end: 1rem; }
  .find { align-self: end; }
</style>
