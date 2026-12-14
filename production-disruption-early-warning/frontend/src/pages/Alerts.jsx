import React, { useMemo, useState } from 'react';
import { CheckCircle2, Eye, Search } from 'lucide-react';
import { EmptyState, ErrorState, LoadingState } from '../components/common/DataStates';
import Panel from '../components/common/Panel';
import StatusBadge from '../components/common/StatusBadge';
import { useApiData } from '../hooks/useApiData';
import { api } from '../services/api';
import { formatCurrency, formatTimestamp } from '../utils/formatters';

export default function Alerts({
  selectedPlant = 'ALL',
  selectedLine = 'ALL',
  plantLinesMap = {},
  refreshTick,
  onAlertsChanged,
}) {
  const [severityFilter, setSeverityFilter] = useState('ALL');
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [search, setSearch] = useState('');
  const [selectedAlert, setSelectedAlert] = useState(null);
  const [actionBusy, setActionBusy] = useState(false);

  const { data, loading, error, reload } = useApiData(
    () => api.getAlerts({ severity: severityFilter, status: statusFilter }),
    [severityFilter, statusFilter, refreshTick]
  );

  const alerts = useMemo(() => {
    let raw = data?.alerts || [];
    if (selectedLine && selectedLine !== 'ALL') {
      raw = raw.filter((a) => !a.production_line_id || a.production_line_id === selectedLine);
    } else if (selectedPlant && selectedPlant !== 'ALL') {
      const validLines = new Set(plantLinesMap[selectedPlant] || []);
      raw = raw.filter((a) => !a.production_line_id || validLines.has(a.production_line_id));
    }
    const q = search.trim().toLowerCase();
    if (!q) return raw;
    return raw.filter(
      (a) =>
        a.alert_code.toLowerCase().includes(q) ||
        a.entity_id.toLowerCase().includes(q) ||
        a.disruption_type.toLowerCase().includes(q) ||
        a.root_cause_summary.toLowerCase().includes(q)
    );
  }, [data, search, selectedPlant, selectedLine, plantLinesMap]);

  const activeSelection = selectedAlert
    ? alerts.find((a) => a.id === selectedAlert.id) || alerts[0]
    : alerts[0];

  const handleStatusUpdate = async (alertId, nextStatus) => {
    setActionBusy(true);
    try {
      const updated = await api.updateAlertStatus(alertId, nextStatus);
      setSelectedAlert(updated);
      await reload();
      if (onAlertsChanged) onAlertsChanged();
    } finally {
      setActionBusy(false);
    }
  };

  if (loading && !data) return <LoadingState message="Loading disruption alert queue..." />;
  if (error) return <ErrorState message={error} onRetry={reload} />;

  return (
    <div className="grid grid-cols-1 xl:grid-cols-12 gap-4">
      <Panel
        title="Disruption Alert Console"
        subtitle="Prioritized alerts from ML failure models, material deficits, and shift staffing constraints"
        className="xl:col-span-8"
        action={
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <div className="relative">
              <Search className="w-3.5 h-3.5 text-[#A8B4C0] absolute left-2.5 top-2" />
              <input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search alert or asset..."
                className="bg-[#17212B] border border-[#354452] rounded pl-8 pr-3 py-1.5 text-[#F1F5F9] focus:outline-none focus:border-[#5B91C9]"
              />
            </div>
            {['ALL', 'CRITICAL', 'HIGH', 'MEDIUM', 'LOW'].map((sev) => (
              <button
                key={sev}
                type="button"
                onClick={() => setSeverityFilter(sev)}
                className={`px-2.5 py-1.5 rounded border text-[11px] font-medium ${
                  severityFilter === sev
                    ? 'bg-[#5B91C9]/20 border-[#5B91C9] text-[#F1F5F9]'
                    : 'bg-[#17212B] border-[#354452] text-[#A8B4C0] hover:text-[#F1F5F9]'
                }`}
              >
                {sev}
              </button>
            ))}
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="bg-[#17212B] border border-[#354452] rounded px-2.5 py-1.5 text-[#F1F5F9]"
            >
              <option value="ALL">All Statuses</option>
              <option value="ACTIVE">Active</option>
              <option value="ACKNOWLEDGED">Acknowledged</option>
              <option value="RESOLVED">Resolved</option>
            </select>
          </div>
        }
      >
        {alerts.length === 0 ? (
          <EmptyState title="No alerts match current filter" description="Switch severity or status filters to inspect other alerts." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-[#2D3D4B] text-[#A8B4C0] uppercase text-[11px] border-b border-[#354452]">
                <tr>
                  <th className="py-2 px-2.5">Alert ID</th>
                  <th className="py-2 px-2.5">Machine / Line</th>
                  <th className="py-2 px-2.5">Disruption</th>
                  <th className="py-2 px-2.5">Risk Level</th>
                  <th className="py-2 px-2.5">Risk</th>
                  <th className="py-2 px-2.5">Est. Time</th>
                  <th className="py-2 px-2.5">Detected</th>
                  <th className="py-2 px-2.5">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#354452]">
                {alerts.map((a) => (
                  <tr
                    key={a.id}
                    onClick={() => setSelectedAlert(a)}
                    className={`cursor-pointer ${
                      activeSelection?.id === a.id ? 'bg-[#2D3D4B]' : 'hover:bg-[#2D3D4B]/50'
                    }`}
                  >
                    <td className="py-2 px-2.5 font-mono text-[#5B91C9] font-medium">{a.alert_code}</td>
                    <td className="py-2 px-2.5 font-mono text-[#F1F5F9]">
                      {a.entity_id}
                      {a.production_line_id ? ` (${a.production_line_id})` : ''}
                    </td>
                    <td className="py-2 px-2.5 text-[#F1F5F9]">{a.disruption_type}</td>
                    <td className="py-2 px-2.5">
                      <StatusBadge value={a.severity} />
                    </td>
                    <td className="py-2 px-2.5 font-mono font-semibold text-[#F1F5F9]">
                      {a.operational_risk_score}
                    </td>
                    <td className="py-2 px-2.5 font-mono text-[#A8B4C0]">
                      {a.entity_type === 'machine' ? '≤ 24h window' : `${a.estimated_downtime_hours}h DT`}
                    </td>
                    <td className="py-2 px-2.5 font-mono text-[#A8B4C0]">{formatTimestamp(a.detected_at)}</td>
                    <td className="py-2 px-2.5">
                      <StatusBadge value={a.status} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>

      <Panel
        title="Alert Details & Action Panel"
        subtitle={activeSelection ? `${activeSelection.alert_code} • ${activeSelection.entity_id}` : 'Select an alert'}
        className="xl:col-span-4"
      >
        {!activeSelection ? (
          <EmptyState title="No alert selected" description="Click any row in the alert table to inspect root cause and take action." />
        ) : (
          <div className="space-y-3 text-xs">
            <div className="flex items-center justify-between">
              <StatusBadge value={activeSelection.severity} />
              <StatusBadge value={activeSelection.status} />
            </div>

            <div className="grid grid-cols-2 gap-2.5">
              <div className="bg-[#17212B] border border-[#354452] rounded p-2.5">
                <div className="text-[10px] uppercase text-[#A8B4C0]">Risk Score</div>
                <div className="font-mono text-base font-bold text-[#F1F5F9] mt-0.5">
                  {activeSelection.operational_risk_score} / 100
                </div>
              </div>
              <div className="bg-[#17212B] border border-[#354452] rounded p-2.5">
                <div className="text-[10px] uppercase text-[#A8B4C0]">ML Probability</div>
                <div className="font-mono text-base font-bold text-[#F1F5F9] mt-0.5">
                  {(activeSelection.ml_probability * 100).toFixed(1)}%
                </div>
              </div>
              <div className="bg-[#17212B] border border-[#354452] rounded p-2.5">
                <div className="text-[10px] uppercase text-[#A8B4C0]">Est. Downtime</div>
                <div className="font-mono text-sm font-semibold text-[#D99A32] mt-0.5">
                  {activeSelection.estimated_downtime_hours} hrs
                </div>
              </div>
              <div className="bg-[#17212B] border border-[#354452] rounded p-2.5">
                <div className="text-[10px] uppercase text-[#A8B4C0]">Est. Financial Risk</div>
                <div className="font-mono text-sm font-semibold text-[#C65353] mt-0.5">
                  {formatCurrency(activeSelection.estimated_financial_impact_usd)}
                </div>
              </div>
            </div>

            <div className="bg-[#17212B] border border-[#354452] rounded p-3 space-y-1.5">
              <div className="text-[11px] font-semibold uppercase text-[#A8B4C0]">Root Cause Explanation</div>
              <p className="text-[#F1F5F9] leading-relaxed">{activeSelection.root_cause_summary}</p>
            </div>

            <div className="bg-[#17212B] border border-[#354452] rounded p-3 space-y-1.5">
              <div className="text-[11px] font-semibold uppercase text-[#A8B4C0]">Recommended Intervention</div>
              <p className="text-[#22A06B] font-medium">{activeSelection.recommended_action}</p>
              <p className="text-[#A8B4C0]">Assigned Dept: {activeSelection.responsible_team}</p>
            </div>

            <div className="flex gap-2 pt-1">
              <button
                type="button"
                disabled={actionBusy || activeSelection.status !== 'ACTIVE'}
                onClick={() => handleStatusUpdate(activeSelection.id, 'ACKNOWLEDGED')}
                className="flex-1 inline-flex items-center justify-center gap-1.5 py-2 rounded bg-[#2D3D4B] hover:bg-[#354452] disabled:opacity-40 border border-[#354452] text-[#F1F5F9] font-medium"
              >
                <Eye className="w-3.5 h-3.5 text-[#5B91C9]" /> Acknowledge
              </button>
              <button
                type="button"
                disabled={actionBusy || activeSelection.status === 'RESOLVED'}
                onClick={() => handleStatusUpdate(activeSelection.id, 'RESOLVED')}
                className="flex-1 inline-flex items-center justify-center gap-1.5 py-2 rounded bg-[#22A06B] hover:bg-[#1D8A5B] disabled:opacity-40 text-[#F1F5F9] font-medium"
              >
                <CheckCircle2 className="w-3.5 h-3.5" /> Resolve Alert
              </button>
            </div>
          </div>
        )}
      </Panel>
    </div>
  );
}
