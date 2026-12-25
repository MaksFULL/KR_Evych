// Локальна календарна дата без перетворення поточного часу на UTC.
export function today(now = new Date()) {
  const pad = n => String(n).padStart(2, '0');
  return [now.getFullYear(), pad(now.getMonth() + 1),
          pad(now.getDate())].join('-');
}

export function ordinal(iso) {
  const [y, m, d] = iso.split('-').map(Number);
  return Date.UTC(y, m - 1, d) / 86400000;
}

export function status(item, current = today()) {
  const days = ordinal(item.due) - ordinal(current);
  if (days < 0) return 'late';
  if (days === 0) return 'now';
  if (days <= item.lead) return 'soon';
  return 'later';
}

export function reminder(item) {
  const start = ordinal(item.due) - item.lead;
  return new Date(start * 86400000).toISOString().slice(0, 10);
}
