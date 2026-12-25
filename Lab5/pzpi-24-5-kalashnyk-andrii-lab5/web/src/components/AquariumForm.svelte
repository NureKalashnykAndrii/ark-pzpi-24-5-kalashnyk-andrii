<script>
  // Створення (без aquarium) або редагування акваріума.
  import { onMount } from 'svelte';

  import { locale, t } from '../i18n/index.js';
  import { api } from '../lib/api.js';
  import { sortByName } from '../lib/format.js';
  import { attempt } from '../lib/ui.js';
  import Modal from './Modal.svelte';

  let { aquarium = null, onclose, onsaved } = $props();
  // Копія полів: зміни не мають потрапити на сторінку до збереження
  const source = $state.snapshot(aquarium);
  let form = $state({
    name: source?.name ?? '',
    volume_l: source?.volume_l ?? 100,
    water_type: source?.water_type ?? 'fresh',
    profile_id: source?.profile_id ?? null,
  });
  let profiles = $state([]);
  let busy = $state(false);

  onMount(() => attempt(async () => (profiles = sortByName(await api.all('/profiles'), $locale))));

  async function submit(event) {
    event.preventDefault();
    busy = true;
    const saved = await attempt(async () => {
      const result = aquarium ? await api.put(`/aquariums/${aquarium.id}`, form) : await api.post('/aquariums', form);
      onsaved(result);
    }, $t('common.saved'));
    busy = false;
    if (saved) onclose();
  }
</script>

<Modal title={aquarium ? $t('aquarium.edit') : $t('aquarium.create')} {onclose}>
  <form onsubmit={submit}>
    <label>{$t('common.name')}<input bind:value={form.name} required maxlength="100" /></label>
    <div class="fields">
      <label>{$t('aquarium.volume')}<input type="number" bind:value={form.volume_l} required min="0.1" max="999999" step="0.1" /></label>
      <label>
        {$t('aquarium.water')}
        <select bind:value={form.water_type}>
          <option value="fresh">{$t('water.fresh')}</option>
          <option value="marine">{$t('water.marine')}</option>
        </select>
      </label>
    </div>
    <label>
      {$t('aquarium.profile')}
      <select bind:value={form.profile_id}>
        <option value={null}>{$t('aquarium.noProfile')}</option>
        {#each profiles as profile (profile.id)}<option value={profile.id}>{profile.name}</option>{/each}
      </select>
    </label>
    <button class="primary" disabled={busy}>{$t('common.save')}</button>
  </form>
</Modal>
