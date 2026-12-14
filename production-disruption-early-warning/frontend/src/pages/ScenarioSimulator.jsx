import React, { useEffect, useState } from 'react';
import { Play } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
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
import { api } from '../services/api';
import { formatCurrency } from '../utils/formatters';

export default function ScenarioSimulator() {
  const [params, setParams] = useState({
    line_id: 'LINE-001',
    machine_id: 'MS_M015',
    process_temperature_k: 312.5,
    vibration_rms: 48.0,
    pressure_bar: 102.0,
    material_availability_pct: 90,
    workforce_availability_pct: 88,
    production_demand_multiplier: 1.1,
    additional_downtime_hours: 2.0,
    hours_since_last_maint: 310,
  });

  const [simResult, setSimResult] = useState(null);
  const [simLoading, setSimLoading] = useState(false);
  const [simError, setSimError] = useState(null);

  const [scenarios, setScenarios] = useState([]);
  const [selectedScenario, setSelectedScenario] = useState(1);
  const [step, setStep] = useState(6);
  const [replayData, setReplayData] = useState(null);

  const executeSimulation = async (payload = params) => {
    setSimLoading(true);
    setSimError(null);
    try {
      const res = await api.runWhatIf(payload);
      setSimResult(res);
    } catch (err) {
      setSimError(err.message);
    } finally {
      setSimLoading(false);
    }
  };

  useEffect(() => {
    executeSimulation(params);
    api.getScenarios().then((r) => setScenarios(r.scenarios || [])).catch(() => {});
    api.replayScenario(1, 6).then(setReplayData).catch(() => {});
  }, []);

  const handleReplay = async (scId, st) => {
    setSelectedScenario(scId);
    setStep(st);
    const res = await api.replayScenario(scId, st);
    setReplayData(res);
  };

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4">
        <Panel
          title="Scenario Simulation Controls"
          subtitle="Adjust operating parameters and click Run Simulation to evaluate ML risk & production impact"
          className="xl:col-span-5"
        >
          <div className="space-y-3 text-xs">
            <div className="grid grid-cols-2 gap-2.5">
              <label className="space-y-1">
                <span className="text-[#A8B4C0]">Production Line</span>
                <input
                  value={params.line_id}
                  onChange={(e) => setParams({ ...params, line_id: e.target.value })}
                  className="w-full bg-[#17212B] border border-[#354452] rounded px-2.5 py-1.5 font-mono text-[#F1F5F9]"
                />
              </label>
              <label className="space-y-1">
                <span className="text-[#A8B4C0]">Target Machine</span>
                <input
                  value={params.machine_id}
                  onChange={(e) => setParams({ ...params, machine_id: e.target.value })}
                  className="w-full bg-[#17212B] border border-[#354452] rounded px-2.5 py-1.5 font-mono text-[#F1F5F9]"
                />
              </label>
            </div>

            {[
              ['process_temperature_k', 'Machine Temperature (K)', 295, 338, 0.5],
              ['vibration_rms', 'Vibration (RMS)', 20, 95, 1],
              ['pressure_bar', 'Pressure (bar)', 60, 160, 1],
              ['material_availability_pct', 'Material Availability (%)', 20, 120, 1],
              ['workforce_availability_pct', 'Workforce Availability (%)', 35, 105, 1],
              ['production_demand_multiplier', 'Production Demand Multiplier (x)', 0.7, 1.7, 0.05],
            ].map(([key, label, min, max, stepVal]) => (
              <div key={key} className="space-y-1">
                <div className="flex justify-between">
                  <span className="text-[#A8B4C0]">{label}</span>
                  <span className="font-mono font-semibold text-[#F1F5F9]">{params[key]}</span>
                </div>
                <input
                  type="range"
                  min={min}
                  max={max}
                  step={stepVal}
                  value={params[key]}
                  onChange={(e) => setParams({ ...params, [key]: Number(e.target.value) })}
                  className="w-full accent-[#5B91C9]"
                />
              </div>
            ))}

            <button
              type="button"
              disabled={simLoading}
              onClick={() => executeSimulation(params)}
              className="w-full py-2 rounded bg-[#5B91C9] hover:bg-[#4A7EB3] disabled:opacity-50 text-[#F1F5F9] font-semibold inline-flex items-center justify-center gap-2"
            >
              <Play className="w-3.5 h-3.5" />
              {simLoading ? 'Running Backend Simulation...' : 'Run Simulation'}
            </button>
          </div>
        </Panel>

        <Panel
          title="Simulation Output & Production Impact"
          subtitle="Computed by backend ML inference, Risk Scoring Engine, and Business Impact Engine"
          className="xl:col-span-7"
        >
          {simError ? (
            <ErrorState message={simError} onRetry={() => executeSimulation(params)} />
          ) : simLoading && !simResult ? (
            <LoadingState message="Executing what-if simulation..." />
          ) : simResult ? (
            <div className="space-y-4 text-xs">
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                <div className="bg-[#17212B] border border-[#354452] rounded p-3">
                  <div className="text-[10px] uppercase text-[#A8B4C0]">Updated Risk Score</div>
                  <div className="font-mono text-lg font-bold text-[#F1F5F9] mt-1">
                    {simResult.risk_profile.operational_risk_score} / 100
                  </div>
                </div>
                <div className="bg-[#17212B] border border-[#354452] rounded p-3">
                  <div className="text-[10px] uppercase text-[#A8B4C0]">Risk Category</div>
                  <div className="mt-1.5">
                    <StatusBadge value={simResult.risk_profile.risk_level} />
                  </div>
                </div>
                <div className="bg-[#17212B] border border-[#354452] rounded p-3">
                  <div className="text-[10px] uppercase text-[#A8B4C0]">Disruption Prob</div>
                  <div className="font-mono text-lg font-bold text-[#D99A32] mt-1">
                    {(simResult.disruption_probability * 100).toFixed(1)}%
                  </div>
                </div>
                <div className="bg-[#17212B] border border-[#354452] rounded p-3">
                  <div className="text-[10px] uppercase text-[#A8B4C0]">Est. Impact</div>
                  <div className="font-mono text-lg font-bold text-[#C65353] mt-1">
                    {formatCurrency(simResult.business_impact.total_estimated_financial_impact_usd)}
                  </div>
                </div>
              </div>

              <div className="bg-[#17212B] border border-[#354452] rounded p-3 h-32">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={[
                      {
                        metric: 'Production Units',
                        Planned: simResult.baseline_planned_quantity,
                        Projected: simResult.projected_production_quantity,
                      },
                    ]}
                    layout="vertical"
                    margin={{ left: 20, right: 20 }}
                  >
                    <XAxis type="number" stroke="#A8B4C0" fontSize={10} />
                    <YAxis type="category" dataKey="metric" stroke="#F1F5F9" fontSize={10} width={110} />
                    <Tooltip content={<IndustrialTooltip />} />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <Bar dataKey="Planned" fill="#354452" barSize={14} />
                    <Bar dataKey="Projected" fill="#5B91C9" barSize={14} />
                  </BarChart>
                </ResponsiveContainer>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                <div className="bg-[#17212B] border border-[#354452] rounded p-3 space-y-1.5">
                  <div className="text-[11px] font-semibold uppercase text-[#A8B4C0]">Influencing Factors</div>
                  <p className="text-[#F1F5F9]">{simResult.root_cause_analysis.summary_explanation}</p>
                  <div className="text-[#A8B4C0] pt-1 font-mono">
                    Projected Downtime: {simResult.projected_downtime_hours}h • Delay Est:{' '}
                    {simResult.business_impact.estimated_delivery_delay_days}d
                  </div>
                </div>

                <div className="bg-[#17212B] border border-[#354452] rounded p-3 space-y-1.5">
                  <div className="text-[11px] font-semibold uppercase text-[#A8B4C0]">
                    Recommended Preventive Actions
                  </div>
                  {simResult.recommendations.map((r) => (
                    <div key={r.action_id} className="flex items-center justify-between gap-2 border-b border-[#354452] pb-1 last:border-0">
                      <span className="text-[#F1F5F9]">{r.title}</span>
                      <StatusBadge value={r.priority} />
                    </div>
                  ))}
                </div>
              </div>
            </div>
          ) : null}
        </Panel>
      </div>

      {replayData && (
        <Panel
          title="Preset Disruption Scenario Replay (Synthetic Demonstration)"
          subtitle="Select a scenario and scrub timeline progression to inspect multi-factor escalation"
          action={
            <div className="flex items-center gap-2 text-xs">
              <span className="font-mono text-[#A8B4C0]">Step T+{step * 10}m</span>
              <input
                type="range"
                min="1"
                max="10"
                value={step}
                onChange={(e) => handleReplay(selectedScenario, Number(e.target.value))}
                className="accent-[#5B91C9]"
              />
            </div>
          }
        >
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-2 mb-4">
            {scenarios.map((sc) => (
              <button
                key={sc.scenario_id}
                type="button"
                onClick={() => handleReplay(sc.scenario_id, step)}
                className={`text-left p-2.5 rounded border text-xs ${
                  selectedScenario === sc.scenario_id
                    ? 'bg-[#2D3D4B] border-[#5B91C9] text-[#F1F5F9]'
                    : 'bg-[#17212B] border-[#354452] text-[#A8B4C0] hover:text-[#F1F5F9]'
                }`}
              >
                <div className="font-mono text-[10px] text-[#5B91C9]">SCENARIO {sc.scenario_id}</div>
                <div className="font-semibold text-[#F1F5F9] truncate">{sc.name}</div>
              </button>
            ))}
          </div>

          <div className="h-52">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={replayData.trajectory}>
                <CartesianGrid strokeDasharray="3 3" stroke="#354452" vertical={false} />
                <XAxis dataKey="step" stroke="#A8B4C0" fontSize={11} tickLine={false} />
                <YAxis stroke="#A8B4C0" fontSize={11} tickLine={false} />
                <Tooltip content={<IndustrialTooltip />} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Line type="monotone" dataKey="risk_score" name="Risk Score" stroke="#C65353" strokeWidth={2} />
                <Line type="monotone" dataKey="vibration_rms" name="Vibration (RMS)" stroke="#D99A32" strokeWidth={2} />
                <Line type="monotone" dataKey="temperature_k" name="Temp (K)" stroke="#5B91C9" strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Panel>
      )}
    </div>
  );
}
