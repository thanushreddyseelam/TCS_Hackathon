import React, { useEffect, useState } from 'react';
import { Bell, CheckCircle2, Eye } from 'lucide-react';
import { api } from '../api/client';
import { LoadingState, RiskBadge, SectionCard, formatCurrency } from '../components/ui';

export default function AlertsPage({ onAlertsUpdated }) {
  const [alerts, setAlerts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [severity, setSeverity] = useState('ALL');
  const [status, setStatus] = useState('ALL');

  const fetchAlerts = () => {
    setLoading(true);
    api.getAlerts(`?severity=${severity}&status=${status}`).then((res) => {
      setAlerts(res.alerts || []);
      setLoading(false);
    });
  };

  useEffect(() => {
    fetchAlerts();
  }, [severity, status]);

  const handleStatusChange = async (id, nextStatus) => {
    await api.updateAlertStatus(id, nextStatus);
    fetchAlerts();
    if (onAlertsUpdated) onAlertsUpdated();
  };

  return (
    <SectionCard
      title="Early Warning Center"
      subtitle="Prioritized disruption alerts ranked by Operational Risk Score and Business Impact"
      action={
        <div className="flex flex-wrap gap-2">
          <select
            value={severity}
            onChange={(e) => setSeverity(e.target.value)}
            className="bg-slate-950 border border-slate-700 rounded-lg px-3 py-1.5 text-xs text-slate-200"
          >
            <option value="ALL">All Severities</option>
            <option value="CRITICAL">Critical</option>
            <option value="HIGH">High</option>
            <option value="MEDIUM">Medium</option>
            <option value="LOW">Low</option>
          </select>
          <select
            value={status}
            onChange={(e) => setStatus(e.target.value)}
            className="bg-slate-950 border border-slate-700 rounded-lg px-3 py-1.5 text-xs text-slate-200"
          >
            <option value="ALL">All Statuses</option>
            <option value="ACTIVE">Active</option>
            <option value="ACKNOWLEDGED">Acknowledged</option>
            <option value="RESOLVED">Resolved</option>
          </select>
        </div>
      }
    >
      {loading ? (
        <LoadingState label="Loading early warning alerts..." />
      ) : alerts.length === 0 ? (
        <div className="py-12 text-center text-slate-400 text-sm">
          No alerts match the selected filter criteria.
        </div>
      ) : (
        <div className="space-y-3">
          {alerts.map((a) => (
            <div
              key={a.id}
              className="bg-slate-950/75 border border-slate-800 rounded-xl p-4 flex flex-col lg:flex-row lg:items-center justify-between gap-4"
            >
              <div className="space-y-1.5 max-w-3xl">
                <div className="flex flex-wrap items-center gap-2">
                  <Bell className="w-4 h-4 text-rose-400" />
                  <span className="font-mono text-xs text-cyan-300 font-semibold">{a.alert_code}</span>
                  <RiskBadge level={a.severity} />
                  <span className="text-xs px-2 py-0.5 rounded bg-slate-800 text-slate-300">
                    {a.disruption_type}
                  </span>
                  <span className="text-xs text-slate-400">
                    Target: <strong className="text-slate-200">{a.entity_id}</strong>
                    {a.production_line_id ? ` (${a.production_line_id})` : ''}
                  </span>
                  {a.is_synthetic && (
                    <span className="text-[10px] px-1.5 py-0.5 rounded bg-indigo-500/20 text-indigo-300 border border-indigo-500/30">
                      Synthetic Ops
                    </span>
                  )}
                </div>
                <p className="text-sm text-slate-200">{a.root_cause_summary}</p>
                <p className="text-xs text-emerald-300">
                  Recommended Action: {a.recommended_action}{' '}
                  <span className="text-slate-400">• Owner: {a.responsible_team}</span>
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-4 shrink-0">
                <div className="text-right text-xs space-y-0.5">
                  <div>
                    <span className="text-slate-400">Risk: </span>
                    <strong className="text-slate-100">{a.operational_risk_score}/100</strong>
                    <span className="text-slate-500"> (ML {(a.ml_probability * 100).toFixed(0)}%)</span>
                  </div>
                  <div>
                    <span className="text-slate-400">Est. Impact: </span>
                    <strong className="text-amber-300">
                      {formatCurrency(a.estimated_financial_impact_usd)}
                    </strong>
                    <span className="text-slate-500"> ({a.estimated_downtime_hours}h DT)</span>
                  </div>
                  <div className="text-[11px] text-slate-500">Status: {a.status}</div>
                </div>

                <div className="flex gap-2">
                  {a.status === 'ACTIVE' && (
                    <button
                      onClick={() => handleStatusChange(a.id, 'ACKNOWLEDGED')}
                      className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-amber-500/15 hover:bg-amber-500/25 text-amber-300 border border-amber-500/30 text-xs font-medium"
                    >
                      <Eye className="w-3.5 h-3.5" /> Ack
                    </button>
                  )}
                  {a.status !== 'RESOLVED' && (
                    <button
                      onClick={() => handleStatusChange(a.id, 'RESOLVED')}
                      className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-emerald-500/15 hover:bg-emerald-500/25 text-emerald-300 border border-emerald-500/30 text-xs font-medium"
                    >
                      <CheckCircle2 className="w-3.5 h-3.5" /> Resolve
                    </button>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </SectionCard>
  );
}
