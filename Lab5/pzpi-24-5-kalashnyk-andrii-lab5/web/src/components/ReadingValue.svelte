<script>
  // Значення параметра з одиницею; позначка - якщо воно поза межами або сумнівне.
  import { locale, t } from '../i18n/index.js';
  import { formatNumber } from '../lib/format.js';
  import { METRICS, QUALITY, isOutside } from '../lib/state.js';
  import Icon from './Icon.svelte';

  let { metric, reading, limits = null } = $props();
  const spec = $derived(METRICS[metric]);
  const outside = $derived(isOutside(metric, reading, limits));
  const bad = $derived(reading && reading.quality !== 'valid');
</script>

{#if !reading}
  <span class="muted">—</span>
{:else}
  <span class="value" class:outside class:invalid={reading.quality === 'invalid'}>
    {formatNumber(reading.value, $locale, spec.digits)}{spec.unit && ` ${spec.unit}`}
    {#if bad}
      <span title={$t(`quality.${reading.quality}`)}><Icon name={QUALITY[reading.quality].icon} /></span>
    {:else if outside}
      <span title={$t('reading.outside')}><Icon name="warning" /></span>
    {/if}
  </span>
{/if}

<style>
  .value { display: inline-flex; align-items: center; gap: 0.3rem; font-weight: 600; font-variant-numeric: tabular-nums; white-space: nowrap; }
  .outside { color: var(--warning); }
  .invalid { color: var(--danger); }
</style>
