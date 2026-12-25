<script>
  import { locale, t, translateError } from '../i18n/index.js';
  import { api } from '../lib/api.js';
  import { token } from '../lib/session.js';

  let form = $state({ full_name: '', email: '', password: '', consent: false });
  let error = $state('');
  let busy = $state(false);

  async function submit(event) {
    event.preventDefault();
    busy = true;
    error = '';
    try {
      const language = $locale;
      const email = form.email.trim();
      await api.post('/auth/register', { ...form, email });
      token.set((await api.login(email, form.password)).access_token);
      // Новий обліковий запис створюється українською; зберігаємо мову, якою людина реєструвалася
      if (language !== 'uk') await api.put('/users/me', { locale: language });
    } catch (e) {
      error = translateError(e);
    } finally {
      busy = false;
    }
  }
</script>

<div class="panel stack">
  <h1>{$t('register.title')}</h1>
  <form onsubmit={submit}>
    <label>{$t('user.name')}<input bind:value={form.full_name} required maxlength="100" autocomplete="name" /></label>
    <label>{$t('user.email')}<input type="email" bind:value={form.email} required autocomplete="username" /></label>
    <label>
      {$t('user.password')}
      <input type="password" bind:value={form.password} required minlength="8" maxlength="72" autocomplete="new-password" />
      <span class="note">{$t('user.passwordHint')}</span>
    </label>
    <label class="check"><input type="checkbox" bind:checked={form.consent} required />{$t('register.consent')}</label>
    <p class="note">{$t('register.consentText')}</p>
    {#if error}<p class="error-text" role="alert">{error}</p>{/if}
    <button class="primary" disabled={busy}>{$t('register.submit')}</button>
  </form>
  <p class="note">{$t('register.haveAccount')} <a href="/login">{$t('login.submit')}</a></p>
</div>
