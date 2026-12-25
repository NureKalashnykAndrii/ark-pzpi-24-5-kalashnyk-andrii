<script>
  // Один акваріум: спільний заголовок зі станом і вкладки.
  import Badge from '../components/Badge.svelte';
  import EventList from '../components/EventList.svelte';
  import Loaded from '../components/Loaded.svelte';
  import Tabs from '../components/Tabs.svelte';
  import { t } from '../i18n/index.js';
  import { api, ApiError } from '../lib/api.js';
  import { createLoader, every } from '../lib/loader.js';
  import { route } from '../lib/router.js';
  import { STATES } from '../lib/state.js';
  import Charts from './aquarium/Charts.svelte';
  import Device from './aquarium/Device.svelte';
  import Maintenance from './aquarium/Maintenance.svelte';
  import Overview from './aquarium/Overview.svelte';

  const id = Number($route.params.id);
  const tab = $derived($route.params.tab ?? 'overview');
  const tabs = $derived(['overview', 'charts', 'maintenance', 'device', 'events'].map((name) => ({
    id: name, text: $t(`tab.${name}`), href: name === 'overview' ? `/aquariums/${id}` : `/aquariums/${id}/${name}`,
  })));

  // Картка дає стан і показання, а повний запис - профіль меж і вузол
  const loader = createLoader(async () => {
    const [cards, details] = await Promise.all([api.get('/aquariums/overview'), api.get(`/aquariums/${id}`)]);
    const card = cards.find((c) => c.id === id);
    if (!card) throw new ApiError(404, 'Акваріум не знайдено');
    return { card, details };
  });

  loader.reload();
  every(15000, loader.refresh);
</script>

<p class="note"><a href="/">← {$t('nav.aquariums')}</a></p>
<Loaded {loader}>
  {#snippet children({ card, details })}
    <div class="page-head">
      <h1>{card.name}</h1>
      <Badge spec={STATES[card.state]} text={$t(`state.${card.state}`)} />
    </div>
    <Tabs items={tabs} current={tab} label={card.name} />
    {#if tab === 'charts'}
      <Charts {details} />
    {:else if tab === 'maintenance'}
      <Maintenance {id} />
    {:else if tab === 'device'}
      <Device {card} onchange={loader.refresh} />
    {:else if tab === 'events'}
      <EventList path={`/aquariums/${id}/events`} onchange={loader.refresh} />
    {:else}
      <Overview {card} {details} onchange={loader.refresh} />
    {/if}
  {/snippet}
</Loaded>
