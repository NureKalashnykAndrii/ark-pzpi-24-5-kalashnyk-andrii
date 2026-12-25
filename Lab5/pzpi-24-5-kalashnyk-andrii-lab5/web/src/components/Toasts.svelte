<script>
  import { toasts } from '../lib/ui.js';
  import Icon from './Icon.svelte';
</script>

<div class="toasts" aria-live="polite">
  {#each $toasts as toast (toast.id)}
    <div class="toast {toast.tone}"><Icon name={toast.tone === 'danger' ? 'warning' : 'check'} />{toast.text}</div>
  {/each}
</div>

<style>
  .toasts { position: fixed; inset-block-end: 1rem; inset-inline: 1rem; display: grid; gap: 0.5rem; justify-items: center; pointer-events: none; z-index: 10; }
  .toast { display: flex; align-items: center; gap: 0.5rem; max-width: 36rem; padding: 0.7rem 1rem; border-radius: 8px; background: var(--success); color: #fff; box-shadow: 0 4px 14px rgb(0 0 0 / 20%); }
  .toast.danger { background: var(--danger); }
</style>
