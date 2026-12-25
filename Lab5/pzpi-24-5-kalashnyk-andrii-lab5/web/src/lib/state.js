// Правила показу станів: колір завжди доповнено значком і словом (звіт друкується чорно-білим).

/** Стан акваріума, від найважливішого. tone - колір, icon - значок у Icon.svelte. */
export const STATES = {
  leak: { tone: 'danger', icon: 'drop' },
  fault: { tone: 'danger', icon: 'cross' },
  deviation: { tone: 'warning', icon: 'warning' },
  offline: { tone: 'muted', icon: 'offline' },
  no_device: { tone: 'muted', icon: 'dash' },
  normal: { tone: 'success', icon: 'check' },
};

export const QUALITY = {
  valid: { tone: 'success', icon: 'check' },
  suspect: { tone: 'warning', icon: 'warning' },
  invalid: { tone: 'danger', icon: 'cross' },
  unchecked: { tone: 'muted', icon: 'dash' },
};

export const EVENT_STATUS = {
  active: { tone: 'danger', icon: 'warning' },
  acknowledged: { tone: 'warning', icon: 'eye' },
  resolved: { tone: 'success', icon: 'check' },
};

export const EVENT_ICONS = { leak: 'drop', sensor_fault: 'cross', out_of_range: 'warning' };

/** Параметри води: одиниця, знаки після коми, назви полів меж у профілі. */
export const METRICS = {
  temperature: { unit: '°C', digits: 1, min: 'temp_min', max: 'temp_max' },
  ph: { unit: '', digits: 2, min: 'ph_min', max: 'ph_max' },
  level: { unit: '%', digits: 1, min: 'level_min', max: 'level_max' },
};

/** Чи вийшло показання за межі профілю; недостовірне значення з межами не порівнюється. */
export function isOutside(metric, reading, limits) {
  const spec = METRICS[metric];
  if (!spec || !reading || !limits || reading.quality === 'invalid') return false;
  return reading.value < limits[spec.min] || reading.value > limits[spec.max];
}
