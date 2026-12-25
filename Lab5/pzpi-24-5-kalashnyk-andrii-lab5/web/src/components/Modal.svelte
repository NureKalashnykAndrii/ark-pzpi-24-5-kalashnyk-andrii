<script>
  // Вікно на основі вбудованого <dialog>: фокус і клавішу Esc обробляє браузер.
  import { onMount } from 'svelte';

  import { t } from '../i18n/index.js';

  let { title, onclose, children } = $props();
  let dialog;

  onMount(() => dialog.showModal());
</script>

<dialog bind:this={dialog} {onclose} aria-label={title}>
  <header>
    <h2>{title}</h2>
    <button class="small" onclick={() => dialog.close()}>{$t('common.close')}</button>
  </header>
  {@render children()}
</dialog>

<style>
  dialog { width: min(34rem, calc(100vw - 1.5rem)); padding: 1.25rem; border: 1px solid var(--line); border-radius: var(--radius); color: var(--text); }
  dialog::backdrop { background: rgb(16 38 42 / 45%); }
  header { display: flex; align-items: start; justify-content: space-between; gap: 1rem; margin-block-end: 1rem; }
  h2 { margin: 0; }
</style>
