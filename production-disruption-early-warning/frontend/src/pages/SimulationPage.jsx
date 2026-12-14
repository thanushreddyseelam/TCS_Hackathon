import React, { useEffect, useState } from 'react';
import { Pause, Play, Sliders, Sparkles } from 'lucide-react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../api/client';
import { ChartTooltip, LoadingState, RiskBadge, SectionCard, formatCurrency } from '../components/ui';

export default function SimulationPage() {
  const [scenarios, setScenarios] = useState([]);
  const [selectedScenario, setSelectedScenario] = useState(1);
  const [step, setStep] = useState(6);
  const [autoPlay, setAutoPlay] = useState(false);
  const [replayData, setReplayData] = useState(null);

  const [whatIfParams, setWhatIfParams] = useState({
    line_id: 'LINE-001',
    machine_id: 'MS_M015',
    additional_downtime_hours: 2.0,
    workforce_availability_pct: 88,
    material_availability_pct: 90,
    production_demand_multiplier: 1.1,
    process_temperature_k: 312.5,
    vibration_rms: 48.0,
    hours_since_last_maint: 310,
  });
  const [whatIfResult, setWhatIfResult] = useState(null);

  useEffect(() => {
    api.getScenarios().then((res) => setScenarios(res.scenarios || []));
    api.replayScenario(1, 6).then(setReplayData);
    api.runWhatIf(whatIfParams).then(setWhatIfResult);
  }, []);

  const triggerReplay = async (scId, st) => {
    setSelectedScenario(scId);
    setStep(st);
    const res = await api.replayScenario(scId, st);
    setReplayData(res);
  };

  useEffect(() => {
    if (!autoPlay) return undefined;
    const timer = setInterval(() => {
      setStep((prev) => {
        const next = prev >= 10 ? 1 : prev + 1;
        api.replayScenario(selectedScenario, next).then(setReplayData);
        return next;
      });
    }, 1200);
    return () => clearInterval(timer);
  }, [autoPlay, selectedScenario]);

  const triggerWhatIf = async (nextParams) => {
    setWhatIfParams(nextParams);
    const res = await api.runWhatIf(nextParams);
    setWhatIfResult(res);
  };

  if (!replayData || !whatIfResult) {
    return <LoadingState label="Initializing What-If & Demo Scenario Engine..." />;
  }

  const outputCompareData = [
    {
      label: 'Shift Production (Units)',
      Baseline: whatIfResult.baseline_planned_quantity,
      Projected: whatIfResult.projected_production_quantity,
    },
  ];

  return (
    <div className="space-y-6">
      <SectionCard
        title="Live Hackathon Demo Scenario Replay (Synthetic & Historical Replay)"
        subtitle="Select a disruption scenario and use Auto-Play or the timeline slider to observe dynamic ML risk escalation"
        action={
          <div className="flex items-center gap-3 text-xs">
            <button
              type="button"
              onClick={() => setAutoPlay((v) => !v)}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border font-medium transition-colors ${
                autoPlay
                  ? 'bg-rose-500/20 border-rose-500/40 text-rose-200'
                  : 'bg-cyan-500/15 border-cyan-500/40 text-cyan-200 hover:bg-cyan-500/25'
              }`}
            >
              {autoPlay ? <Pause className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5" />}
              {autoPlay ? 'Pause' : 'Auto-Play'}
            </button>
            <span className="text-slate-300 font-mono tabular-nums w-20">T+{step * 10}m</span>
            <input
              type="range"
              min="1"
              max="10"
              value={step}
              onChange={(e) => {
                setAutoPlay(false);
                triggerReplay(selectedScenario, Number(e.target.value));
              }}
              className="accent-cyan-400"
            />
          </div>
        }
      >
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-2.5 mb-5">
          {scenarios.map((sc) => (
            <button
              key={sc.scenario_id}
              onClick={() => triggerReplay(sc.scenario_id, step)}
              className={`text-left p-3 rounded-xl border text-xs transition-all duration-150 ${
                selectedScenario === sc.scenario_id
                  ? 'bg-cyan-500/15 border-cyan-500/50 text-cyan-100 shadow-md shadow-cyan-500/10'
                  : 'bg-slate-950/60 border-slate-800 text-slate-300 hover:border-slate-700'
              }`}
            >
              <div className="flex items-center justify-between mb-1">
                <span className="font-mono text-[10px] text-cyan-400">SCENARIO {sc.scenario_id}</span>
                <Play className="w-3 h-3 text-cyan-400" />
              </div>
              <div className="font-semibold line-clamp-1">{sc.name}</div>
              <div className="text-[11px] text-slate-400 mt-0.5 line-clamp-2">{sc.category}</div>
            </button>
          ))}
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-center">
          <div className="lg:col-span-7 h-64">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={replayData.trajectory}>
                <defs>
                  <linearGradient id="riskTrajGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#f43f5e" stopOpacity={0.4} />
                    <stop offset="95%" stopColor="#f43f5e" stopOpacity={0.02} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
                <XAxis dataKey="step" stroke="#94a3b8" fontSize={11} tickLine={false} />
                <YAxis stroke="#94a3b8" fontSize={11} tickLine={false} />
                <Tooltip content={<ChartTooltip />} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <ReferenceLine y={60} stroke="#f97316" strokeDasharray="3 3" strokeOpacity={0.5} />
                <Area
                  type="monotone"
                  dataKey="risk_score"
                  name="Risk Score (0-100)"
                  stroke="#f43f5e"
                  fill="url(#riskTrajGrad)"
                  strokeWidth={2.5}
                />
                <Area type="monotone" dataKey="vibration_rms" name="Vibration (RMS)" stroke="#f59e0b" fill="none" strokeWidth={2} />
                <Area type="monotone" dataKey="temperature_k" name="Proc Temp (K)" stroke="#22d3ee" fill="none" strokeWidth={2} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
          <div className="lg:col-span-5 bg-slate-950/80 border border-slate-800 rounded-xl p-4 space-y-3 text-xs">
            <div className="flex items-center justify-between">
              <span className="font-semibold text-slate-200 flex items-center gap-1.5">
                <Sparkles className="w-4 h-4 text-cyan-400" /> {replayData.scenario?.name}
              </span>
              <RiskBadge level={replayData.risk_profile.risk_level} />
            </div>
            <p className="text-slate-400">{replayData.scenario?.description}</p>
            <div className="grid grid-cols-2 gap-2 pt-1">
              <div className="bg-slate-900 rounded-lg p-2.5">
                <div className="text-slate-400">Dynamic Risk</div>
                <div className="text-base font-bold text-rose-400 tabular-nums">
                  {replayData.risk_profile.operational_risk_score} / 100
                </div>
              </div>
              <div className="bg-slate-900 rounded-lg p-2.5">
                <div className="text-slate-400">Est. Financial Impact</div>
                <div className="text-base font-bold text-amber-300 tabular-nums">
                  {formatCurrency(replayData.business_impact.total_estimated_financial_impact_usd)}
                </div>
              </div>
            </div>
            <div className="text-emerald-300">
              <strong>Top Action:</strong> {replayData.recommendations?.[0]?.title}
            </div>
          </div>
        </div>
      </SectionCard>

      <SectionCard
        title="Interactive What-If Disruption Simulator"
        subtitle="Adjust plant parameters below to evaluate live ML probability, output loss, downtime, and financial impact"
      >
        <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
          <div className="xl:col-span-5 space-y-4 text-xs">
            <div className="grid grid-cols-2 gap-3">
              <label className="space-y-1">
                <span className="text-slate-400">Target Line</span>
                <input
                  value={whatIfParams.line_id}
                  onChange={(e) => triggerWhatIf({ ...whatIfParams, line_id: e.target.value })}
                  className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-1.5 text-slate-100"
                />
              </label>
              <label className="space-y-1">
                <span className="text-slate-400">Target Machine</span>
                <input
                  value={whatIfParams.machine_id}
                  onChange={(e) => triggerWhatIf({ ...whatIfParams, machine_id: e.target.value })}
                  className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-1.5 text-slate-100"
                />
              </label>
            </div>

            {[
              ['additional_downtime_hours', 'Additional Machine Downtime (hrs)', 0, 24, 0.5],
              ['workforce_availability_pct', 'Workforce Availability (%)', 40, 105, 1],
              ['material_availability_pct', 'Material Availability (%)', 25, 120, 1],
              ['production_demand_multiplier', 'Production Demand Multiplier (x)', 0.7, 1.6, 0.05],
              ['process_temperature_k', 'Process Temperature (K)', 300, 332, 0.5],
              ['vibration_rms', 'Machine Vibration (RMS)', 25, 90, 1],
            ].map(([key, label, min, max, stepSize]) => (
              <div key={key} className="space-y-1">
                <div className="flex justify-between">
                  <span className="text-slate-300 flex items-center gap-1.5">
                    <Sliders className="w-3 h-3 text-cyan-400" /> {label}
                  </span>
                  <span className="font-mono font-semibold text-cyan-300 tabular-nums">{whatIfParams[key]}</span>
                </div>
                <input
                  type="range"
                  min={min}
                  max={max}
                  step={stepSize}
                  value={whatIfParams[key]}
                  onChange={(e) => triggerWhatIf({ ...whatIfParams, [key]: Number(e.target.value) })}
                  className="w-full accent-cyan-400"
                />
              </div>
            ))}
          </div>

          <div className="xl:col-span-7 space-y-4">
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-center">
              <div className="bg-slate-950 border border-slate-800 rounded-xl p-3">
                <div className="text-[11px] text-slate-400">Disruption Prob</div>
                <div className="text-xl font-bold text-rose-400 mt-1 tabular-nums">
                  {(whatIfResult.disruption_probability * 100).toFixed(1)}%
                </div>
              </div>
              <div className="bg-slate-950 border border-slate-800 rounded-xl p-3">
                <div className="text-[11px] text-slate-400">Operational Risk</div>
                <div className="text-xl font-bold text-amber-300 mt-1 tabular-nums">
                  {whatIfResult.risk_profile.operational_risk_score} / 100
                </div>
              </div>
              <div className="bg-slate-950 border border-slate-800 rounded-xl p-3">
                <div className="text-[11px] text-slate-400">Projected Output</div>
                <div className="text-xl font-bold text-cyan-300 mt-1 tabular-nums">
                  {whatIfResult.projected_production_quantity.toLocaleString()}
                </div>
                <div className="text-[10px] text-slate-500">
                  vs {whatIfResult.baseline_planned_quantity.toLocaleString()} plan
                </div>
              </div>
              <div className="bg-slate-950 border border-slate-800 rounded-xl p-3">
                <div className="text-[11px] text-slate-400">Est. Total Impact</div>
                <div className="text-xl font-bold text-rose-300 mt-1 tabular-nums">
                  {formatCurrency(whatIfResult.business_impact.total_estimated_financial_impact_usd)}
                </div>
              </div>
            </div>

            <div className="bg-slate-950/75 border border-slate-800 rounded-xl p-3 h-32">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={outputCompareData} layout="vertical" margin={{ left: 20, right: 20 }}>
                  <XAxis type="number" stroke="#94a3b8" fontSize={10} />
                  <YAxis type="category" dataKey="label" stroke="#cbd5e1" fontSize={10} width={120} />
                  <Tooltip content={<ChartTooltip />} />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                  <Bar dataKey="Baseline" fill="#334155" radius={[0, 4, 4, 0]} barSize={14} />
                  <Bar dataKey="Projected" fill="#22d3ee" radius={[0, 4, 4, 0]} barSize={14} />
                </BarChart>
              </ResponsiveContainer>
            </div>

            <div className="bg-slate-950/75 border border-slate-800 rounded-xl p-4 text-xs space-y-2">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-slate-200">
                  Projected Downtime: {whatIfResult.projected_downtime_hours} hrs • Delivery Delay Risk:{' '}
                  {whatIfResult.business_impact.estimated_delivery_delay_days} days
                </span>
                <RiskBadge level={whatIfResult.risk_profile.risk_level} />
              </div>
              <p className="text-slate-300">{whatIfResult.root_cause_analysis.summary_explanation}</p>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 pt-2 text-[11px] text-slate-400">
                <div>
                  Prod Loss:{' '}
                  <strong className="text-slate-200">
                    {formatCurrency(whatIfResult.business_impact.production_cost_impact_usd)}
                  </strong>
                </div>
                <div>
                  Scrap/Rework:{' '}
                  <strong className="text-slate-200">
                    {formatCurrency(whatIfResult.business_impact.scrap_and_rework_cost_usd)}
                  </strong>
                </div>
                <div>
                  Material Deficit:{' '}
                  <strong className="text-slate-200">
                    {formatCurrency(whatIfResult.business_impact.material_shortage_impact_usd)}
                  </strong>
                </div>
                <div>
                  Overtime:{' '}
                  <strong className="text-slate-200">
                    {formatCurrency(whatIfResult.business_impact.overtime_cost_usd)}
                  </strong>
                </div>
              </div>
            </div>

            <div className="bg-slate-950/75 border border-slate-800 rounded-xl p-4 text-xs space-y-2">
              <div className="font-semibold text-slate-200">Recommended Preventive Interventions</div>
              {whatIfResult.recommendations.map((rec) => (
                <div
                  key={rec.action_id}
                  className="flex items-center justify-between border-b border-slate-800/60 pb-1.5 last:border-0"
                >
                  <span className="text-slate-300">{rec.title}</span>
                  <RiskBadge level={rec.priority} />
                </div>
              ))}
            </div>
          </div>
        </div>
      </SectionCard>
    </div>
  );
}
