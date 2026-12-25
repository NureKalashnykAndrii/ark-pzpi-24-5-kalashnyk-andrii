<script>
  // Стан: колір + значок + слово.
  import Icon from './Icon.svelte';

  let { spec, text } = $props();
</script>

<span class="badge {spec.tone}"><Icon name={spec.icon} />{text}</span>

<style>
  .badge {
    display: inline-flex; align-items: center; gap: 0.35rem; padding-block: 0.15rem; padding-inline: 0.55rem;
    border: 1px solid currentColor; border-radius: 999px; font-size: 0.86rem; font-weight: 600; white-space: nowrap;
  }
  .success { color: var(--success); background: var(--success-soft); }
  .warning { color: var(--warning); background: var(--warning-soft); }
  .danger { color: var(--danger); background: var(--danger-soft); }
  .muted { color: var(--muted); background: #eef2f2; }
</style>
