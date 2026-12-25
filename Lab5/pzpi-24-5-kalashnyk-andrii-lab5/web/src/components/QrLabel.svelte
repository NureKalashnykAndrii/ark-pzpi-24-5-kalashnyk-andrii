<script>
  // Етикетка на акваріум: мобільний застосунок сканує код і відкриває картку.
  import QRCode from 'qrcode';

  import { t } from '../i18n/index.js';
  import Modal from './Modal.svelte';

  let { name, qrToken, onclose } = $props();
</script>

<Modal title={$t('qr.title')} {onclose}>
  <div class="print-area">
    {#await QRCode.toDataURL(`aquastar:${qrToken}`, { width: 480, margin: 2 }) then src}
      <img {src} alt={$t('qr.alt', { name })} width="240" height="240" />
    {/await}
    <strong>{name}</strong>
  </div>
  <p class="note">{$t('qr.hint')}</p>
  <button class="primary" onclick={() => window.print()}>{$t('qr.print')}</button>
</Modal>

<style>
  .print-area { display: grid; justify-items: center; align-content: start; gap: 0.25rem; padding: 1rem; font-size: 1.1rem; }
</style>
