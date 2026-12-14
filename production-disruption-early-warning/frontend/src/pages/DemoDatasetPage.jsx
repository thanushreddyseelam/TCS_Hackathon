import React, { useEffect, useState } from 'react';
import { AlertTriangle, CheckCircle2, Database, FlaskConical, ShieldAlert } from 'lucide-react';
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
import { ChartTooltip, KpiCard, LoadingState, RiskBadge, SectionCard, formatCurrency } from '../components/ui';

export default function DemoDatasetPage() {
  const [data, setData] = useState(null);
  const [activeAsset, setActiveAsset] = useState('DEMO-M03');

  useEffect(() => {
    api.getDemoPipelineOverview().then(setData);
  }, []);

  if (!data) return <LoadingState label="Running mini demo dataset ingestion & integration pipeline..." />;

  const {
    provenance_disclaimer,
    schema_validation,
    crosswalk_validation,
    unified_comparison,
    machine_insights,
    high_risk_machines,
    early_warning_scenarios,
  } = data;

  const activeScenario = early_warning_scenarios?.[activeAsset];

  return (
    <div className="space-y-6">
      <div className="bg-amber-500/15 border border-amber-500/40 rounded-xl px-4 py-3 text-xs text-amber-200 flex items-start gap-2.5">
        <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
        <div>
          <strong>Synthetic Demonstration Data Notice:</strong> {provenance_disclaimer}
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <KpiCard
          title="Demo CSV Schemas Validated"
          value={`${schema_validation.filter((s) => s.schema_valid).length} / ${schema_validation.length}`}
          subtitle="All files explicitly is_synthetic=True"
          icon={Database}
          accent="cyan"
        />
        <KpiCard
          title="Crosswalk Mapping Test"
          value={crosswalk_validation.all_passed ? 'PASSED' : 'FAILED'}
          subtitle="SYNTHETIC_DEMO_CROSSWALK (6 assets)"
          icon={CheckCircle2}
          accent="emerald"
        />
        <KpiCard
          title="Unified Dataset Match"
          value={unified_comparison.exact_match ? '100% EXACT' : 'MISMATCH'}
          subtitle={`${unified_comparison.generated_rows} generated vs ${unified_comparison.reference_rows} reference`}
          icon={FlaskConical}
          accent="indigo"
        />
        <KpiCard
          title="High-Risk Demo Assets"
          value={high_risk_machines.join(', ')}
          subtitle="Flagged via telemetry, failure & resource signals"
          icon={ShieldAlert}
          accent="rose"
        />
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
        <SectionCard
          title="Demo Asset Production, Maintenance & Risk Insights"
          subtitle="Cross-source synthetic aggregation for DEMO-M01 through DEMO-M06 (is_synthetic=True)"
          className="xl:col-span-7"
        >
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="text-slate-400 uppercase border-b border-slate-800">
                <tr>
                  <th className="py-2 px-2">Asset</th>
                  <th className="py-2 px-2">Line / Model</th>
                  <th className="py-2 px-2">Eff % / DT</th>
                  <th className="py-2 px-2">Max Vib / Temp</th>
                  <th className="py-2 px-2">Failures (PdM/AI4I)</th>
                  <th className="py-2 px-2">Risk Score</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {machine_insights.map((m) => (
                  <tr
                    key={m.demo_asset_id}
                    onClick={() => {
                      if (early_warning_scenarios?.[m.demo_asset_id]) {
                        setActiveAsset(m.demo_asset_id);
                      }
                    }}
                    className={`hover:bg-slate-800/40 ${
                      early_warning_scenarios?.[m.demo_asset_id] ? 'cursor-pointer' : ''
                    } ${activeAsset === m.demo_asset_id ? 'bg-cyan-500/10' : ''}`}
                  >
                    <td className="py-2.5 px-2 font-semibold text-cyan-300">
                      {m.demo_asset_id}
                      {m.high_risk_flag && (
                        <span className="ml-1.5 text-[10px] px-1.5 py-0.5 rounded bg-rose-500/20 text-rose-300">
                          HIGH RISK
                        </span>
                      )}
                    </td>
                    <td className="py-2.5 px-2 text-slate-300">
                      {m.line_id} • {m.model} ({m.age_years}y)
                    </td>
                    <td className="py-2.5 px-2">
                      {m.production_efficiency_pct}% / {m.total_downtime_minutes}m
                    </td>
                    <td className="py-2.5 px-2 font-mono">
                      {m.max_vibration} / {m.max_process_temp_k}K
                    </td>
                    <td className="py-2.5 px-2 font-mono">
                      {m.pdm_failures} / {m.ai4i_failures} ({m.pdm_maint_events} maint)
                    </td>
                    <td className="py-2.5 px-2 flex items-center gap-2">
                      <span className="font-mono font-semibold">{m.operational_risk_score}</span>
                      <RiskBadge level={m.risk_level} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </SectionCard>

        <SectionCard
          title="Schema & Ingestion Validation Summary"
          subtitle="All 9 CSV files from production_disruption_demo_dataset"
          className="xl:col-span-5"
        >
          <div className="overflow-x-auto max-h-72">
            <table className="w-full text-xs text-left">
              <thead className="text-slate-400 uppercase border-b border-slate-800">
                <tr>
                  <th className="py-2 px-2">File</th>
                  <th className="py-2 px-2">Rows × Cols</th>
                  <th className="py-2 px-2">Missing / Dups</th>
                  <th className="py-2 px-2">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {schema_validation.map((s) => (
                  <tr key={s.table_key}>
                    <td className="py-2 px-2 text-slate-200 font-medium">{s.file_name}</td>
                    <td className="py-2 px-2 font-mono text-slate-300">
                      {s.row_count} × {s.column_count}
                    </td>
                    <td className="py-2 px-2 font-mono text-slate-400">
                      {s.missing_cells} / {s.duplicate_rows}
                    </td>
                    <td className="py-2 px-2">
                      <span className="px-2 py-0.5 rounded-full text-[10px] bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
                        {s.schema_valid && s.all_records_synthetic ? 'VALID (SYNTHETIC)' : 'CHECK'}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </SectionCard>
      </div>

      {activeScenario && (
        <SectionCard
          title={`Early Warning Scenario Walkthrough: ${activeAsset}`}
          subtitle="Multi-source synthetic timeline across telemetry, maintenance, errors, failures, and shift operations"
          action={
            <div className="flex gap-2">
              {['DEMO-M03', 'DEMO-M06'].map((id) => (
                <button
                  key={id}
                  onClick={() => setActiveAsset(id)}
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold border transition-colors ${
                    activeAsset === id
                      ? 'bg-cyan-500/20 border-cyan-500/50 text-cyan-200'
                      : 'bg-slate-950 border-slate-800 text-slate-400 hover:text-slate-200'
                  }`}
                >
                  {id}
                </button>
              ))}
            </div>
          }
        >
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            <div className="lg:col-span-7 h-64">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={activeScenario.telemetry_timeline}>
                  <defs>
                    <linearGradient id="demoVibGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#f43f5e" stopOpacity={0.35} />
                      <stop offset="95%" stopColor="#f43f5e" stopOpacity={0.02} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
                  <XAxis dataKey="timestamp" stroke="#94a3b8" fontSize={11} tickLine={false} />
                  <YAxis stroke="#94a3b8" fontSize={11} tickLine={false} />
                  <Tooltip content={<ChartTooltip />} />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                  <ReferenceLine y={48} stroke="#f43f5e" strokeDasharray="3 3" strokeOpacity={0.5} />
                  <Area type="monotone" dataKey="volt" name="Voltage" stroke="#22d3ee" fill="none" strokeWidth={2} />
                  <Area type="monotone" dataKey="pressure" name="Pressure" stroke="#a78bfa" fill="none" strokeWidth={2} />
                  <Area type="monotone" dataKey="vibration" name="Vibration" stroke="#f43f5e" fill="url(#demoVibGrad)" strokeWidth={2.5} />
                </AreaChart>
              </ResponsiveContainer>
            </div>

            <div className="lg:col-span-5 space-y-3 text-xs">
              <div className="bg-slate-950/80 border border-slate-800 rounded-xl p-3.5 space-y-2">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-slate-200">
                    {activeAsset} Risk & Financial Estimate (Synthetic)
                  </span>
                  <RiskBadge level={activeScenario.risk_profile.risk_level} />
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <div className="bg-slate-900 rounded-lg p-2">
                    <span className="text-slate-400">Risk Score: </span>
                    <strong className="text-rose-300">{activeScenario.risk_profile.operational_risk_score} / 100</strong>
                  </div>
                  <div className="bg-slate-900 rounded-lg p-2">
                    <span className="text-slate-400">Est. Impact: </span>
                    <strong className="text-amber-300">
                      {formatCurrency(activeScenario.business_impact.total_estimated_financial_impact_usd)}
                    </strong>
                  </div>
                </div>
                <p className="text-slate-300">{activeScenario.root_cause_analysis.summary_explanation}</p>
              </div>

              <div className="bg-slate-950/80 border border-slate-800 rounded-xl p-3.5 space-y-1.5">
                <div className="font-semibold text-slate-200">Observed Events & Triggered Actions</div>
                {activeScenario.maintenance_and_failure_events.errors.map((e, i) => (
                  <div key={`e-${i}`} className="text-amber-300">
                    • Error {e.errorID} at {e.timestamp}
                  </div>
                ))}
                {activeScenario.maintenance_and_failure_events.failures.map((f, i) => (
                  <div key={`f-${i}`} className="text-rose-300">
                    • PdM Failure ({f.failure}) at {f.timestamp}
                  </div>
                ))}
                {activeScenario.maintenance_and_failure_events.ai4i_failures.map((af, i) => (
                  <div key={`af-${i}`} className="text-rose-300">
                    • AI4I Heat Dissipation Failure ({af.demo_record_id}, {af.Process_temperature_K}K)
                  </div>
                ))}
                {activeScenario.recommendations.slice(0, 2).map((r) => (
                  <div key={r.action_id} className="text-emerald-300">
                    → {r.title} ({r.recommended_deadline})
                  </div>
                ))}
              </div>
            </div>
          </div>
        </SectionCard>
      )}
    </div>
  );
}
