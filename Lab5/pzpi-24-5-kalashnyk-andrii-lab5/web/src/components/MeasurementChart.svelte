<script>
  // Графік показань; розмір бере від сторінки, перебудовується за зміни даних.
  import { locale, t } from '../i18n/index.js';
  import { buildConfig, Chart, tickFormatter } from '../lib/chart.js';
  import { formatNumber } from '../lib/format.js';

  let { points, kind, limits, marks, from, to, title, digits } = $props();
  let canvas;

  $effect(() => {
    // Значення x уже переведено в пояс профілю, тому тут часовий пояс не вказуємо
    const full = new Intl.DateTimeFormat($locale, { dateStyle: 'medium', timeStyle: 'short' });
    const chart = new Chart(canvas, buildConfig({
      points, kind, limits, marks, from, to, title, text: $t,
      number: (value) => formatNumber(value, $locale, digits),
      time: (value) => full.format(value),
      tick: tickFormatter($locale, from, to),
    }));
    return () => chart.destroy();
  });
</script>

<div class="chart"><canvas bind:this={canvas} aria-label={title} role="img"></canvas></div>

<style>
  .chart { position: relative; height: min(28rem, 65vh); min-height: 18rem; }
</style>
