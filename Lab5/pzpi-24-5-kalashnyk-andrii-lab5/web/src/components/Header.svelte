<script>
  import { t } from '../i18n/index.js';
  import { route } from '../lib/router.js';
  import { logout, user } from '../lib/session.js';
  import { showCurrent } from '../lib/ui.js';

  let nav;

  const links = $derived([
    ['/', 'aquariums'],
    ['/events', 'events'],
    ['/profiles', 'profiles'],
    ['/settings', 'settings'],
    ...($user.role === 'admin' ? [['/admin', 'admin']] : []),
  ]);
  // Сторінка одного акваріума належить до розділу «Акваріуми»
  const current = $derived($route.name === 'aquarium' ? 'aquariums' : $route.name);

  $effect(() => {
    if (current) showCurrent(nav);
  });
</script>

<header>
  <div class="bar">
    <a class="brand" href="/"><img src="/icon.svg" alt="" width="28" height="28" />AquaStar</a>
    <nav aria-label={$t('nav.label')} bind:this={nav}>
      {#each links as [href, name]}
        <a {href} aria-current={current === name ? 'page' : undefined}>{$t(`nav.${name}`)}</a>
      {/each}
    </nav>
    <div class="who">
      <span class="muted">{$user.full_name}</span>
      <button class="small" onclick={logout}>{$t('nav.logout')}</button>
    </div>
  </div>
</header>

<style>
  header { background: var(--surface); border-block-end: 1px solid var(--line); }
  .bar { display: flex; flex-wrap: wrap; align-items: center; gap: 0.5rem 1.25rem; max-width: 1320px; margin-inline: auto; padding: 0.6rem 1.25rem; }
  .brand { display: flex; align-items: center; gap: 0.5rem; font-weight: 700; color: var(--text); text-decoration: none; }
  nav { display: flex; gap: 0.25rem; overflow-x: auto; }
  nav a { padding: 0.45rem 0.7rem; border-radius: 8px; color: var(--text); text-decoration: none; white-space: nowrap; }
  nav a:hover { background: var(--accent-soft); }
  nav a[aria-current] { background: var(--accent-soft); color: var(--accent); font-weight: 600; }
  .who { display: flex; align-items: center; gap: 0.75rem; margin-inline-start: auto; min-width: 0; }
  .who span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

  /* На телефоні меню займає окремий рядок і прокручується */
  @media (max-width: 760px) {
    nav { order: 3; width: 100%; }
    .who { flex: 1; justify-content: flex-end; }
  }
</style>
