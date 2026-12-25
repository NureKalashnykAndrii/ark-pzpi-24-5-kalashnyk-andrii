<script>
  import Badge from '../../components/Badge.svelte';
  import Loaded from '../../components/Loaded.svelte';
  import { locale, t, timezone } from '../../i18n/index.js';
  import { api } from '../../lib/api.js';
  import { formatDate } from '../../lib/format.js';
  import { createLoader } from '../../lib/loader.js';
  import { attempt, confirm } from '../../lib/ui.js';

  let cert = $state();
  let key = $state();
  let busy = $state(false);
  const info = createLoader(() => api.get('/admin/tls'));
  info.reload();

  async function submit(event) {
    event.preventDefault();
    if (!(await confirm({ title: $t('tls.replace'), text: $t('tls.replaceText'), action: $t('tls.replace') }))) return;
    busy = true;
    if (await attempt(() => api.upload('/admin/tls', { cert: cert[0], key: key[0] }), $t('common.saved'))) info.refresh();
    busy = false;
  }
</script>

<div class="columns">
  <section class="panel">
    <h2>{$t('tls.current')}</h2>
    <Loaded loader={info}>
      {#snippet children(data)}
        <dl>
          <dt>{$t('tls.subject')}</dt><dd>{data.subject}</dd>
          <dt>{$t('tls.issuer')}</dt><dd>{data.issuer}{#if data.self_signed}{' '}({$t('tls.selfSigned')}){/if}</dd>
          <dt>{$t('tls.validUntil')}</dt><dd>{formatDate(data.not_after, $locale, $timezone)}</dd>
          <dt>{$t('tls.daysLeft')}</dt>
          <dd><Badge spec={data.warning ? { tone: 'warning', icon: 'warning' } : { tone: 'success', icon: 'check' }} text={String(data.days_left)} /></dd>
        </dl>
      {/snippet}
    </Loaded>
  </section>
  <section class="panel">
    <h2>{$t('tls.replace')}</h2>
    <form onsubmit={submit}>
      <label>{$t('tls.certFile')}<input type="file" accept=".crt,.pem,.cer" bind:files={cert} required /></label>
      <label>{$t('tls.keyFile')}<input type="file" accept=".key,.pem" bind:files={key} required /></label>
      <p class="note">{$t('tls.hint')}</p>
      <button class="primary" disabled={busy}>{$t('tls.replace')}</button>
    </form>
  </section>
</div>

<style>
  dl { display: grid; grid-template-columns: auto 1fr; gap: 0.5rem 1rem; margin: 0; }
  dt { color: var(--muted); }
  dd { margin: 0; overflow-wrap: anywhere; }
</style>
