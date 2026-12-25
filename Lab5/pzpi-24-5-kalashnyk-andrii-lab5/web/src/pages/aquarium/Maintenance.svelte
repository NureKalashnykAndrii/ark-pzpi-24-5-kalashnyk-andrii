<script>
  import Loaded from '../../components/Loaded.svelte';
  import MaintenanceForm from '../../components/MaintenanceForm.svelte';
  import MaintenanceRecord from '../../components/MaintenanceRecord.svelte';
  import { t } from '../../i18n/index.js';
  import { api } from '../../lib/api.js';
  import { createLoader } from '../../lib/loader.js';

  let { id } = $props();
  let editing = $state(null); // {} - новий запис, запис - редагування

  const records = createLoader(() => api.all(`/aquariums/${id}/maintenance`));
  records.reload();
</script>

<div class="stack">
  <div><button class="primary" onclick={() => (editing = {})}>{$t('maintenance.add')}</button></div>
  <Loaded loader={records} empty={$t('maintenance.empty')}>
    {#snippet children(items)}
      {#each items as record (record.id)}
        <MaintenanceRecord {record} onedit={() => (editing = record)} onchange={records.refresh} />
      {/each}
    {/snippet}
  </Loaded>
</div>

{#if editing}
  <MaintenanceForm aquariumId={id} record={editing} onclose={() => (editing = null)} onsaved={records.refresh} />
{/if}
