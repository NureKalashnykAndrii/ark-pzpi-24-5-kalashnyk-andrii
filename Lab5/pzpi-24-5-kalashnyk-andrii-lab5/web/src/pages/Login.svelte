<script>
  import { t, translateError } from '../i18n/index.js';
  import { api } from '../lib/api.js';
  import { token } from '../lib/session.js';

  let email = $state('');
  let password = $state('');
  let error = $state('');
  let busy = $state(false);

  async function submit(event) {
    event.preventDefault();
    busy = true;
    error = '';
    try {
      token.set((await api.login(email.trim(), password)).access_token);
    } catch (e) {
      error = translateError(e);
    } finally {
      busy = false;
    }
  }
</script>

<div class="panel stack">
  <div>
    <h1>AquaStar</h1>
    <p class="muted">{$t('login.subtitle')}</p>
  </div>
  <form onsubmit={submit}>
    <label>{$t('user.email')}<input type="email" bind:value={email} required autocomplete="username" /></label>
    <label>{$t('user.password')}<input type="password" bind:value={password} required autocomplete="current-password" /></label>
    {#if error}<p class="error-text" role="alert">{error}</p>{/if}
    <button class="primary" disabled={busy}>{$t('login.submit')}</button>
  </form>
  <p class="note">{$t('login.noAccount')} <a href="/register">{$t('register.title')}</a></p>
</div>
