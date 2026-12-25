<script>
  // Новий запис обслуговування або зміна наявного.
  import { t, timezone } from '../i18n/index.js';
  import { api } from '../lib/api.js';
  import { fromLocalInput, toLocalInput } from '../lib/format.js';
  import { attempt } from '../lib/ui.js';
  import Modal from './Modal.svelte';

  let { aquariumId, record, onclose, onsaved } = $props();
  const source = $state.snapshot(record);
  let form = $state({
    type: source.type ?? 'water_change',
    performed_at: toLocalInput(source.performed_at ?? Date.now(), $timezone),
    note: source.note ?? '',
  });
  let files = $state();
  let busy = $state(false);

  async function submit(event) {
    event.preventDefault();
    busy = true;
    const body = { type: form.type, performed_at: fromLocalInput(form.performed_at, $timezone), note: form.note.trim() || null };
    let saved = null;
    const ok = await attempt(async () => {
      saved = source.id ? await api.put(`/maintenance/${source.id}`, body) : await api.post(`/aquariums/${aquariumId}/maintenance`, body);
      if (files?.[0]) await api.upload(`/maintenance/${saved.id}/photo`, { file: files[0] });
    }, $t('common.saved'));
    busy = false;
    // Запис міг зберегтися і без фото: тоді закриваємо форму, щоб не створити його вдруге
    if (saved) onsaved();
    if (ok || saved) onclose();
  }
</script>

<Modal title={$t(source.id ? 'maintenance.edit' : 'maintenance.add')} {onclose}>
  <form onsubmit={submit}>
    <div class="fields">
      <label>
        {$t('maintenance.type')}
        <select bind:value={form.type}>
          {#each ['water_change', 'filter_cleaning', 'other'] as type}<option value={type}>{$t(`maintenanceType.${type}`)}</option>{/each}
        </select>
      </label>
      <label>{$t('common.time')}<input type="datetime-local" bind:value={form.performed_at} required /></label>
    </div>
    <label>{$t('maintenance.note')}<textarea bind:value={form.note} maxlength="2000"></textarea></label>
    <label>{$t('maintenance.photo')}<input type="file" accept="image/jpeg,image/png" bind:files /></label>
    <button class="primary" disabled={busy}>{$t('common.save')}</button>
  </form>
</Modal>
