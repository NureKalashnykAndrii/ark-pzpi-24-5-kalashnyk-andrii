<script>
  import Loaded from '../components/Loaded.svelte';
  import ProfileForm from '../components/ProfileForm.svelte';
  import { locale, t } from '../i18n/index.js';
  import { api } from '../lib/api.js';
  import { formatNumber, sortByName } from '../lib/format.js';
  import { createLoader } from '../lib/loader.js';
  import { METRICS } from '../lib/state.js';
  import { attempt, confirm } from '../lib/ui.js';

  let editing = $state(null);
  let aquariums = $state([]);

  const profiles = createLoader(async () => {
    const [items, owned] = await Promise.all([api.all('/profiles'), api.all('/aquariums')]);
    aquariums = sortByName(owned, $locale);
    return sortByName(items, $locale);
  });
  profiles.reload();

  const used = (profile) => aquariums.filter((a) => a.profile_id === profile.id).map((a) => a.name).join(', ');

  async function remove(profile) {
    const agreed = await confirm({ title: $t('profile.delete'), text: $t('profile.deleteText', { name: profile.name }), action: $t('common.delete') });
    if (agreed && (await attempt(() => api.del(`/profiles/${profile.id}`), $t('common.deleted')))) profiles.refresh();
  }
</script>

<div class="page-head">
  <h1>{$t('nav.profiles')}</h1>
  <button class="primary" onclick={() => (editing = {})}>{$t('profile.create')}</button>
</div>

<Loaded loader={profiles} empty={$t('profile.empty')}>
  {#snippet children(items)}
    <div class="columns">
      {#each items as profile (profile.id)}
        <article class="panel">
          <h2>{profile.name}</h2>
          <dl>
            {#each Object.entries(METRICS) as [metric, spec]}
              <dt>{$t(`metric.${metric}`)}</dt>
              <dd>{formatNumber(profile[spec.min], $locale, spec.digits)}–{formatNumber(profile[spec.max], $locale, spec.digits)} {spec.unit}</dd>
            {/each}
            <dt>{$t('profile.usedBy')}</dt>
            <dd>{used(profile) || '—'}</dd>
          </dl>
          <div class="row">
            <button class="small" onclick={() => (editing = profile)}>{$t('common.edit')}</button>
            <button class="small danger" onclick={() => remove(profile)}>{$t('common.delete')}</button>
          </div>
        </article>
      {/each}
    </div>
  {/snippet}
</Loaded>

{#if editing}
  <ProfileForm profile={editing} {aquariums} onclose={() => (editing = null)} onsaved={profiles.refresh} />
{/if}

<style>
  dl { display: grid; grid-template-columns: auto 1fr; gap: 0.35rem 1rem; margin: 0 0 1rem; }
  dt { color: var(--muted); }
  dd { margin: 0; overflow-wrap: anywhere; }
</style>
