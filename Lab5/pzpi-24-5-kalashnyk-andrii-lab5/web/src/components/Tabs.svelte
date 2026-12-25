<script>
  // Вкладки-посилання: кожна має власну адресу.
  import { showCurrent } from '../lib/ui.js';

  let { items, current, label } = $props();
  let nav;

  $effect(() => {
    if (current) showCurrent(nav);
  });
</script>

<nav aria-label={label} bind:this={nav}>
  {#each items as item}
    <a href={item.href} aria-current={item.id === current ? 'page' : undefined}>{item.text}</a>
  {/each}
</nav>

<style>
  nav { display: flex; gap: 0.25rem; overflow-x: auto; margin-block-end: 1.25rem; border-block-end: 1px solid var(--line); }
  a { padding: 0.6rem 0.9rem; border-block-end: 3px solid transparent; color: var(--muted); text-decoration: none; white-space: nowrap; }
  a:hover { color: var(--text); }
  a[aria-current] { border-block-end-color: var(--accent); color: var(--accent); font-weight: 600; }
</style>
