<script>
  // Створення або зміна профілю меж і призначення його акваріумам.
  import { t } from '../i18n/index.js';
  import { api } from '../lib/api.js';
  import { attempt } from '../lib/ui.js';
  import Modal from './Modal.svelte';

  let { profile, aquariums, onclose, onsaved } = $props();
  const source = $state.snapshot(profile);
  let form = $state({
    name: source.name ?? '', temp_min: source.temp_min ?? 24, temp_max: source.temp_max ?? 27,
    ph_min: source.ph_min ?? 6.5, ph_max: source.ph_max ?? 7.5, level_min: source.level_min ?? 85, level_max: source.level_max ?? 100,
  });
  const before = $state.snapshot(aquariums).filter((a) => source.id && a.profile_id === source.id).map((a) => a.id);
  let assigned = $state([...before]);
  let busy = $state(false);

  const ROWS = [
    { metric: 'temperature', prefix: 'temp', unit: '°C', min: -99, max: 999, step: 0.1 },
    { metric: 'ph', prefix: 'ph', unit: '', min: 0, max: 14, step: 0.01 },
    { metric: 'level', prefix: 'level', unit: '%', min: 0, max: 100, step: 0.1 },
  ];
  const wrong = $derived(ROWS.filter((row) => form[`${row.prefix}_min`] >= form[`${row.prefix}_max`]));

  async function submit(event) {
    event.preventDefault();
    busy = true;
    const ok = await attempt(async () => {
      const saved = source.id ? await api.put(`/profiles/${source.id}`, form) : await api.post('/profiles', form);
      for (const { id } of aquariums) {
        const wanted = assigned.includes(id);
        if (wanted !== before.includes(id)) await api.put(`/aquariums/${id}`, { profile_id: wanted ? saved.id : null });
      }
    }, $t('common.saved'));
    busy = false;
    if (ok) {
      onsaved();
      onclose();
    }
  }
</script>

<Modal title={$t(source.id ? 'profile.edit' : 'profile.create')} {onclose}>
  <form onsubmit={submit}>
    <label>{$t('common.name')}<input bind:value={form.name} required maxlength="100" /></label>
    {#each ROWS as row}
      <fieldset>
        <legend>{$t(`metric.${row.metric}`)}{row.unit && `, ${row.unit}`}</legend>
        <label>{$t('common.from')}<input type="number" bind:value={form[`${row.prefix}_min`]} min={row.min} max={row.max} step={row.step} required /></label>
        <label>{$t('common.to')}<input type="number" bind:value={form[`${row.prefix}_max`]} min={row.min} max={row.max} step={row.step} required /></label>
      </fieldset>
    {/each}
    {#each wrong as row}
      <p class="error-text" role="alert">{$t('profile.wrongRange', { metric: $t(`metric.${row.metric}`) })}</p>
    {/each}
    {#if aquariums.length}
      <fieldset class="list">
        <legend>{$t('profile.assign')}</legend>
        {#each aquariums as aquarium (aquarium.id)}
          <label class="check"><input type="checkbox" value={aquarium.id} bind:group={assigned} />{aquarium.name}</label>
        {/each}
      </fieldset>
      <p class="note">{$t('profile.assignHint')}</p>
    {/if}
    <button class="primary" disabled={busy || wrong.length > 0}>{$t('common.save')}</button>
  </form>
</Modal>

<style>
  fieldset { display: grid; grid-template-columns: 1fr 1fr; gap: 0.6rem; margin: 0; padding: 0; border: 0; }
  .list { grid-template-columns: 1fr; }
  legend { padding: 0; margin-block-end: 0.25rem; font-weight: 600; }
</style>
