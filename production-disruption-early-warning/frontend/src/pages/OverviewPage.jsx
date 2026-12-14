import React from 'react';
import {
  Activity,
  AlertTriangle,
  Cpu,
  Factory,
  Gauge,
  ShieldAlert,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ComposedChart,
  Legend,
  Line,
  Pie,
  PieChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  ChartTooltip,
  KpiCard,
  LoadingState,
  RiskBadge,
  RiskGauge,
  SectionCard,
} from '../components/ui';

const RISK_COLORS = ['#10b981', '#f59e0b', '#f97316', '#f43f5e'];

export default function OverviewPage({ overview, onNavigate }) {
  if (!overview) return <LoadingState label="Loading executive plant overview..." />;
  const { kpis, production_trends, risk_distribution, downtime_analysis, data_provenance } = overview;

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <KpiCard
          title="Overall Plant Risk Score"
          value={`${kpis.overall_plant_risk_score} / 100`}
          subtitle={`Status: ${kpis.current_production_status}`}
          icon={ShieldAlert}
          accent={kpis.overall_plant_risk_score >= 60 ? 'rose' : 'amber'}
          badge={<RiskBadge level={kpis.overall_plant_risk_level} />}
        />
        <KpiCard
          title="Active Machines / At Risk"
          value={`${kpis.active_machines} / ${kpis.machines_at_risk}`}
          subtitle={`Avg Health Index: ${kpis.average_machine_health}%`}
          icon={Cpu}
          accent="cyan"
          badge={
            <button
              onClick={() => onNavigate('machines')}
              className="text-xs font-medium text-cyan-400 hover:text-cyan-300 transition-colors"
            >
              Fleet →
            </button>
          }
        />
        <KpiCard
          title="Production Lines & Efficiency"
          value={`${kpis.production_efficiency_pct}%`}
          subtitle={`${kpis.total_production_lines} lines • OEE ${kpis.average_oee_pct}%`}
          icon={Factory}
          accent="emerald"
        />
        <KpiCard
          title="Active Disruption Alerts"
          value={kpis.active_disruption_alerts}
          subtitle={`${kpis.critical_alerts} Critical • ${kpis.high_alerts} High`}
          icon={AlertTriangle}
          accent="rose"
          badge={
            <button
              onClick={() => onNavigate('alerts')}
              className="text-xs font-medium text-rose-400 hover:text-rose-300 transition-colors"
            >
              Triage →
            </button>
          }
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <SectionCard
          title="Production Performance & OEE Trajectory"
          subtitle="Monthly planned vs actual output with 75% OEE benchmark target"
          className="lg:col-span-8"
        >
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={production_trends}>
                <defs>
                  <linearGradient id="actualUnitsGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#22d3ee" stopOpacity={0.95} />
                    <stop offset="100%" stopColor="#0284c7" stopOpacity={0.65} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
                <XAxis dataKey="period" stroke="#94a3b8" fontSize={11} tickLine={false} />
                <YAxis yAxisId="left" stroke="#94a3b8" fontSize={11} tickLine={false} />
                <YAxis
                  yAxisId="right"
                  orientation="right"
                  stroke="#10b981"
                  fontSize={11}
                  domain={[0, 100]}
                  tickLine={false}
                />
                <Tooltip content={<ChartTooltip />} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <ReferenceLine
                  yAxisId="right"
                  y={75}
                  stroke="#10b981"
                  strokeDasharray="4 4"
                  strokeOpacity={0.55}
                  label={{ value: '75% OEE Target', fill: '#10b981', fontSize: 10, position: 'insideTopRight' }}
                />
                <Bar
                  yAxisId="left"
                  dataKey="planned_units"
                  name="Planned Units"
                  fill="#334155"
                  radius={[4, 4, 0, 0]}
                  barSize={16}
                />
                <Bar
                  yAxisId="left"
                  dataKey="actual_units"
                  name="Actual Units"
                  fill="url(#actualUnitsGrad)"
                  radius={[4, 4, 0, 0]}
                  barSize={16}
                />
                <Line
                  yAxisId="right"
                  type="monotone"
                  dataKey="oee_pct"
                  name="OEE %"
                  stroke="#10b981"
                  strokeWidth={2.5}
                  dot={{ r: 3, fill: '#10b981' }}
                  activeDot={{ r: 5 }}
                />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>

        <SectionCard
          title="Plant Risk Gauge & Fleet Bands"
          subtitle="Composite risk score + 100-machine probability spread"
          className="lg:col-span-4"
        >
          <div className="flex flex-col items-center justify-between h-72">
            <RiskGauge
              score={kpis.overall_plant_risk_score}
              level={kpis.overall_plant_risk_level}
              label="Overall Risk"
            />
            <div className="w-full h-32">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={risk_distribution} layout="vertical" margin={{ left: 0, right: 16 }}>
                  <XAxis type="number" hide />
                  <YAxis type="category" dataKey="level" stroke="#94a3b8" fontSize={10} width={110} tickLine={false} />
                  <Tooltip content={<ChartTooltip />} />
                  <Bar dataKey="count" name="Machines" radius={[0, 6, 6, 0]} barSize={14}>
                    {risk_distribution.map((_, idx) => (
                      <Cell key={idx} fill={RISK_COLORS[idx % RISK_COLORS.length]} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </SectionCard>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <SectionCard
          title="Downtime Root Cause Pareto"
          subtitle="Cumulative minutes lost by disruption driver with 80% Pareto threshold"
        >
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={downtime_analysis}>
                <defs>
                  <linearGradient id="paretoGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#818cf8" stopOpacity={0.95} />
                    <stop offset="100%" stopColor="#4f46e5" stopOpacity={0.65} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
                <XAxis dataKey="category" stroke="#94a3b8" fontSize={11} tickLine={false} />
                <YAxis yAxisId="left" stroke="#94a3b8" fontSize={11} tickLine={false} />
                <YAxis yAxisId="right" orientation="right" stroke="#f59e0b" fontSize={11} domain={[0, 100]} tickLine={false} />
                <Tooltip content={<ChartTooltip />} />
                <ReferenceLine yAxisId="right" y={80} stroke="#f59e0b" strokeDasharray="4 4" strokeOpacity={0.6} />
                <Bar
                  yAxisId="left"
                  dataKey="total_minutes"
                  name="Downtime (min)"
                  fill="url(#paretoGrad)"
                  radius={[5, 5, 0, 0]}
                />
                <Line
                  yAxisId="right"
                  type="monotone"
                  dataKey="cumulative_pct"
                  name="Cumulative %"
                  stroke="#f59e0b"
                  strokeWidth={2.5}
                  dot={{ r: 3 }}
                />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>

        <SectionCard
          title="Disruption & Unplanned Downtime Trends"
          subtitle="Monthly disruption event frequency and unplanned downtime hours"
        >
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={production_trends}>
                <defs>
                  <linearGradient id="dtGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#f43f5e" stopOpacity={0.45} />
                    <stop offset="95%" stopColor="#f43f5e" stopOpacity={0.02} />
                  </linearGradient>
                  <linearGradient id="disGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#f59e0b" stopOpacity={0.35} />
                    <stop offset="95%" stopColor="#f59e0b" stopOpacity={0.02} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
                <XAxis dataKey="period" stroke="#94a3b8" fontSize={11} tickLine={false} />
                <YAxis stroke="#94a3b8" fontSize={11} tickLine={false} />
                <Tooltip content={<ChartTooltip />} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Area
                  type="monotone"
                  dataKey="downtime_hours"
                  name="Unplanned Downtime (h)"
                  stroke="#f43f5e"
                  strokeWidth={2}
                  fill="url(#dtGrad)"
                />
                <Area
                  type="monotone"
                  dataKey="disruptions"
                  name="Disruption Shifts"
                  stroke="#f59e0b"
                  strokeWidth={2}
                  fill="url(#disGrad)"
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>
      </div>

      <div className="bg-slate-900/60 border border-slate-800/90 rounded-xl px-4 py-2.5 text-xs text-slate-400 flex flex-wrap gap-4 items-center justify-between">
        <span className="flex items-center gap-2">
          <Activity className="w-3.5 h-3.5 text-cyan-400" />
          Data Provenance: {data_provenance.machines_source} | {data_provenance.production_source} |{' '}
          {data_provenance.inventory_workforce_source}
        </span>
        <span className="flex items-center gap-1.5 text-emerald-400 font-medium">
          <Gauge className="w-3.5 h-3.5" /> 5 Trained ML Models Active
        </span>
      </div>
    </div>
  );
}
