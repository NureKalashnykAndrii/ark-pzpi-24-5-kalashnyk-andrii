<script>
  import { t } from '../i18n/index.js';
  import { api } from '../lib/api.js';
  import { logout, user } from '../lib/session.js';
  import { attempt, confirm } from '../lib/ui.js';

  let form = $state({ full_name: $user.full_name, locale: $user.locale, timezone: $user.timezone });
  let password = $state({ current: '', next: '' });
  let busy = $state(false);

  // Пояс профілю може мати стару назву (Europe/Kiev), якої немає в списку браузера
  const zones = [...new Set([$user.timezone, ...Intl.supportedValuesOf('timeZone')])].sort();

  async function save(event) {
    event.preventDefault();
    busy = true;
    await attempt(async () => user.set(await api.put('/users/me', form)));
    busy = false;
  }

  async function changePassword(event) {
    event.preventDefault();
    busy = true;
    const body = { current_password: password.current, new_password: password.next };
    if (await attempt(() => api.put('/users/me', body), $t('settings.passwordChanged'))) password = { current: '', next: '' };
    busy = false;
  }

  async function remove() {
    const agreed = await confirm({
      title: $t('settings.delete'), text: $t('settings.deleteText'), action: $t('common.delete'), typed: $user.email,
    });
    if (agreed && (await attempt(() => api.del('/users/me'), $t('common.deleted')))) logout();
  }
</script>

<div class="page-head"><h1>{$t('nav.settings')}</h1></div>
<div class="columns">
  <section class="panel">
    <h2>{$t('settings.profile')}</h2>
    <form onsubmit={save}>
      <p class="note">{$user.email}</p>
      <label>{$t('user.name')}<input bind:value={form.full_name} required maxlength="100" /></label>
      <label>
        {$t('settings.language')}
        <select bind:value={form.locale}><option value="uk">Українська</option><option value="en">English</option></select>
      </label>
      <label>
        {$t('settings.timezone')}
        <select bind:value={form.timezone}>{#each zones as zone}<option>{zone}</option>{/each}</select>
      </label>
      <button class="primary" disabled={busy}>{$t('common.save')}</button>
    </form>
  </section>

  <section class="panel">
    <h2>{$t('settings.password')}</h2>
    <form onsubmit={changePassword}>
      <input class="hidden" type="email" value={$user.email} autocomplete="username" readonly tabindex="-1" aria-hidden="true" />
      <label>{$t('settings.currentPassword')}<input type="password" bind:value={password.current} required autocomplete="current-password" /></label>
      <label>
        {$t('settings.newPassword')}
        <input type="password" bind:value={password.next} required minlength="8" maxlength="72" autocomplete="new-password" />
        <span class="note">{$t('user.passwordHint')}</span>
      </label>
      <button class="primary" disabled={busy}>{$t('settings.changePassword')}</button>
    </form>
  </section>

  <section class="panel">
    <h2>{$t('settings.data')}</h2>
    <p>{$t('settings.exportText')}</p>
    <p><button onclick={() => attempt(() => api.download('/users/me/export', 'aquastar-my-data.json'))}>{$t('settings.export')}</button></p>
    <p>{$t('settings.deleteHint')}</p>
    <button class="danger" onclick={remove}>{$t('settings.delete')}</button>
  </section>
</div>

<style>
  .hidden { display: none; }
</style>
