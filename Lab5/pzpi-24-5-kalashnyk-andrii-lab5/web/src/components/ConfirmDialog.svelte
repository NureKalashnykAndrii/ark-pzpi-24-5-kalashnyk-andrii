<script>
  import { t } from '../i18n/index.js';
  import { confirmation } from '../lib/ui.js';
  import Modal from './Modal.svelte';

  let typed = $state('');

  function answer(value) {
    $confirmation?.resolve(value);
    confirmation.set(null);
    typed = '';
  }

  function submit(event) {
    event.preventDefault();
    answer(true);
  }
</script>

{#if $confirmation}
  <Modal title={$confirmation.title} onclose={() => answer(false)}>
    <form onsubmit={submit}>
      <p>{$confirmation.text}</p>
      {#if $confirmation.typed}
        <label>
          {$t('confirm.type', { value: $confirmation.typed })}
          <input bind:value={typed} autocomplete="off" spellcheck="false" />
        </label>
      {/if}
      <div class="row">
        <button class="danger" disabled={$confirmation.typed !== null && typed !== $confirmation.typed}>{$confirmation.action}</button>
        <button type="button" onclick={() => answer(false)}>{$t('common.cancel')}</button>
      </div>
    </form>
  </Modal>
{/if}
