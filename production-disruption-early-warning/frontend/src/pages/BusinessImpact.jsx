import React from 'react';
import { AlertTriangle, Clock, DollarSign, Factory, PackageX, TrendingDown } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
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
import { formatCurrency, formatNumber } from '../utils/formatters';

export default function BusinessImpact({ selectedPlant, selectedLine, dateRange, refreshTick }) {
  const { data, loading, error, reload } = useApiData(
    () =>
      api.getBusinessImpact({
        plant_id: selectedPlant !== 'ALL' ? selectedPlant : undefined,
        line_id: selectedLine !== 'ALL' ? selectedLine : undefined,
        date_range: dateRange,
      }),
    [selectedPlant, selectedLine, dateRange, refreshTick]
  );

  if (loading && !data) return <LoadingState message="Calculating financial & operational impact estimates..." />;
  if (error) return <ErrorState message={error} onRetry={reload} />;
  if (!data) return null;

  const { summary, impact_breakdown, affected_lines, delayed_orders, assumptions } = data;

  return (
    <div className="space-y-4">
      <div className="bg-[#253442] border border-[#354452] rounded px-4 py-2.5 text-xs text-[#A8B4C0] flex flex-wrap items-center justify-between gap-2">
        <span>
          <strong className="text-[#F1F5F9]">Transparent Estimation Basis:</strong> {assumptions.source_scope} —{' '}
          {assumptions.note}
        </span>
        <StatusBadge value="ESTIMATE" />
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-3">
        <KpiCard
          title="Potential Prod. Loss"
          value={formatNumber(summary.potential_production_loss_units)}
          unit="units"
          comparison="Planned minus actual"
          trend="down"
          trendTone="warn"
          icon={TrendingDown}
        />
        <KpiCard
          title="Est. Alert Downtime"
          value={summary.estimated_alert_downtime_hours}
          unit="hrs"
          comparison="Active warning queue"
          trend="up"
          trendTone="bad"
          icon={Clock}
        />
        <KpiCard
          title="Revenue at Risk (Alerts)"
          value={formatCurrency(summary.active_alert_revenue_at_risk_usd)}
          comparison="Backend impact model"
          trend="up"
          trendTone="bad"
          icon={DollarSign}
        />
        <KpiCard
          title="Delayed Orders"
          value={summary.delayed_orders_count}
          unit="orders"
          comparison={`${formatCurrency(summary.delayed_orders_revenue_at_risk_usd)} at risk`}
          trend="up"
          trendTone="warn"
          icon={PackageX}
        />
        <KpiCard
          title="Quality Losses (COPQ)"
          value={formatCurrency(summary.quality_losses_copq_usd)}
          comparison={`Scrap ${formatCurrency(summary.scrap_cost_usd)}`}
          trend="neutral"
          trendTone="warn"
          icon={AlertTriangle}
        />
        <KpiCard
          title="Affected Prod. Lines"
          value={summary.affected_lines_count}
          unit="lines"
          comparison={`Downtime ${formatCurrency(summary.downtime_cost_usd)}`}
          trend="neutral"
          trendTone="neutral"
          icon={Factory}
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <Panel
          title="Financial Exposure Breakdown (USD)"
          subtitle="Downtime cost, quality COPQ, active alert risk, and delayed order exposure"
          className="lg:col-span-5"
        >
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={impact_breakdown} layout="vertical" margin={{ left: 20, right: 20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#354452" horizontal={false} />
                <XAxis type="number" stroke="#A8B4C0" fontSize={10} tickLine={false} />
                <YAxis type="category" dataKey="category" stroke="#F1F5F9" fontSize={10} width={150} tickLine={false} />
                <Tooltip content={<IndustrialTooltip />} />
                <Bar dataKey="amount_usd" name="Estimated USD" fill="#5B91C9" barSize={18} radius={[0, 2, 2, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Panel>

        <Panel
          title="Top Affected Production Lines by Cost"
          subtitle="Downtime cost vs Cost of Poor Quality (USD)"
          className="lg:col-span-7"
        >
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={affected_lines}>
                <CartesianGrid strokeDasharray="3 3" stroke="#354452" vertical={false} />
                <XAxis dataKey="line_id" stroke="#A8B4C0" fontSize={10} tickLine={false} />
                <YAxis stroke="#A8B4C0" fontSize={10} tickLine={false} />
                <Tooltip content={<IndustrialTooltip />} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="downtime_cost_usd" name="Downtime Cost ($)" fill="#C65353" radius={[2, 2, 0, 0]} />
                <Bar dataKey="copq_usd" name="Quality Loss ($)" fill="#D99A32" radius={[2, 2, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Panel>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        <Panel title="Affected Production Lines Summary" subtitle="Lost units and financial impact by line">
          <div className="overflow-x-auto max-h-72">
            <table className="w-full text-xs text-left">
              <thead className="bg-[#2D3D4B] text-[#A8B4C0] uppercase text-[11px] border-b border-[#354452]">
                <tr>
                  <th className="py-2 px-2.5">Line</th>
                  <th className="py-2 px-2.5">Product Family</th>
                  <th className="py-2 px-2.5">Lost Units</th>
                  <th className="py-2 px-2.5">Downtime</th>
                  <th className="py-2 px-2.5">Downtime Cost</th>
                  <th className="py-2 px-2.5">COPQ</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#354452]">
                {affected_lines.map((l) => (
                  <tr key={l.line_id} className="hover:bg-[#2D3D4B]/50">
                    <td className="py-2 px-2.5 font-mono text-[#5B91C9] font-medium">{l.line_id}</td>
                    <td className="py-2 px-2.5 text-[#F1F5F9]">{l.product_family}</td>
                    <td className="py-2 px-2.5 font-mono">{formatNumber(l.lost_units)}</td>
                    <td className="py-2 px-2.5 font-mono text-[#D99A32]">{l.downtime_hours}h</td>
                    <td className="py-2 px-2.5 font-mono text-[#C65353]">{formatCurrency(l.downtime_cost_usd)}</td>
                    <td className="py-2 px-2.5 font-mono">{formatCurrency(l.copq_usd)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>

        <Panel title="Delayed / At-Risk Production Orders" subtitle="Synthetic order commitments requiring expediting">
          <div className="overflow-x-auto max-h-72">
            <table className="w-full text-xs text-left">
              <thead className="bg-[#2D3D4B] text-[#A8B4C0] uppercase text-[11px] border-b border-[#354452]">
                <tr>
                  <th className="py-2 px-2.5">Order ID</th>
                  <th className="py-2 px-2.5">Line</th>
                  <th className="py-2 px-2.5">Priority</th>
                  <th className="py-2 px-2.5">Actual / Plan</th>
                  <th className="py-2 px-2.5">Deadline</th>
                  <th className="py-2 px-2.5">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#354452]">
                {delayed_orders.map((o) => (
                  <tr key={o.order_id} className="hover:bg-[#2D3D4B]/50">
                    <td className="py-2 px-2.5 font-mono text-[#5B91C9]">{o.order_id}</td>
                    <td className="py-2 px-2.5 font-mono">{o.production_line_id}</td>
                    <td className="py-2 px-2.5">
                      <StatusBadge value={o.priority} />
                    </td>
                    <td className="py-2 px-2.5 font-mono">
                      {o.actual_quantity} / {o.planned_quantity}
                    </td>
                    <td className="py-2 px-2.5 font-mono text-[#A8B4C0]">{o.deadline}</td>
                    <td className="py-2 px-2.5">
                      <StatusBadge value={o.completion_status} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>
      </div>
    </div>
  );
}
