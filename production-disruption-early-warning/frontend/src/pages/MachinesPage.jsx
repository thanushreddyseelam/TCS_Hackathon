import React, { useEffect, useState } from 'react';
import { AlertCircle, Search, Wrench } from 'lucide-react';
import {
  Area,
  AreaChart,
  CartesianGrid,
  Legend,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../api/client';
import {
  ChartTooltip,
  HealthBar,
  LoadingState,
  RiskBadge,
  SectionCard,
  formatCurrency,
} from '../components/ui';

const SENSOR_SERIES = [
  { key: 'volt', label: 'Voltage (V)', color: '#22d3ee' },
  { key: 'pressure', label: 'Pressure', color: '#a78bfa' },
  { key: 'vibration', label: 'Vibration (RMS)', color: '#f43f5e' },
];

export default function MachinesPage() {
  const [machines, setMachines] = useState([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [riskFilter, setRiskFilter] = useState('ALL');
  const [selectedId, setSelectedId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [visibleSensors, setVisibleSensors] = useState({ volt: true, pressure: true, vibration: true });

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

  const toggleSensor = (key) => {
    setVisibleSensors((prev) => ({ ...prev, [key]: !prev[key] }));
  };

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
                className="bg-slate-950 border border-slate-700 rounded-lg pl-8 pr-3 py-1.5 text-xs text-slate-200 focus:outline-none focus:border-cyan-500 transition-colors"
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
        <div className="overflow-x-auto max-h-[620px]">
          <table className="w-full text-xs text-left">
            <thead className="text-slate-400 uppercase border-b border-slate-800 sticky top-0 bg-slate-900 z-10">
              <tr>
                <th className="py-2.5 px-2">Machine</th>
                <th className="py-2.5 px-2">Model / Age</th>
                <th className="py-2.5 px-2">Health Index</th>
                <th className="py-2.5 px-2">Volt / Vib</th>
                <th className="py-2.5 px-2">RPM</th>
                <th className="py-2.5 px-2">Fail Prob</th>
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
                      ? 'bg-cyan-500/12 border-l-2 border-l-cyan-400'
                      : 'hover:bg-slate-800/50'
                  }`}
                >
                  <td className="py-2.5 px-2 font-semibold text-cyan-300">
                    {m.machine_id}
                    {m.is_anomaly && (
                      <span className="ml-1.5 text-[10px] px-1.5 py-0.5 rounded bg-rose-500/20 text-rose-300 border border-rose-500/30">
                        ANOM
                      </span>
                    )}
                  </td>
                  <td className="py-2.5 px-2 text-slate-300">
                    {m.model} <span className="text-slate-500">({m.age}y)</span>
                  </td>
                  <td className="py-2.5 px-2">
                    <HealthBar value={m.machine_health_index} />
                  </td>
                  <td className="py-2.5 px-2 font-mono text-slate-300 tabular-nums">
                    {m.volt}V / {m.vibration}
                  </td>
                  <td className="py-2.5 px-2 font-mono text-slate-300 tabular-nums">{m.rotate}</td>
                  <td className="py-2.5 px-2 font-mono text-slate-200 tabular-nums">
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
          <div className="space-y-5 animate-fade-slide">
            <div className="grid grid-cols-3 gap-3 text-center">
              <div className="bg-slate-950/75 border border-slate-800 rounded-xl p-3">
                <p className="text-[11px] text-slate-400">Failure Prob (24h)</p>
                <p className="text-lg font-bold text-rose-400 tabular-nums mt-0.5">
                  {(detail.failure_probability * 100).toFixed(1)}%
                </p>
              </div>
              <div className="bg-slate-950/75 border border-slate-800 rounded-xl p-3">
                <p className="text-[11px] text-slate-400">Risk Score</p>
                <p className="text-lg font-bold text-amber-300 tabular-nums mt-0.5">{detail.risk_score} / 100</p>
              </div>
              <div className="bg-slate-950/75 border border-slate-800 rounded-xl p-3">
                <p className="text-[11px] text-slate-400">Est. Impact</p>
                <p className="text-lg font-bold text-cyan-300 tabular-nums mt-0.5">
                  {formatCurrency(detail.business_impact_estimate?.total_estimated_financial_impact_usd)}
                </p>
              </div>
            </div>

            <div>
              <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
                <p className="text-xs font-medium text-slate-300">48-Hour Sensor Telemetry Replay</p>
                <div className="flex gap-1.5">
                  {SENSOR_SERIES.map((s) => (
                    <button
                      key={s.key}
                      type="button"
                      onClick={() => toggleSensor(s.key)}
                      className={`px-2 py-0.5 rounded-md text-[10px] font-medium border transition-colors ${
                        visibleSensors[s.key]
                          ? 'bg-slate-800 border-slate-600 text-slate-100'
                          : 'bg-slate-950 border-slate-800 text-slate-500'
                      }`}
                    >
                      {s.label.split(' ')[0]}
                    </button>
                  ))}
                </div>
              </div>
              <div className="h-52">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={detail.recent_telemetry}>
                    <defs>
                      <linearGradient id="vibGrad" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#f43f5e" stopOpacity={0.35} />
                        <stop offset="95%" stopColor="#f43f5e" stopOpacity={0.0} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
                    <XAxis dataKey="timestamp" stroke="#94a3b8" fontSize={10} minTickGap={24} tickLine={false} />
                    <YAxis stroke="#94a3b8" fontSize={10} tickLine={false} />
                    <Tooltip content={<ChartTooltip />} />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <ReferenceLine y={48} stroke="#f43f5e" strokeDasharray="3 3" strokeOpacity={0.45} />
                    {visibleSensors.volt && (
                      <Area type="monotone" dataKey="volt" name="Voltage" stroke="#22d3ee" fill="none" strokeWidth={2} />
                    )}
                    {visibleSensors.pressure && (
                      <Area type="monotone" dataKey="pressure" name="Pressure" stroke="#a78bfa" fill="none" strokeWidth={2} />
                    )}
                    {visibleSensors.vibration && (
                      <Area type="monotone" dataKey="vibration" name="Vibration" stroke="#f43f5e" fill="url(#vibGrad)" strokeWidth={2} />
                    )}
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="bg-slate-950/75 border border-slate-800 rounded-xl p-3.5 text-xs space-y-2">
              <p className="font-semibold text-slate-200 flex items-center gap-1.5">
                <AlertCircle className="w-3.5 h-3.5 text-amber-400" /> Explainable Root Cause Assessment
              </p>
              <p className="text-slate-300 leading-relaxed">
                {detail.root_cause_analysis?.summary_explanation}
              </p>
            </div>

            <div className="grid grid-cols-2 gap-3 text-xs">
              <div className="bg-slate-950/75 border border-slate-800 rounded-xl p-3">
                <p className="font-semibold text-slate-200 flex items-center gap-1.5 mb-2">
                  <Wrench className="w-3.5 h-3.5 text-cyan-400" /> Recent Maintenance
                </p>
                <div className="space-y-1 max-h-28 overflow-y-auto text-slate-400">
                  {detail.maintenance_history.slice(-5).map((h, i) => (
                    <div key={i} className="flex justify-between">
                      <span>{String(h.datetime).slice(0, 10)}</span>
                      <span className="text-slate-200 font-mono">{h.comp}</span>
                    </div>
                  ))}
                </div>
              </div>
              <div className="bg-slate-950/75 border border-slate-800 rounded-xl p-3">
                <p className="font-semibold text-slate-200 mb-2">Recent Errors</p>
                <div className="space-y-1 max-h-28 overflow-y-auto text-slate-400">
                  {detail.error_history.slice(-5).map((e, i) => (
                    <div key={i} className="flex justify-between">
                      <span>{String(e.datetime).slice(0, 10)}</span>
                      <span className="text-amber-300 font-mono">{e.errorID}</span>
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
