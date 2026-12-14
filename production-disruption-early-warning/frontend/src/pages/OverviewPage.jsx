import React from 'react';
import {
  Activity,
  AlertTriangle,
  Cpu,
  Factory,
  Gauge,
  ShieldAlert,
  TrendingUp,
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
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { KpiCard, LoadingState, RiskBadge, SectionCard } from '../components/ui';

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
              className="text-xs font-medium text-cyan-400 hover:text-cyan-300"
            >
              Inspect →
            </button>
          }
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <SectionCard
          title="Production Performance & OEE Trends"
          subtitle="Monthly planned vs actual output and OEE % (MFG-005 historical replay)"
          className="lg:col-span-2"
        >
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={production_trends}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="period" stroke="#94a3b8" fontSize={11} />
                <YAxis yAxisId="left" stroke="#94a3b8" fontSize={11} />
                <YAxis yAxisId="right" orientation="right" stroke="#22d3ee" fontSize={11} domain={[0, 100]} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', color: '#f1f5f9' }}
                />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar yAxisId="left" dataKey="planned_units" name="Planned Units" fill="#334155" radius={[4, 4, 0, 0]} />
                <Bar yAxisId="left" dataKey="actual_units" name="Actual Units" fill="#0ea5e9" radius={[4, 4, 0, 0]} />
                <Line
                  yAxisId="right"
                  type="monotone"
                  dataKey="oee_pct"
                  name="OEE %"
                  stroke="#10b981"
                  strokeWidth={2.5}
                  dot={{ r: 3 }}
                />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>

        <SectionCard
          title="Machine Fleet Risk Distribution"
          subtitle="ML 24h failure probability bands across 100 machines"
        >
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={risk_distribution} layout="vertical" margin={{ left: 10, right: 20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis type="number" stroke="#94a3b8" fontSize={11} />
                <YAxis type="category" dataKey="level" stroke="#94a3b8" fontSize={11} width={115} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', color: '#f1f5f9' }}
                />
                <Bar dataKey="count" name="Machines" radius={[0, 6, 6, 0]}>
                  {risk_distribution.map((_, idx) => (
                    <Cell key={idx} fill={RISK_COLORS[idx % RISK_COLORS.length]} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <SectionCard
          title="Downtime Root Cause Pareto"
          subtitle="Cumulative minutes lost by disruption category (MFG-005)"
        >
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={downtime_analysis}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="category" stroke="#94a3b8" fontSize={11} />
                <YAxis yAxisId="left" stroke="#94a3b8" fontSize={11} />
                <YAxis yAxisId="right" orientation="right" stroke="#f59e0b" fontSize={11} domain={[0, 100]} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', color: '#f1f5f9' }}
                />
                <Bar yAxisId="left" dataKey="total_minutes" name="Downtime (min)" fill="#6366f1" radius={[4, 4, 0, 0]} />
                <Line
                  yAxisId="right"
                  type="monotone"
                  dataKey="cumulative_pct"
                  name="Cumulative %"
                  stroke="#f59e0b"
                  strokeWidth={2}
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
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="period" stroke="#94a3b8" fontSize={11} />
                <YAxis stroke="#94a3b8" fontSize={11} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', color: '#f1f5f9' }}
                />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Area
                  type="monotone"
                  dataKey="downtime_hours"
                  name="Unplanned Downtime (h)"
                  stroke="#f43f5e"
                  fill="#f43f5e"
                  fillOpacity={0.2}
                />
                <Area
                  type="monotone"
                  dataKey="disruptions"
                  name="Disruption Shifts"
                  stroke="#f59e0b"
                  fill="#f59e0b"
                  fillOpacity={0.18}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>
      </div>

      <div className="bg-slate-900/60 border border-slate-800 rounded-lg px-4 py-2.5 text-xs text-slate-400 flex flex-wrap gap-4 items-center justify-between">
        <span className="flex items-center gap-2">
          <Activity className="w-3.5 h-3.5 text-cyan-400" />
          Data Provenance: {data_provenance.machines_source} | {data_provenance.production_source} | {data_provenance.inventory_workforce_source}
        </span>
        <span className="flex items-center gap-1.5 text-emerald-400">
          <Gauge className="w-3.5 h-3.5" /> Trained ML Models Active
        </span>
      </div>
    </div>
  );
}
