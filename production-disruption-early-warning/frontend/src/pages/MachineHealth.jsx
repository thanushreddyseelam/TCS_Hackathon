import React, { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { AlertTriangle, Cpu, Wrench } from 'lucide-react';
import {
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
import { useApiData } from '../hooks/useApiData';
import { api } from '../services/api';
import { formatTimestamp, getMachineOperationalStatus } from '../utils/formatters';

export default function MachineHealth({ refreshTick }) {
  const { machineId } = useParams();
  const navigate = useNavigate();

  const { data: listData, loading: listLoading, error: listError, reload } = useApiData(
    () => api.getMachines({ limit: 100 }),
    [refreshTick]
  );

  const machines = listData?.machines || [];
  const activeId = machineId || (machines[0] && machines[0].machine_id) || 'MS_M001';

  const [detail, setDetail] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState(null);

  useEffect(() => {
    if (!activeId) return;
    let cancelled = false;
    setDetailLoading(true);
    setDetailError(null);
    api
      .getMachineDetail(activeId)
      .then((res) => {
        if (!cancelled) setDetail(res);
      })
      .catch((err) => {
        if (!cancelled) setDetailError(err.message);
      })
      .finally(() => {
        if (!cancelled) setDetailLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [activeId, refreshTick]);

  if (listLoading && machines.length === 0) return <LoadingState message="Loading machine inventory..." />;
  if (listError) return <ErrorState message={listError} onRetry={reload} />;

  const statusLabel = detail ? getMachineOperationalStatus(detail) : 'Operational';
  const breaches = detail?.root_cause_analysis?.verified_threshold_breaches || [];

  return (
    <div className="space-y-4">
      <Panel
        title="Machine Health & Telemetry Diagnostics"
        subtitle="Select any asset from the Microsoft PdM telemetry fleet to inspect sensor history and maintenance logs"
        action={
          <div className="flex items-center gap-2 text-xs">
            <label htmlFor="machine-select" className="text-[#A8B4C0]">
              Active Machine:
            </label>
            <select
              id="machine-select"
              value={activeId}
              onChange={(e) => navigate(`/machines/${e.target.value}`)}
              className="bg-[#17212B] border border-[#354452] rounded px-2.5 py-1.5 font-mono text-[#F1F5F9]"
            >
              {machines.map((m) => (
                <option key={m.machine_id} value={m.machine_id}>
                  {m.machine_id} ({m.model} • Risk {m.risk_score})
                </option>
              ))}
            </select>
          </div>
        }
      >
        {detailLoading && !detail ? (
          <LoadingState message={`Loading diagnostics for ${activeId}...`} />
        ) : detailError ? (
          <ErrorState message={detailError} />
        ) : detail ? (
          <div className="space-y-4">
            <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-3">
              <div className="bg-[#2D3D4B] border border-[#354452] rounded p-3">
                <div className="text-[10px] uppercase text-[#A8B4C0]">Machine ID</div>
                <div className="font-mono text-sm font-semibold text-[#5B91C9] mt-1 flex items-center gap-1.5">
                  <Cpu className="w-3.5 h-3.5" /> {detail.machine_id}
                </div>
              </div>
              <div className="bg-[#2D3D4B] border border-[#354452] rounded p-3">
                <div className="text-[10px] uppercase text-[#A8B4C0]">Operating Status</div>
                <div className="mt-1">
                  <StatusBadge value={statusLabel} />
                </div>
              </div>
              <div className="bg-[#2D3D4B] border border-[#354452] rounded p-3">
                <div className="text-[10px] uppercase text-[#A8B4C0]">Risk Score</div>
                <div className="font-mono text-sm font-bold text-[#F1F5F9] mt-1">{detail.risk_score} / 100</div>
              </div>
              <div className="bg-[#2D3D4B] border border-[#354452] rounded p-3">
                <div className="text-[10px] uppercase text-[#A8B4C0]">Voltage</div>
                <div className="font-mono text-sm font-semibold text-[#F1F5F9] mt-1">{detail.volt} V</div>
              </div>
              <div className="bg-[#2D3D4B] border border-[#354452] rounded p-3">
                <div className="text-[10px] uppercase text-[#A8B4C0]">Vibration</div>
                <div className={`font-mono text-sm font-semibold mt-1 ${detail.is_anomaly ? 'text-[#C65353]' : 'text-[#F1F5F9]'}`}>
                  {detail.vibration} RMS
                </div>
              </div>
              <div className="bg-[#2D3D4B] border border-[#354452] rounded p-3">
                <div className="text-[10px] uppercase text-[#A8B4C0]">Pressure</div>
                <div className="font-mono text-sm font-semibold text-[#F1F5F9] mt-1">{detail.pressure} bar</div>
              </div>
              <div className="bg-[#2D3D4B] border border-[#354452] rounded p-3">
                <div className="text-[10px] uppercase text-[#A8B4C0]">Rotational Speed</div>
                <div className="font-mono text-sm font-semibold text-[#F1F5F9] mt-1">{detail.rotate} RPM</div>
              </div>
              <div className="bg-[#2D3D4B] border border-[#354452] rounded p-3">
                <div className="text-[10px] uppercase text-[#A8B4C0]">Temperature</div>
                <div className="font-mono text-xs text-[#A8B4C0] mt-1.5">N/A (PdM source)</div>
              </div>
            </div>

            {breaches.length > 0 && (
              <div className="bg-[#C65353]/10 border border-[#C65353]/40 rounded px-3.5 py-2.5 text-xs text-[#F1F5F9] flex items-start gap-2">
                <AlertTriangle className="w-4 h-4 text-[#C65353] shrink-0 mt-0.5" />
                <div>
                  <span className="font-semibold">Backend-Detected Abnormalities: </span>
                  {breaches.join(' • ')}
                </div>
              </div>
            )}

            <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
              <div className="lg:col-span-8 bg-[#17212B] border border-[#354452] rounded p-3.5">
                <div className="text-xs font-semibold text-[#F1F5F9] mb-2">
                  48-Hour Sensor Telemetry Trends (Voltage, Pressure, Vibration)
                </div>
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={detail.recent_telemetry}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#354452" vertical={false} />
                      <XAxis dataKey="timestamp" stroke="#A8B4C0" fontSize={10} minTickGap={24} tickLine={false} />
                      <YAxis stroke="#A8B4C0" fontSize={10} tickLine={false} />
                      <Tooltip content={<IndustrialTooltip />} />
                      <Legend wrapperStyle={{ fontSize: 11 }} />
                      <Line type="monotone" dataKey="volt" name="Voltage (V)" stroke="#5B91C9" strokeWidth={2} dot={false} />
                      <Line type="monotone" dataKey="pressure" name="Pressure" stroke="#22A06B" strokeWidth={2} dot={false} />
                      <Line type="monotone" dataKey="vibration" name="Vibration (RMS)" stroke="#C65353" strokeWidth={2} dot={false} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="lg:col-span-4 bg-[#17212B] border border-[#354452] rounded p-3.5">
                <div className="text-xs font-semibold text-[#F1F5F9] mb-2">
                  Rotational Speed (RPM) & 24h Failure Prob (%)
                </div>
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart
                      data={detail.recent_telemetry.map((t) => ({
                        ...t,
                        fail_pct: Math.round(Number(t.failure_probability) * 1000) / 10,
                      }))}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke="#354452" vertical={false} />
                      <XAxis dataKey="timestamp" stroke="#A8B4C0" fontSize={10} minTickGap={24} tickLine={false} />
                      <YAxis yAxisId="left" stroke="#A8B4C0" fontSize={10} tickLine={false} />
                      <YAxis yAxisId="right" orientation="right" stroke="#D99A32" fontSize={10} domain={[0, 100]} tickLine={false} />
                      <Tooltip content={<IndustrialTooltip />} />
                      <Legend wrapperStyle={{ fontSize: 11 }} />
                      <Line yAxisId="left" type="monotone" dataKey="rotate" name="RPM" stroke="#5B91C9" strokeWidth={2} dot={false} />
                      <Line yAxisId="right" type="monotone" dataKey="fail_pct" name="Fail Prob %" stroke="#D99A32" strokeWidth={2} dot={false} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="bg-[#17212B] border border-[#354452] rounded p-3.5">
                <div className="text-xs font-semibold text-[#F1F5F9] flex items-center gap-1.5 mb-2">
                  <Wrench className="w-3.5 h-3.5 text-[#5B91C9]" /> Maintenance History
                </div>
                <div className="max-h-40 overflow-y-auto text-xs divide-y divide-[#354452]">
                  {detail.maintenance_history.length === 0 ? (
                    <p className="text-[#A8B4C0] py-3">No maintenance records found.</p>
                  ) : (
                    detail.maintenance_history.map((m, idx) => (
                      <div key={idx} className="py-1.5 flex justify-between">
                        <span className="font-mono text-[#A8B4C0]">{formatTimestamp(m.datetime)}</span>
                        <span className="font-mono text-[#F1F5F9]">{m.comp}</span>
                      </div>
                    ))
                  )}
                </div>
              </div>

              <div className="bg-[#17212B] border border-[#354452] rounded p-3.5">
                <div className="text-xs font-semibold text-[#F1F5F9] mb-2">Recent Failures & Telemetry Errors</div>
                <div className="max-h-40 overflow-y-auto text-xs divide-y divide-[#354452]">
                  {detail.failure_history.map((f, idx) => (
                    <div key={`f-${idx}`} className="py-1.5 flex justify-between">
                      <span className="font-mono text-[#A8B4C0]">{formatTimestamp(f.datetime)}</span>
                      <StatusBadge value={`FAILURE: ${f.failure}`} />
                    </div>
                  ))}
                  {detail.error_history.map((e, idx) => (
                    <div key={`e-${idx}`} className="py-1.5 flex justify-between">
                      <span className="font-mono text-[#A8B4C0]">{formatTimestamp(e.datetime)}</span>
                      <span className="font-mono text-[#D99A32]">{e.errorID}</span>
                    </div>
                  ))}
                  {detail.failure_history.length === 0 && detail.error_history.length === 0 && (
                    <p className="text-[#A8B4C0] py-3">No recent failure or error events recorded.</p>
                  )}
                </div>
              </div>
            </div>
          </div>
        ) : null}
      </Panel>
    </div>
  );
}
