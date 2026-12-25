<script>
  import EventList from '../components/EventList.svelte';
  import { t } from '../i18n/index.js';
</script>

<div class="page-head"><h1>{$t('nav.events')}</h1></div>
<EventList path="/events" showAquarium />
