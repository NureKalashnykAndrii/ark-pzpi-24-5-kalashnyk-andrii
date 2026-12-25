<script>
  import ConfirmDialog from './components/ConfirmDialog.svelte';
  import Header from './components/Header.svelte';
  import Loaded from './components/Loaded.svelte';
  import Toasts from './components/Toasts.svelte';
  import { locale, t } from './i18n/index.js';
  import { api } from './lib/api.js';
  import { createLoader } from './lib/loader.js';
  import { navigate, route } from './lib/router.js';
  import { token, user } from './lib/session.js';
  import Admin from './pages/Admin.svelte';
  import Aquarium from './pages/Aquarium.svelte';
  import Aquariums from './pages/Aquariums.svelte';
  import Events from './pages/Events.svelte';
  import Login from './pages/Login.svelte';
  import Profiles from './pages/Profiles.svelte';
  import Register from './pages/Register.svelte';
  import Settings from './pages/Settings.svelte';

  const PAGES = { aquariums: Aquariums, aquarium: Aquarium, profiles: Profiles, events: Events, settings: Settings, admin: Admin };
  const profile = createLoader(async () => user.set(await api.get('/users/me')));

  const guest = $derived($route.name === 'login' || $route.name === 'register');
  const Page = $derived(PAGES[$route.name]);

  // Без токена доступні лише вхід і реєстрація
  $effect(() => {
    if (!$token && !guest) navigate('/login', { replace: true });
    if ($token && guest) navigate('/', { replace: true });
  });

  $effect(() => {
    document.documentElement.lang = $locale;
  });

  // Профіль потрібен і після входу, і після перезавантаження сторінки з уже збереженим токеном
  $effect(() => {
    if ($token && !$user) profile.reload();
  });
</script>

{#if !$token}
  <main class="guest">
    {#if $route.name === 'register'}<Register />{:else}<Login />{/if}
  </main>
{:else if $user}
  <Header />
  <main>
    {#if Page}
      <!-- Інший акваріум - нова сторінка, а не стара з чужими даними -->
      {#key $route.params.id}<Page />{/key}
    {:else}
      <h1>{$t('page.notFound')}</h1>
      <p><a href="/">{$t('page.toAquariums')}</a></p>
    {/if}
  </main>
{:else}
  <main><Loaded loader={profile} /></main>
{/if}

<Toasts />
<ConfirmDialog />

<style>
  main { max-width: 1320px; margin-inline: auto; padding: 1.5rem 1.25rem 3rem; }
  .guest { max-width: 27rem; padding-block-start: 4rem; }
</style>
