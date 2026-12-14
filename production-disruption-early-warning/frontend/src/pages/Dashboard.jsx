import React from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Activity,
  AlertOctagon,
  AlertTriangle,
  Clock,
  Cpu,
  Gauge,
  ShieldAlert,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ComposedChart,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import IndustrialTooltip from '../components/charts/IndustrialTooltip';
import { ErrorState, LoadingState } from '../components/common/DataStates';
import Panel from '../components/common/Panel';
import StatusBadge from '../components/common/StatusBadge';
import KpiCard from '../components/dashboard/KpiCard';
import { useApiData } from '../hooks/useApiData';
import { api } from '../services/api';
import { formatNumber, formatTimestamp } from '../utils/formatters';

const RISK_BAR_COLORS = ['#22A06B', '#D99A32', '#D99A32', '#C65353'];

export default function Dashboard({ selectedPlant, selectedLine, dateRange, refreshTick }) {
  const navigate = useNavigate();

  const { data: overview, loading, error, reload } = useApiData(
    () =>
      api.getDashboardOverview({
        plant_id: selectedPlant !== 'ALL' ? selectedPlant : undefined,
        line_id: selectedLine !== 'ALL' ? selectedLine : undefined,
        date_range: dateRange,
      }),
    [selectedPlant, selectedLine, dateRange, refreshTick]
  );

  const { data: alertsData } = useApiData(() => api.getAlerts({ status: 'ACTIVE' }), [refreshTick]);

  if (loading && !overview) return <LoadingState message="Loading plant operations overview..." />;
  if (error) return <ErrorState message={error} onRetry={reload} />;
  if (!overview) return null;

  const {
    kpis,
    production_trends,
    machine_health_trends = [],
    downtime_by_line = [],
    risk_distribution,
  } = overview;
  const recentAlerts = (alertsData?.alerts || []).slice(0, 6);

  return (
    <div className="space-y-4">
      <div className="gloss-panel rounded px-4 py-2.5 text-xs flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-x-5 gap-y-1 text-[#F1F5F9]">
          <span>
            <strong className="text-[#5B91C9]">Quick Summary:</strong> Avg OEE is{' '}
            <strong className="font-mono">{kpis.average_oee_pct}%</strong> across{' '}
            <strong className="font-mono">{kpis.total_production_lines}</strong> line(s).
          </span>
          <span>
            <strong className="font-mono text-[#D99A32]">{kpis.machines_at_risk}</strong> of{' '}
            <strong className="font-mono">{kpis.active_machines}</strong> machines need a check.
          </span>
          <span>
            <strong className="font-mono text-[#C65353]">{kpis.active_disruption_alerts}</strong> active alerts (Plant Risk:{' '}
            <strong className="font-mono">{kpis.overall_plant_risk_score}/100</strong>).
          </span>
        </div>
        <StatusBadge value={kpis.overall_plant_risk_level} />
      </div>

      {/* 7 Required KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-7 gap-3">
        <KpiCard
          title="Overall OEE"
          value={kpis.average_oee_pct}
          unit="%"
          comparison="Last 360 shift records"
          trend={kpis.average_oee_pct >= 65 ? 'up' : 'down'}
          trendTone={kpis.average_oee_pct >= 65 ? 'good' : 'warn'}
          icon={Gauge}
          onClick={() => navigate('/production')}
        />
        <KpiCard
          title="Prod. Efficiency"
          value={kpis.production_efficiency_pct}
          unit="%"
          comparison={`${kpis.total_production_lines} active lines`}
          trend={kpis.production_efficiency_pct >= 70 ? 'up' : 'down'}
          trendTone={kpis.production_efficiency_pct >= 70 ? 'good' : 'warn'}
          icon={Activity}
          onClick={() => navigate('/production')}
        />
        <KpiCard
          title="Active Machines"
          value={kpis.active_machines}
          unit="units"
          comparison={`Avg health ${kpis.average_machine_health}%`}
          trend="neutral"
          trendTone="good"
          icon={Cpu}
          onClick={() => navigate('/machines')}
        />
        <KpiCard
          title="Machines at Risk"
          value={kpis.machines_at_risk}
          unit="flagged"
          comparison={`Risk index ${kpis.overall_plant_risk_score}/100`}
          trend={kpis.machines_at_risk > 10 ? 'up' : 'neutral'}
          trendTone={kpis.machines_at_risk > 10 ? 'bad' : 'warn'}
          icon={ShieldAlert}
          onClick={() => navigate('/machines')}
        />
        <KpiCard
          title="Predicted Disruptions"
          value={kpis.predicted_disruptions}
          unit="shifts"
          comparison={`${kpis.active_disruption_alerts} active alerts`}
          trend="up"
          trendTone={kpis.critical_alerts > 0 ? 'bad' : 'warn'}
          icon={AlertTriangle}
          onClick={() => navigate('/alerts')}
        />
        <KpiCard
          title="Total Downtime"
          value={formatNumber(kpis.total_downtime_hours, 1)}
          unit="hrs"
          comparison="Planned + Unplanned"
          trend="down"
          trendTone="warn"
          icon={Clock}
          onClick={() => navigate('/business-impact')}
        />
        <KpiCard
          title="Quality Defect Rate"
          value={formatNumber(kpis.defect_rate_ppm, 0)}
          unit="PPM"
          comparison="SPC line average"
          trend={kpis.defect_rate_ppm > 8000 ? 'up' : 'neutral'}
          trendTone={kpis.defect_rate_ppm > 8000 ? 'bad' : 'good'}
          icon={AlertOctagon}
          onClick={() => navigate('/root-cause')}
        />
      </div>

      {/* Visualizations Row 1: Production Output vs Planned + Machine Health Trends */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <Panel
          title="1. Production Output vs Planned Output"
          subtitle="Monthly planned vs actual units and OEE % (MFG-005)"
          className="lg:col-span-7"
        >
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={production_trends}>
                <CartesianGrid strokeDasharray="3 3" stroke="#354452" vertical={false} />
                <XAxis dataKey="period" stroke="#A8B4C0" fontSize={11} tickLine={false} />
                <YAxis yAxisId="left" stroke="#A8B4C0" fontSize={11} tickLine={false} />
                <YAxis yAxisId="right" orientation="right" stroke="#22A06B" fontSize={11} domain={[0, 100]} tickLine={false} />
                <Tooltip content={<IndustrialTooltip />} />
                <Legend wrapperStyle={{ fontSize: 11, color: '#A8B4C0' }} />
                <Bar yAxisId="left" dataKey="planned_units" name="Planned Units" fill="#354452" barSize={14} radius={[2, 2, 0, 0]} />
                <Bar yAxisId="left" dataKey="actual_units" name="Actual Units" fill="#5B91C9" barSize={14} radius={[2, 2, 0, 0]} />
                <Line yAxisId="right" type="monotone" dataKey="oee_pct" name="OEE %" stroke="#22A06B" strokeWidth={2} dot={{ r: 2.5 }} />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </Panel>

        <Panel
          title="2. Machine Health & Failure Risk by Model"
          subtitle="Microsoft PdM fleet health index and average 24h failure probability"
          className="lg:col-span-5"
        >
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={machine_health_trends}>
                <CartesianGrid strokeDasharray="3 3" stroke="#354452" vertical={false} />
                <XAxis dataKey="model" stroke="#A8B4C0" fontSize={11} tickLine={false} />
                <YAxis stroke="#A8B4C0" fontSize={11} domain={[0, 100]} tickLine={false} />
                <Tooltip content={<IndustrialTooltip suffix="%" />} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="avg_health" name="Avg Health %" fill="#22A06B" radius={[2, 2, 0, 0]} />
                <Bar dataKey="avg_failure_prob_pct" name="Avg Failure Prob %" fill="#C65353" radius={[2, 2, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Panel>
      </div>

      {/* Visualizations Row 2: Downtime Analysis + Risk Distribution + Quality Trends */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <Panel
          title="3. Downtime Analysis by Line"
          subtitle="Top lines by unplanned vs planned downtime hours"
        >
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={downtime_by_line}>
                <CartesianGrid strokeDasharray="3 3" stroke="#354452" vertical={false} />
                <XAxis dataKey="line_id" stroke="#A8B4C0" fontSize={10} tickLine={false} />
                <YAxis stroke="#A8B4C0" fontSize={11} tickLine={false} />
                <Tooltip content={<IndustrialTooltip suffix="h" />} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="unplanned_hours" name="Unplanned (h)" fill="#C65353" radius={[2, 2, 0, 0]} />
                <Bar dataKey="planned_hours" name="Planned (h)" fill="#5B91C9" radius={[2, 2, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Panel>

        <Panel
          title="4. Disruption Risk Distribution"
          subtitle="Active machine fleet grouped by risk severity band"
        >
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={risk_distribution} layout="vertical" margin={{ left: 10, right: 16 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#354452" horizontal={false} />
                <XAxis type="number" stroke="#A8B4C0" fontSize={11} tickLine={false} />
                <YAxis type="category" dataKey="level" stroke="#A8B4C0" fontSize={10} width={110} tickLine={false} />
                <Tooltip content={<IndustrialTooltip />} />
                <Bar dataKey="count" name="Machines" radius={[0, 2, 2, 0]} barSize={18}>
                  {risk_distribution.map((_, idx) => (
                    <Cell key={idx} fill={RISK_BAR_COLORS[idx % RISK_BAR_COLORS.length]} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Panel>

        <Panel
          title="5. Production Quality Trends"
          subtitle="Monthly defect rate (PPM) and First Pass Yield %"
        >
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={production_trends}>
                <CartesianGrid strokeDasharray="3 3" stroke="#354452" vertical={false} />
                <XAxis dataKey="period" stroke="#A8B4C0" fontSize={10} tickLine={false} />
                <YAxis yAxisId="left" stroke="#D99A32" fontSize={10} tickLine={false} />
                <YAxis yAxisId="right" orientation="right" stroke="#22A06B" fontSize={10} domain={[90, 100]} tickLine={false} />
                <Tooltip content={<IndustrialTooltip />} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Line yAxisId="left" type="monotone" dataKey="defect_rate_ppm" name="Defect PPM" stroke="#D99A32" strokeWidth={2} dot={false} />
                <Line yAxisId="right" type="monotone" dataKey="first_pass_yield_pct" name="FPY %" stroke="#22A06B" strokeWidth={2} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Panel>
      </div>

      {/* Visualization 6: Recent Operational Alerts */}
      <Panel
        title="6. Recent Operational Alerts"
        subtitle="Prioritized active warnings requiring supervisor review"
        action={
          <button
            type="button"
            onClick={() => navigate('/alerts')}
            className="px-2.5 py-1 rounded bg-[#2D3D4B] hover:bg-[#354452] border border-[#354452] text-xs font-medium text-[#5B91C9]"
          >
            Open Alert Console
          </button>
        }
      >
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="bg-[#2D3D4B] text-[#A8B4C0] uppercase text-[11px] border-b border-[#354452]">
              <tr>
                <th className="py-2 px-3">Alert ID</th>
                <th className="py-2 px-3">Target Asset</th>
                <th className="py-2 px-3">Category</th>
                <th className="py-2 px-3">Severity</th>
                <th className="py-2 px-3">Risk Score</th>
                <th className="py-2 px-3">Summary</th>
                <th className="py-2 px-3">Detected</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#354452]">
              {recentAlerts.map((a) => (
                <tr key={a.id} className="hover:bg-[#2D3D4B]/60">
                  <td className="py-2 px-3 font-mono text-[#5B91C9] font-medium">{a.alert_code}</td>
                  <td className="py-2 px-3 font-mono text-[#F1F5F9]">{a.entity_id}</td>
                  <td className="py-2 px-3 text-[#A8B4C0]">{a.disruption_type}</td>
                  <td className="py-2 px-3">
                    <StatusBadge value={a.severity} />
                  </td>
                  <td className="py-2 px-3 font-mono text-[#F1F5F9]">{a.operational_risk_score}</td>
                  <td className="py-2 px-3 text-[#A8B4C0] max-w-md truncate">{a.root_cause_summary}</td>
                  <td className="py-2 px-3 font-mono text-[#A8B4C0]">{formatTimestamp(a.detected_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>
    </div>
  );
}
