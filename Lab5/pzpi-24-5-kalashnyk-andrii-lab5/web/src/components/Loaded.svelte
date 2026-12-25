<script>
  // Показує стан завантаження даних: очікування, помилка, порожньо або вміст.
  import { t, translateError } from '../i18n/index.js';

  let { loader, empty = '', children } = $props();
  const isEmpty = $derived(empty && Array.isArray($loader.data) && $loader.data.length === 0);
</script>

{#if $loader.loading}
  <p class="muted" role="status">{$t('common.loading')}</p>
{:else}
  {#if $loader.error}
    <div class="failure" role="alert">
      <span>{translateError($loader.error)}</span>
      <button class="small" onclick={() => ($loader.data ? loader.refresh() : loader.reload())}>{$t('common.retry')}</button>
    </div>
  {/if}
  {#if isEmpty}
    <p class="empty muted">{empty}</p>
  {:else if $loader.data !== null}
    {@render children?.($loader.data)}
  {/if}
{/if}

<style>
  .failure {
    display: flex; flex-wrap: wrap; align-items: center; gap: 0.75rem; margin-block-end: 1rem; padding: 0.75rem 1rem;
    border: 1px solid var(--danger); border-radius: var(--radius); background: var(--danger-soft); color: var(--danger);
  }
  .empty { padding: 2rem 1rem; border: 1px dashed #9fb0b3; border-radius: var(--radius); text-align: center; }
</style>
