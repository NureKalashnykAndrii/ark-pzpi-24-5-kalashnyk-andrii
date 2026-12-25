<script>
  import AquariumCard from '../components/AquariumCard.svelte';
  import AquariumForm from '../components/AquariumForm.svelte';
  import Loaded from '../components/Loaded.svelte';
  import { locale, t } from '../i18n/index.js';
  import { api } from '../lib/api.js';
  import { sortByName } from '../lib/format.js';
  import { createLoader, every } from '../lib/loader.js';
  import { navigate } from '../lib/router.js';

  const cards = createLoader(() => api.get('/aquariums/overview'));
  let creating = $state(false);

  cards.reload();
  every(15000, cards.refresh);
</script>

<div class="page-head">
  <h1>{$t('nav.aquariums')}</h1>
  <button class="primary" onclick={() => (creating = true)}>{$t('aquarium.create')}</button>
</div>

<Loaded loader={cards} empty={$t('aquarium.empty')}>
  {#snippet children(items)}
    <div class="cards">
      {#each sortByName(items, $locale) as card (card.id)}<AquariumCard {card} />{/each}
    </div>
  {/snippet}
</Loaded>

{#if creating}
  <AquariumForm onclose={() => (creating = false)} onsaved={(created) => navigate(`/aquariums/${created.id}`)} />
{/if}

<style>
  .cards { display: grid; gap: 1.25rem; grid-template-columns: repeat(auto-fill, minmax(min(100%, 20rem), 1fr)); }
</style>
