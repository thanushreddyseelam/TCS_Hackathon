import React, { useEffect, useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  Activity,
  AlertOctagon,
  CheckCircle2,
  Clock,
  Cpu,
  Database,
  Search,
  ShieldCheck,
  UploadCloud,
} from 'lucide-react';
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
import { EmptyState, ErrorState, LoadingState } from '../components/common/DataStates';
import Panel from '../components/common/Panel';
import StatusBadge from '../components/common/StatusBadge';
import { api } from '../services/api';
import { formatCurrency, formatNumber, formatTimestamp } from '../utils/formatters';

const LINE_COLORS = ['#5B91C9', '#D99A32', '#C65353', '#22A06B'];

export default function AnomalyDetection({ refreshTick }) {
  const [searchParams, setSearchParams] = useSearchParams();
  const initialDs = searchParams.get('datasetId') || '';

  const [selectedDatasetId, setSelectedDatasetId] = useState(initialDs);
  const [overview, setOverview] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const [severityFilter, setSeverityFilter] = useState('ALL');
  const [searchTerm, setSearchTerm] = useState('');
  const [selectedAlertId, setSelectedAlertId] = useState(null);
  const [selectedMachineId, setSelectedMachineId] = useState('');

  const [uploading, setUploading] = useState(false);
  const [uploadFile, setUploadFile] = useState(null);
  const [uploadMsg, setUploadMsg] = useState(null);

  const loadReport = async (dsId = selectedDatasetId) => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getAnomalyOverview(dsId || undefined);
      setOverview(res);
      setSelectedDatasetId(res.selected_dataset_id);

      const events = res.report?.anomaly_events || [];
      const machines = res.report?.machine_summaries || [];
      if (events.length > 0) {
        setSelectedAlertId(events[0].alert_id);
        setSelectedMachineId(events[0].machine_id);
      } else {
        setSelectedAlertId(null);
        setSelectedMachineId(machines[0]?.machine_id || '');
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadReport(initialDs || selectedDatasetId);
  }, [refreshTick]);

  const handleDatasetSwitch = (nextId) => {
    setSelectedDatasetId(nextId);
    setSearchParams(nextId ? { datasetId: nextId } : {});
    loadReport(nextId);
  };

  const handleUploadSubmit = async (e) => {
    e.preventDefault();
    if (!uploadFile) return;
    setUploading(true);
    setUploadMsg(null);
    setError(null);
    try {
      const res = await api.analyzeAnomalyCsv(uploadFile, uploadFile.name.replace(/\.csv$/i, ''), true);
      setOverview({
        available_sources: res.available_sources,
        selected_dataset_id: res.dataset_id,
        report: res.report,
      });
      setSelectedDatasetId(res.dataset_id);
      setSearchParams({ datasetId: res.dataset_id });
      const evs = res.report?.anomaly_events || [];
      setSelectedAlertId(evs[0]?.alert_id || null);
      setSelectedMachineId(evs[0]?.machine_id || res.report?.machine_summaries?.[0]?.machine_id || '');
      setUploadFile(null);
      setUploadMsg(`Analyzed "${res.dataset_name}" — ${res.report.summary.abnormal_events_detected} abnormal event(s) found.`);
    } catch (err) {
      setError(err.message);
    } finally {
      setUploading(false);
    }
  };

  const handleSampleRun = async (kind) => {
    setUploading(true);
    setUploadMsg(null);
    setError(null);
    try {
      const csvText = await api.getAnomalySampleCsvText(kind);
      const label = kind === 'healthy' ? 'Sample Healthy Timeline CSV' : 'Sample Abnormal Timeline CSV';
      const file = new File([csvText], `sample_${kind}_timeline.csv`, { type: 'text/csv' });
      const res = await api.analyzeAnomalyCsv(file, label, true);
      setOverview({
        available_sources: res.available_sources,
        selected_dataset_id: res.dataset_id,
        report: res.report,
      });
      setSelectedDatasetId(res.dataset_id);
      setSearchParams({ datasetId: res.dataset_id });
      const evs = res.report?.anomaly_events || [];
      setSelectedAlertId(evs[0]?.alert_id || null);
      setSelectedMachineId(evs[0]?.machine_id || res.report?.machine_summaries?.[0]?.machine_id || '');
      setUploadMsg(
        kind === 'healthy'
          ? `Checked "${label}" — 0 disruptions found (all machines healthy).`
          : `Checked "${label}" — detected exact trigger timestamps and root causes.`
      );
    } catch (err) {
      setError(err.message);
    } finally {
      setUploading(false);
    }
  };

  const report = overview?.report;
  const summary = report?.summary;
  const allEvents = report?.anomaly_events || [];
  const machineSummaries = report?.machine_summaries || [];
  const machineTimelines = report?.machine_timelines || {};

  const filteredEvents = useMemo(() => {
    return allEvents.filter((ev) => {
      const matchSev = severityFilter === 'ALL' || ev.severity === severityFilter;
      const q = searchTerm.trim().toLowerCase();
      const matchSearch =
        !q ||
        ev.machine_id.toLowerCase().includes(q) ||
        ev.abnormal_activity.toLowerCase().includes(q) ||
        ev.major_contributing_factor.label.toLowerCase().includes(q) ||
        ev.production_line.toLowerCase().includes(q);
      return matchSev && matchSearch;
    });
  }, [allEvents, severityFilter, searchTerm]);

  const selectedEvent = useMemo(
    () => allEvents.find((e) => e.alert_id === selectedAlertId) || filteredEvents[0] || null,
    [allEvents, filteredEvents, selectedAlertId]
  );

  const activeMachineKey = selectedMachineId || selectedEvent?.machine_id || machineSummaries[0]?.machine_id || '';
  const activeTimelineObj = machineTimelines[activeMachineKey] || null;

  const timelineChartRows = useMemo(() => {
    if (!activeTimelineObj?.timeline) return [];
    const metrics = (activeTimelineObj.metrics_available || []).slice(0, 3);
    return activeTimelineObj.timeline.map((pt) => {
      const row = { time: pt.timestamp, status: pt.status };
      metrics.forEach((m) => {
        row[m] = pt.readings?.[m] ?? null;
      });
      return row;
    });
  }, [activeTimelineObj]);

  const chartMetrics = (activeTimelineObj?.metrics_available || []).slice(0, 3);

  if (loading && !overview) return <LoadingState message="Analyzing manufacturing timelines and anomalies..." />;
  if (error && !overview) return <ErrorState message={error} onRetry={() => loadReport()} />;

  return (
    <div className="space-y-4">
      {/* Dataset Source Switcher & Direct CSV Upload Bar */}
      <Panel
        title="Intelligent Anomaly Detection & Exact Trigger-Time Analysis"
        subtitle="Answers WHEN an anomaly started, WHERE it happened, WHAT caused it, and WHY the alert fired"
        action={
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <button
              type="button"
              disabled={uploading}
              onClick={() => handleSampleRun('abnormal')}
              className="px-2.5 py-1.5 rounded bg-[#C65353]/20 hover:bg-[#C65353]/30 border border-[#C65353]/50 text-[#F2A2A2] font-medium"
            >
              Test Abnormal CSV
            </button>
            <button
              type="button"
              disabled={uploading}
              onClick={() => handleSampleRun('healthy')}
              className="px-2.5 py-1.5 rounded bg-[#22A06B]/20 hover:bg-[#22A06B]/30 border border-[#22A06B]/50 text-[#52C493] font-medium"
            >
              Test Healthy CSV
            </button>
          </div>
        }
      >
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-3 items-center text-xs">
          <div className="lg:col-span-6 flex items-center gap-2">
            <Database className="w-4 h-4 text-[#5B91C9] shrink-0" />
            <select
              aria-label="Select dataset for anomaly analysis"
              value={selectedDatasetId}
              onChange={(e) => handleDatasetSwitch(e.target.value)}
              className="w-full bg-[#17212B] border border-[#354452] rounded px-3 py-1.5 text-[#F1F5F9]"
            >
              {(overview?.available_sources || []).map((src) => (
                <option key={src.dataset_id} value={src.dataset_id}>
                  {src.label}
                </option>
              ))}
            </select>
          </div>

          <form onSubmit={handleUploadSubmit} className="lg:col-span-6 flex flex-wrap sm:flex-nowrap items-center gap-2">
            <label className="flex-1 flex items-center gap-2 px-3 py-1.5 rounded bg-[#17212B] border border-dashed border-[#354452] hover:border-[#5B91C9] cursor-pointer text-[#A8B4C0] truncate">
              <UploadCloud className="w-4 h-4 text-[#5B91C9] shrink-0" />
              <span className="truncate">{uploadFile ? uploadFile.name : 'Upload any manufacturing .CSV...'}</span>
              <input
                type="file"
                accept=".csv"
                className="hidden"
                onChange={(e) => setUploadFile(e.target.files?.[0] || null)}
              />
            </label>
            <button
              type="submit"
              disabled={!uploadFile || uploading}
              className="px-3.5 py-1.5 rounded bg-[#5B91C9] hover:bg-[#4A7EB3] disabled:opacity-50 text-[#F1F5F9] font-semibold whitespace-nowrap"
            >
              {uploading ? 'Analyzing...' : 'Detect Anomalies'}
            </button>
          </form>
        </div>

        {uploadMsg && (
          <div className="mt-2.5 bg-[#22A06B]/15 border border-[#22A06B]/40 text-[#52C493] px-3 py-1.5 rounded text-xs flex items-center gap-1.5">
            <CheckCircle2 className="w-4 h-4 shrink-0" />
            <span>{uploadMsg}</span>
          </div>
        )}
        {error && (
          <div className="mt-2.5 bg-[#C65353]/15 border border-[#C65353]/40 text-[#E58A8A] px-3 py-1.5 rounded text-xs">
            {error}
          </div>
        )}
      </Panel>

      {/* 5 Summary Cards */}
      {summary && (
        <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
          <div className="gloss-card rounded p-3">
            <div className="text-[11px] uppercase text-[#A8B4C0]">Total Records Analyzed</div>
            <div className="font-mono text-xl font-bold text-[#F1F5F9] mt-1">
              {formatNumber(summary.total_records)}
            </div>
            <div className="text-[11px] text-[#A8B4C0] mt-0.5 truncate">{report.dataset_name}</div>
          </div>

          <div className="gloss-card rounded p-3">
            <div className="text-[11px] uppercase text-[#A8B4C0]">Machines Monitored</div>
            <div className="font-mono text-xl font-bold text-[#5B91C9] mt-1">
              {summary.machines_monitored}
            </div>
            <div className="text-[11px] text-[#A8B4C0] mt-0.5">Chronological tracking</div>
          </div>

          <div className="gloss-card rounded p-3">
            <div className="text-[11px] uppercase text-[#A8B4C0]">Abnormal Events Detected</div>
            <div
              className={`font-mono text-xl font-bold mt-1 ${
                summary.abnormal_events_detected > 0 ? 'text-[#D99A32]' : 'text-[#22A06B]'
              }`}
            >
              {summary.abnormal_events_detected}
            </div>
            <div className="text-[11px] text-[#A8B4C0] mt-0.5">Exact dataset trigger times</div>
          </div>

          <div className="gloss-card rounded p-3">
            <div className="text-[11px] uppercase text-[#A8B4C0]">Critical Alerts</div>
            <div
              className={`font-mono text-xl font-bold mt-1 ${
                summary.critical_alerts > 0 ? 'text-[#C65353]' : 'text-[#22A06B]'
              }`}
            >
              {summary.critical_alerts}
            </div>
            <div className="text-[11px] text-[#A8B4C0] mt-0.5">{summary.high_alerts} High alerts</div>
          </div>

          <div className="gloss-card rounded p-3">
            <div className="text-[11px] uppercase text-[#A8B4C0]">Machines Operating Normally</div>
            <div className="font-mono text-xl font-bold text-[#22A06B] mt-1">
              {summary.machines_operating_normally} / {summary.machines_monitored}
            </div>
            <div className="text-[11px] text-[#A8B4C0] mt-0.5">
              Status: <span className="font-mono text-[#F1F5F9]">{summary.overall_status}</span>
            </div>
          </div>
        </div>
      )}

      {/* Healthy Dataset Banner when 0 abnormal events */}
      {summary && summary.abnormal_events_detected === 0 && (
        <div className="bg-[#22A06B]/15 border border-[#22A06B]/50 rounded p-3.5 text-xs flex items-center gap-3">
          <ShieldCheck className="w-5 h-5 text-[#22A06B] shrink-0" />
          <div>
            <div className="font-semibold text-[#F1F5F9]">
              Healthy Dataset Confirmed — Zero Abnormal Disruptions Detected
            </div>
            <div className="text-[#A8B4C0] mt-0.5">
              All {summary.total_records} records across {summary.machines_monitored} machine(s) stayed within normal historical baselines. No fabricated alerts were generated.
            </div>
          </div>
        </div>
      )}

      {/* Anomaly Table */}
      <Panel
        title="Detected Abnormal Events"
        subtitle="Click any row to inspect exact trigger timestamps, baseline comparison, and root cause report"
        action={
          <div className="flex flex-wrap gap-2 text-xs">
            <div className="relative">
              <Search className="w-3.5 h-3.5 text-[#A8B4C0] absolute left-2.5 top-2" />
              <input
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                placeholder="Filter machine or cause..."
                className="bg-[#17212B] border border-[#354452] rounded pl-7 pr-2.5 py-1 text-[#F1F5F9]"
              />
            </div>
            <select
              value={severityFilter}
              onChange={(e) => setSeverityFilter(e.target.value)}
              className="bg-[#17212B] border border-[#354452] rounded px-2.5 py-1 text-[#F1F5F9]"
            >
              <option value="ALL">All Severities</option>
              <option value="CRITICAL">Critical</option>
              <option value="HIGH">High</option>
              <option value="MEDIUM">Medium</option>
              <option value="LOW">Low</option>
            </select>
          </div>
        }
      >
        {filteredEvents.length === 0 ? (
          <EmptyState
            title="No abnormal events detected"
            description="Selected machines are operating within normal baseline limits."
          />
        ) : (
          <div className="overflow-x-auto max-h-72">
            <table className="w-full text-xs text-left">
              <thead className="bg-[#2D3D4B] text-[#A8B4C0] uppercase text-[11px] border-b border-[#354452] sticky top-0">
                <tr>
                  <th className="py-2 px-2.5">Machine</th>
                  <th className="py-2 px-2.5">Abnormal Activity</th>
                  <th className="py-2 px-2.5">Trigger Time (Dataset)</th>
                  <th className="py-2 px-2.5">Severity</th>
                  <th className="py-2 px-2.5">Major Cause</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#354452]">
                {filteredEvents.map((ev) => {
                  const isSel = selectedEvent?.alert_id === ev.alert_id;
                  return (
                    <tr
                      key={ev.alert_id}
                      onClick={() => {
                        setSelectedAlertId(ev.alert_id);
                        setSelectedMachineId(ev.machine_id);
                      }}
                      className={`cursor-pointer transition-colors ${
                        isSel ? 'bg-[#2D3D4B]' : 'hover:bg-[#2D3D4B]/50'
                      }`}
                    >
                      <td className="py-2 px-2.5 whitespace-nowrap">
                        <div className="font-mono font-semibold text-[#5B91C9]">{ev.machine_id}</div>
                        <div className="text-[11px] text-[#A8B4C0]">{ev.production_line}</div>
                      </td>
                      <td className="py-2 px-2.5 text-[#F1F5F9] font-medium">
                        <div>{ev.abnormal_activity}</div>
                        <div className="text-[11px] text-[#A8B4C0]">
                          {ev.triggering_metric}: <span className="font-mono text-[#F1F5F9]">{ev.observed_value}</span> (normal {ev.normal_baseline})
                        </div>
                      </td>
                      <td className="py-2 px-2.5 font-mono text-[#D99A32] whitespace-nowrap">
                        <div>{ev.first_abnormal_timestamp}</div>
                        <div className="text-[10px] text-[#A8B4C0]">Duration: {ev.duration}</div>
                      </td>
                      <td className="py-2 px-2.5 whitespace-nowrap">
                        <StatusBadge value={ev.severity} />
                      </td>
                      <td className="py-2 px-2.5 text-[#A8B4C0] max-w-md">
                        {ev.major_contributing_factor.label}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </Panel>

      {/* Machine Anomaly Details & Root Cause Report */}
      {selectedEvent && (
        <Panel
          title={`Root Cause Report: ${selectedEvent.alert_id} — ${selectedEvent.machine_id} (${selectedEvent.production_line})`}
          subtitle={selectedEvent.disruption_category}
          action={<StatusBadge value={selectedEvent.severity} />}
        >
          {/* 4-Question Clarity Strip: WHEN / WHERE / WHAT / WHY */}
          <div className="grid grid-cols-1 md:grid-cols-4 gap-3 text-xs mb-4">
            <div className="bg-[#17212B] border border-[#354452] rounded p-3 space-y-1">
              <div className="flex items-center gap-1.5 text-[11px] uppercase font-semibold text-[#D99A32]">
                <Clock className="w-3.5 h-3.5" /> 1. WHEN It Started
              </div>
              <div className="font-mono text-sm font-bold text-[#F1F5F9]">
                {selectedEvent.first_abnormal_timestamp}
              </div>
              <div className="text-[11px] text-[#A8B4C0]">
                Last observed: <span className="font-mono">{selectedEvent.last_abnormal_timestamp}</span>
              </div>
              <div className="text-[11px] text-[#A8B4C0]">Duration: {selectedEvent.duration}</div>
              <div className="text-[10px] text-[#A8B4C0]/80 pt-1 border-t border-[#354452]">
                System analyzed at: <span className="font-mono">{formatTimestamp(selectedEvent.detection_timestamp)}</span>
              </div>
            </div>

            <div className="bg-[#17212B] border border-[#354452] rounded p-3 space-y-1">
              <div className="flex items-center gap-1.5 text-[11px] uppercase font-semibold text-[#5B91C9]">
                <Cpu className="w-3.5 h-3.5" /> 2. WHERE It Occurred
              </div>
              <div className="font-mono text-sm font-bold text-[#F1F5F9]">
                {selectedEvent.machine_id}
              </div>
              <div className="text-[11px] text-[#A8B4C0]">Line: {selectedEvent.production_line}</div>
              <div className="text-[11px] text-[#A8B4C0]">
                Source CSV Rows: <span className="font-mono">{selectedEvent.source_rows.join(', ')}</span>
              </div>
              <div className="text-[11px] text-[#A8B4C0] pt-1">{selectedEvent.onset_note}</div>
            </div>

            <div className="bg-[#17212B] border border-[#354452] rounded p-3 space-y-1">
              <div className="flex items-center gap-1.5 text-[11px] uppercase font-semibold text-[#C65353]">
                <AlertOctagon className="w-3.5 h-3.5" /> 3. WHAT Caused It
              </div>
              <div className="font-semibold text-[#F1F5F9]">
                {selectedEvent.major_contributing_factor.label}
              </div>
              <div className="text-[11px] text-[#5B91C9]">
                {selectedEvent.major_contributing_factor.distinction}
              </div>
              <div className="text-[11px] text-[#A8B4C0] pt-1 border-t border-[#354452]">
                {selectedEvent.confirmed_root_cause}
              </div>
            </div>

            <div className="bg-[#17212B] border border-[#354452] rounded p-3 space-y-1">
              <div className="flex items-center gap-1.5 text-[11px] uppercase font-semibold text-[#22A06B]">
                <Activity className="w-3.5 h-3.5" /> 4. WHY Alert Triggered
              </div>
              <div className="text-[#F1F5F9] font-medium">{selectedEvent.triggering_metric}</div>
              <div className="font-mono text-sm text-[#C65353] font-bold">
                Observed: {selectedEvent.observed_value}
              </div>
              <div className="text-[11px] text-[#22A06B]">
                Normal baseline: {selectedEvent.normal_baseline}
              </div>
              <div className="text-[11px] text-[#D99A32] pt-1 border-t border-[#354452]">
                Est. Business Impact: {formatCurrency(selectedEvent.potential_operational_impact.total_estimated_financial_impact_usd)} ({selectedEvent.potential_operational_impact.estimated_downtime_hours}h downtime)
              </div>
            </div>
          </div>

          {/* Simple English Explanation */}
          <div className="bg-[#17212B] border border-[#5B91C9]/40 rounded p-3 text-xs mb-4">
            <div className="text-[11px] uppercase font-semibold text-[#5B91C9] mb-1">
              Plain-English Root Cause Explanation
            </div>
            <div className="text-[#F1F5F9] leading-relaxed">{selectedEvent.simple_explanation}</div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 text-xs">
            {/* Normal vs Abnormal + Sensor Readings */}
            <div className="lg:col-span-6 space-y-3">
              <div className="bg-[#17212B] border border-[#354452] rounded p-3">
                <div className="font-semibold text-[#F1F5F9] mb-2">Normal vs Abnormal Comparison</div>
                <table className="w-full text-xs text-left">
                  <thead className="bg-[#2D3D4B] text-[#A8B4C0] text-[10px] uppercase">
                    <tr>
                      <th className="py-1.5 px-2">Metric</th>
                      <th className="py-1.5 px-2">Normal Baseline</th>
                      <th className="py-1.5 px-2">Observed Peak</th>
                      <th className="py-1.5 px-2">Severity</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#354452]">
                    {selectedEvent.normal_vs_abnormal.map((cmp, idx) => (
                      <tr key={idx}>
                        <td className="py-1.5 px-2 text-[#F1F5F9] font-medium">{cmp.metric}</td>
                        <td className="py-1.5 px-2 font-mono text-[#22A06B]">{cmp.normal_baseline}</td>
                        <td className="py-1.5 px-2 font-mono text-[#C65353] font-semibold">{cmp.observed_value}</td>
                        <td className="py-1.5 px-2">
                          <StatusBadge value={cmp.severity} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="bg-[#17212B] border border-[#354452] rounded p-3 space-y-1.5">
                <div className="font-semibold text-[#F1F5F9]">Additional Contributing Factors &amp; Evidence</div>
                {selectedEvent.additional_contributing_factors.length > 0 ? (
                  selectedEvent.additional_contributing_factors.map((af, idx) => (
                    <div key={idx} className="text-[#D99A32]">
                      • {af.label}
                    </div>
                  ))
                ) : (
                  <div className="text-[#A8B4C0]">• Single primary metric deviation recorded.</div>
                )}
                <div className="pt-1.5 border-t border-[#354452] space-y-1">
                  {selectedEvent.supporting_evidence.map((evText, idx) => (
                    <div key={idx} className="text-[11px] text-[#A8B4C0]">
                      ✓ {evText}
                    </div>
                  ))}
                </div>
              </div>
            </div>

            {/* Recommended Preventive Actions */}
            <div className="lg:col-span-6 bg-[#17212B] border border-[#354452] rounded p-3 space-y-2.5">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-[#F1F5F9]">
                  Suggested Preventive Actions
                </span>
                <span className="text-[10px] text-[#A8B4C0]">
                  Suggested actions (not confirmed repairs)
                </span>
              </div>
              <div className="space-y-2 max-h-64 overflow-y-auto">
                {selectedEvent.recommended_actions.map((rec) => (
                  <div key={rec.action_id} className="border border-[#354452] bg-[#253442]/60 rounded p-2.5 space-y-1">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-[#F1F5F9]">{rec.title}</span>
                      <StatusBadge value={rec.priority} />
                    </div>
                    <div className="text-[#A8B4C0]">{rec.description}</div>
                    <div className="text-[11px] text-[#22A06B]">
                      Team: {rec.responsible_team} • Deadline: {rec.recommended_deadline}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </Panel>
      )}

      {/* Chronological Machine Anomaly Timeline */}
      <Panel
        title="Machine Chronological Anomaly Timeline"
        subtitle="Inspect exact status progression (Normal → Warning → Critical) over time"
        action={
          <div className="flex items-center gap-2 text-xs">
            <span className="text-[#A8B4C0]">Select Machine:</span>
            <select
              aria-label="Select machine timeline"
              value={activeMachineKey}
              onChange={(e) => setSelectedMachineId(e.target.value)}
              className="bg-[#17212B] border border-[#354452] rounded px-2.5 py-1 text-[#F1F5F9] font-mono"
            >
              {machineSummaries.map((m) => (
                <option key={m.machine_id} value={m.machine_id}>
                  {m.machine_id} ({m.peak_severity})
                </option>
              ))}
            </select>
          </div>
        }
      >
        {!activeTimelineObj ? (
          <EmptyState title="No machine timeline available" />
        ) : (
          <div className="space-y-4">
            {/* State Transitions Strip */}
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <span className="text-[#A8B4C0] font-medium">State Transitions:</span>
              {activeTimelineObj.transitions.length === 0 ? (
                <span className="px-2 py-0.5 rounded bg-[#22A06B]/15 border border-[#22A06B]/40 text-[#52C493]">
                  Steady ({activeTimelineObj.timeline[0]?.status || 'Normal'}) across all {activeTimelineObj.total_records} readings
                </span>
              ) : (
                activeTimelineObj.transitions.map((tr, idx) => (
                  <span
                    key={idx}
                    className="px-2 py-0.5 rounded bg-[#2D3D4B] border border-[#354452] font-mono text-[11px] text-[#F1F5F9]"
                  >
                    {tr.from} → <strong className="text-[#D99A32]">{tr.to}</strong> at {tr.timestamp}
                  </span>
                ))
              )}
            </div>

            {chartMetrics.length > 0 && timelineChartRows.length > 0 && (
              <div className="h-56 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={timelineChartRows}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#354452" vertical={false} />
                    <XAxis dataKey="time" stroke="#A8B4C0" fontSize={10} tickLine={false} />
                    <YAxis stroke="#A8B4C0" fontSize={10} tickLine={false} />
                    <Tooltip content={<IndustrialTooltip />} />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    {chartMetrics.map((m, idx) => (
                      <Line
                        key={m}
                        type="monotone"
                        dataKey={m}
                        name={m.replace(/_/g, ' ')}
                        stroke={LINE_COLORS[idx % LINE_COLORS.length]}
                        strokeWidth={2}
                        dot={{ r: 3 }}
                      />
                    ))}
                  </LineChart>
                </ResponsiveContainer>
              </div>
            )}

            <div className="overflow-x-auto max-h-64">
              <table className="w-full text-xs text-left">
                <thead className="bg-[#2D3D4B] text-[#A8B4C0] uppercase text-[11px] border-b border-[#354452] sticky top-0">
                  <tr>
                    <th className="py-2 px-2.5">Row #</th>
                    <th className="py-2 px-2.5">Time</th>
                    {chartMetrics.map((m) => (
                      <th key={m} className="py-2 px-2.5">
                        {m.replace(/_/g, ' ')}
                      </th>
                    ))}
                    <th className="py-2 px-2.5">Status</th>
                    <th className="py-2 px-2.5">Triggered Signals</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#354452]">
                  {activeTimelineObj.timeline.map((row) => (
                    <tr
                      key={row.source_row}
                      className={
                        row.status === 'Critical'
                          ? 'bg-[#C65353]/10'
                          : row.status === 'Warning'
                          ? 'bg-[#D99A32]/10'
                          : ''
                      }
                    >
                      <td className="py-1.5 px-2.5 font-mono text-[#A8B4C0]">#{row.source_row}</td>
                      <td className="py-1.5 px-2.5 font-mono text-[#F1F5F9] whitespace-nowrap">{row.timestamp}</td>
                      {chartMetrics.map((m) => (
                        <td key={m} className="py-1.5 px-2.5 font-mono text-[#F1F5F9]">
                          {row.readings?.[m] ?? '—'}
                        </td>
                      ))}
                      <td className="py-1.5 px-2.5">
                        <StatusBadge value={row.status.toUpperCase()} />
                      </td>
                      <td className="py-1.5 px-2.5 text-[#A8B4C0]">
                        {row.triggered_metrics.length > 0 ? row.triggered_metrics.join(', ') : 'Normal operating range'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </Panel>
    </div>
  );
}
