<script>
  // Адміністрування: кожен розділ - окрема вкладка з власною адресою.
  import Tabs from '../components/Tabs.svelte';
  import { t } from '../i18n/index.js';
  import { route } from '../lib/router.js';
  import { user } from '../lib/session.js';
  import Audit from './admin/Audit.svelte';
  import Backups from './admin/Backups.svelte';
  import Certificate from './admin/Certificate.svelte';
  import Devices from './admin/Devices.svelte';
  import Export from './admin/Export.svelte';
  import Jobs from './admin/Jobs.svelte';
  import Parameters from './admin/Parameters.svelte';
  import Stats from './admin/Stats.svelte';
  import Users from './admin/Users.svelte';

  const SECTIONS = {
    stats: Stats, users: Users, devices: Devices, parameters: Parameters, audit: Audit,
    jobs: Jobs, backups: Backups, export: Export, certificate: Certificate,
  };
  const current = $derived(SECTIONS[$route.params.section] ? $route.params.section : 'stats');
  const Section = $derived(SECTIONS[current]);
  const tabs = $derived(Object.keys(SECTIONS).map((id) => ({ id, text: $t(`admin.${id}`), href: id === 'stats' ? '/admin' : `/admin/${id}` })));
</script>

<div class="page-head"><h1>{$t('nav.admin')}</h1></div>
{#if $user.role === 'admin'}
  <Tabs items={tabs} {current} label={$t('nav.admin')} />
  <Section />
{:else}
  <p class="error-text">{$t('error.forbidden')}</p>
{/if}
