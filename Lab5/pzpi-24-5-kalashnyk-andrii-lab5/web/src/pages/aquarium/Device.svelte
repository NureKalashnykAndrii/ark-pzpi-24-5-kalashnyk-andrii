<script>
  // Вузол акваріума: створення, інтервал, ключ, калібрування.
  import Calibration from '../../components/Calibration.svelte';
  import KeyDialog from '../../components/KeyDialog.svelte';
  import { locale, t, timezone } from '../../i18n/index.js';
  import { api } from '../../lib/api.js';
  import { formatAgo, formatDateTime } from '../../lib/format.js';
  import { attempt, confirm } from '../../lib/ui.js';

  let { card, onchange } = $props();
  const device = $derived(card.device);
  let form = $state({ name: card.device?.name ?? 'ESP32', interval_s: card.device?.interval_s ?? 60 });
  let apiKey = $state(null);
  let busy = $state(false);

  async function save(event) {
    event.preventDefault();
    busy = true;
    await attempt(async () => {
      if (device) await api.put(`/devices/${device.id}`, form);
      else apiKey = (await api.post('/devices', { ...form, aquarium_id: card.id })).api_key;
      onchange();
    }, $t(device ? 'common.saved' : 'device.created'));
    busy = false;
  }

  async function remove() {
    const agreed = await confirm({ title: $t('device.delete'), text: $t('device.deleteText'), action: $t('common.delete') });
    if (agreed && (await attempt(() => api.del(`/devices/${device.id}`), $t('common.deleted')))) onchange();
  }
</script>

<div class="stack">
  <section class="panel">
    <h2>{$t(device ? 'device.title' : 'device.create')}</h2>
    {#if device}
      <p>
        {$t(device.online ? 'device.online' : 'device.offline')}.
        {device.last_seen_at
          ? $t('device.lastSeen', { time: formatDateTime(device.last_seen_at, $locale, $timezone), ago: formatAgo(device.last_seen_at, $locale) })
          : $t('card.neverSeen')}
      </p>
    {:else}
      <p class="muted">{$t('device.createText')}</p>
    {/if}
    <form onsubmit={save}>
      <div class="fields">
        <label>{$t('common.name')}<input bind:value={form.name} required maxlength="100" /></label>
        <label>{$t('device.interval')}<input type="number" bind:value={form.interval_s} required min="10" max="3600" step="1" /></label>
      </div>
      <div class="row">
        <button class="primary" disabled={busy}>{$t(device ? 'common.save' : 'device.create')}</button>
        {#if device}<button type="button" class="danger" onclick={remove}>{$t('device.delete')}</button>{/if}
      </div>
    </form>
  </section>
  {#if device}<Calibration deviceId={device.id} />{/if}
</div>

{#if apiKey}<KeyDialog {apiKey} onclose={() => (apiKey = null)} />{/if}
