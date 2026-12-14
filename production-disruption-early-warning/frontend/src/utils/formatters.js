export function formatCurrency(value) {
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
    maximumFractionDigits: 0,
  }).format(Number(value || 0));
}

export function formatNumber(value, decimals = 0) {
  return new Intl.NumberFormat('en-US', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(Number(value || 0));
}

export function formatTimestamp(ts) {
  if (!ts) return '—';
  const d = new Date(ts);
  if (Number.isNaN(d.getTime())) return String(ts);
  return d.toISOString().replace('T', ' ').slice(0, 16);
}

export function getMachineOperationalStatus(machine) {
  if (!machine) return 'Operational';
  if (machine.hours_since_last_maint >= 650) return 'Maintenance';
  if (machine.risk_level === 'CRITICAL' || machine.risk_score >= 70) return 'Critical';
  if (machine.risk_level === 'HIGH' || machine.risk_level === 'MEDIUM' || machine.is_anomaly) return 'Warning';
  return 'Operational';
}
