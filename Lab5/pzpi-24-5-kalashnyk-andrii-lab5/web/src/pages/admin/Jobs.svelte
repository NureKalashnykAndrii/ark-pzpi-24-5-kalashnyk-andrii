<script>
  import DataTable from '../../components/DataTable.svelte';
  import { t } from '../../i18n/index.js';
  import { api } from '../../lib/api.js';
  import { attempt } from '../../lib/ui.js';

  const JOBS = ['notify', 'rollup', 'llm', 'retention', 'backup'];
  let running = $state(null);
  let results = $state({});

  async function run(job) {
    running = job;
    await attempt(async () => (results[job] = JSON.stringify((await api.post(`/admin/jobs/${job}/run`)).result)), $t('jobs.done'));
    running = null;
  }
</script>

<p class="muted">{$t('jobs.text')}</p>
<DataTable columns={[{ title: $t('jobs.name') }, { title: $t('jobs.result') }, { title: '' }]} rows={JOBS}>
  {#snippet row(job)}
    <td>{$t(`job.${job}`)}</td>
    <td class="result">{results[job] ?? '—'}</td>
    <td><button class="small" disabled={running !== null} onclick={() => run(job)}>{$t(running === job ? 'jobs.running' : 'jobs.run')}</button></td>
  {/snippet}
</DataTable>

<style>
  .result { overflow-wrap: anywhere; }
</style>
