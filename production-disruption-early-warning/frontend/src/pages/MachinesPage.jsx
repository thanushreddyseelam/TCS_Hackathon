import React, { useEffect, useState } from 'react';
import { Search, Wrench, AlertCircle } from 'lucide-react';
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
  Legend,
} from 'recharts';
import { api } from '../api/client';
import { LoadingState, RiskBadge, SectionCard, formatCurrency } from '../components/ui';

export default function MachinesPage() {
  const [machines, setMachines] = useState([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [riskFilter, setRiskFilter] = useState('ALL');
  const [selectedId, setSelectedId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);

  useEffect(() => {
    api.getMachines('?limit=100').then((res) => {
      setMachines(res.machines || []);
      if (res.machines?.length) {
        setSelectedId(res.machines[0].machine_id);
      }
      setLoading(false);
    });
  }, []);

  useEffect(() => {
    if (!selectedId) return;
    setDetailLoading(true);
    api.getMachineDetail(selectedId).then((d) => {
      setDetail(d);
      setDetailLoading(false);
    });
  }, [selectedId]);

  if (loading) return <LoadingState label="Loading machine telemetry & failure predictions..." />;

  const filtered = machines.filter((m) => {
    const matchText =
      m.machine_id.toLowerCase().includes(search.toLowerCase()) ||
      m.model.toLowerCase().includes(search.toLowerCase());
    const matchRisk = riskFilter === 'ALL' || m.risk_level === riskFilter;
    return matchText && matchRisk;
  });

  return (
    <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
      <SectionCard
        title="Machine Intelligence Fleet (100 Assets)"
        subtitle="Microsoft PdM telemetry scored by RandomForest 24h failure & IsolationForest anomaly models"
        className="xl:col-span-7"
        action={
          <div className="flex flex-wrap gap-2">
            <div className="relative">
              <Search className="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-2.5" />
              <input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search ID or model..."
                className="bg-slate-950 border border-slate-700 rounded-lg pl-8 pr-3 py-1.5 text-xs text-slate-200 focus:outline-none focus:border-cyan-500"
              />
            </div>
            <select
              value={riskFilter}
              onChange={(e) => setRiskFilter(e.target.value)}
              className="bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs text-slate-200"
            >
              <option value="ALL">All Risks</option>
              <option value="CRITICAL">Critical</option>
              <option value="HIGH">High</option>
              <option value="MEDIUM">Medium</option>
              <option value="LOW">Low</option>
            </select>
          </div>
        }
      >
        <div className="overflow-x-auto max-h-[600px]">
          <table className="w-full text-xs text-left">
            <thead className="text-slate-400 uppercase border-b border-slate-800 sticky top-0 bg-slate-900">
              <tr>
                <th className="py-2.5 px-2">Machine</th>
                <th className="py-2.5 px-2">Model / Age</th>
                <th className="py-2.5 px-2">Health</th>
                <th className="py-2.5 px-2">Volt / Vib</th>
                <th className="py-2.5 px-2">RPM</th>
                <th className="py-2.5 px-2">Fail Prob (24h)</th>
                <th className="py-2.5 px-2">Risk</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {filtered.map((m) => (
                <tr
                  key={m.machine_id}
                  onClick={() => setSelectedId(m.machine_id)}
                  className={`cursor-pointer transition-colors ${
                    selectedId === m.machine_id
                      ? 'bg-cyan-500/10'
                      : 'hover:bg-slate-800/50'
                  }`}
                >
                  <td className="py-2.5 px-2 font-semibold text-cyan-300">
                    {m.machine_id}
                    {m.is_anomaly && (
                      <span className="ml-1.5 text-[10px] px-1.5 py-0.5 rounded bg-rose-500/20 text-rose-300">
                        ANOM
                      </span>
                    )}
                  </td>
                  <td className="py-2.5 px-2 text-slate-300">
                    {m.model} <span className="text-slate-500">({m.age}y)</span>
                  </td>
                  <td className="py-2.5 px-2">
                    <span
                      className={
                        m.machine_health_index < 60
                          ? 'text-rose-400 font-semibold'
                          : 'text-emerald-400 font-semibold'
                      }
                    >
                      {m.machine_health_index}%
                    </span>
                  </td>
                  <td className="py-2.5 px-2 text-slate-300">
                    {m.volt}V / {m.vibration}
                  </td>
                  <td className="py-2.5 px-2 text-slate-300">{m.rotate}</td>
                  <td className="py-2.5 px-2 font-mono text-slate-200">
                    {(m.failure_probability * 100).toFixed(1)}%
                  </td>
                  <td className="py-2.5 px-2">
                    <RiskBadge level={m.risk_level} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </SectionCard>

      <SectionCard
        title={detail ? `Asset Inspector: ${detail.machine_id}` : 'Select a Machine'}
        subtitle={
          detail
            ? `${detail.model} • Age ${detail.age} yrs • ${detail.hours_since_last_maint}h since last maintenance`
            : 'Click any machine row to view telemetry and maintenance history'
        }
        className="xl:col-span-5"
      >
        {detailLoading || !detail ? (
          <LoadingState label="Inspecting machine telemetry & SHAP factors..." />
        ) : (
          <div className="space-y-5">
            <div className="grid grid-cols-3 gap-3 text-center">
              <div className="bg-slate-950/70 border border-slate-800 rounded-lg p-3">
                <p className="text-[11px] text-slate-400">Failure Prob (24h)</p>
                <p className="text-lg font-bold text-rose-400">
                  {(detail.failure_probability * 100).toFixed(1)}%
                </p>
              </div>
              <div className="bg-slate-950/70 border border-slate-800 rounded-lg p-3">
                <p className="text-[11px] text-slate-400">Risk Score</p>
                <p className="text-lg font-bold text-amber-300">{detail.risk_score} / 100</p>
              </div>
              <div className="bg-slate-950/70 border border-slate-800 rounded-lg p-3">
                <p className="text-[11px] text-slate-400">Est. Impact</p>
                <p className="text-lg font-bold text-cyan-300">
                  {formatCurrency(detail.business_impact_estimate?.total_estimated_financial_impact_usd)}
                </p>
              </div>
            </div>

            <div>
              <p className="text-xs font-medium text-slate-300 mb-2">48-Hour Sensor Telemetry Replay</p>
              <div className="h-48">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={detail.recent_telemetry}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis dataKey="timestamp" stroke="#94a3b8" fontSize={10} hide />
                    <YAxis stroke="#94a3b8" fontSize={10} />
                    <Tooltip
                      contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', color: '#f1f5f9' }}
                    />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <Line type="monotone" dataKey="volt" name="Voltage" stroke="#22d3ee" dot={false} />
                    <Line type="monotone" dataKey="pressure" name="Pressure" stroke="#a78bfa" dot={false} />
                    <Line type="monotone" dataKey="vibration" name="Vibration" stroke="#f43f5e" dot={false} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="bg-slate-950/70 border border-slate-800 rounded-lg p-3 text-xs space-y-2">
              <p className="font-semibold text-slate-200 flex items-center gap-1.5">
                <AlertCircle className="w-3.5 h-3.5 text-amber-400" /> Explainable Root Cause Assessment
              </p>
              <p className="text-slate-300 leading-relaxed">
                {detail.root_cause_analysis?.summary_explanation}
              </p>
            </div>

            <div className="grid grid-cols-2 gap-3 text-xs">
              <div className="bg-slate-950/70 border border-slate-800 rounded-lg p-3">
                <p className="font-semibold text-slate-200 flex items-center gap-1.5 mb-2">
                  <Wrench className="w-3.5 h-3.5 text-cyan-400" /> Recent Maintenance
                </p>
                <div className="space-y-1 max-h-28 overflow-y-auto text-slate-400">
                  {detail.maintenance_history.slice(-5).map((h, i) => (
                    <div key={i} className="flex justify-between">
                      <span>{String(h.datetime).slice(0, 10)}</span>
                      <span className="text-slate-200">{h.comp}</span>
                    </div>
                  ))}
                </div>
              </div>
              <div className="bg-slate-950/70 border border-slate-800 rounded-lg p-3">
                <p className="font-semibold text-slate-200 mb-2">Recent Failures / Errors</p>
                <div className="space-y-1 max-h-28 overflow-y-auto text-slate-400">
                  {detail.error_history.slice(-5).map((e, i) => (
                    <div key={i} className="flex justify-between">
                      <span>{String(e.datetime).slice(0, 10)}</span>
                      <span className="text-amber-300">{e.errorID}</span>
                    </div>
                  ))}
                  {detail.error_history.length === 0 && <span>No recent errors</span>}
                </div>
              </div>
            </div>
          </div>
        )}
      </SectionCard>
    </div>
  );
}
