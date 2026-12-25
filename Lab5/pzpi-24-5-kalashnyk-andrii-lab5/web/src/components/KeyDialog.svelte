<script>
  // Ключ вузла: сервер показує його лише один раз.
  import { t } from '../i18n/index.js';
  import { notify } from '../lib/ui.js';
  import Modal from './Modal.svelte';

  let { apiKey, onclose } = $props();
  let element;

  async function copy() {
    if (navigator.clipboard) {
      await navigator.clipboard.writeText(apiKey);
    } else {
      // За адресою http:// (не localhost) браузер не дає доступу до clipboard
      getSelection().selectAllChildren(element);
      document.execCommand('copy');
    }
    notify($t('device.copied'));
  }
</script>

<Modal title={$t('device.keyTitle')} {onclose}>
  <p>{$t('device.keyText')}</p>
  <p><code class="key" bind:this={element}>{apiKey}</code></p>
  <button class="primary" onclick={copy}>{$t('device.copy')}</button>
</Modal>
