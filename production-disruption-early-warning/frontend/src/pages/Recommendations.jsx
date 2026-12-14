import React, { useMemo, useState } from 'react';
import { Check, Play } from 'lucide-react';
import { EmptyState, ErrorState, LoadingState } from '../components/common/DataStates';
import Panel from '../components/common/Panel';
import StatusBadge from '../components/common/StatusBadge';
import { useApiData } from '../hooks/useApiData';
import { api } from '../services/api';

export default function Recommendations({ refreshTick }) {
  const { data, loading, error, reload } = useApiData(() => api.getRecommendations(), [refreshTick]);
  const [priorityFilter, setPriorityFilter] = useState('ALL');
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [deptFilter, setDeptFilter] = useState('ALL');
  const [updatingId, setUpdatingId] = useState(null);

  const allRecs = data?.recommendations || [];
  const departments = useMemo(
    () => Array.from(new Set(allRecs.map((r) => r.responsible_team))).sort(),
    [allRecs]
  );

  const recs = useMemo(() => {
    return allRecs.filter((r) => {
      const matchP = priorityFilter === 'ALL' || r.priority === priorityFilter;
      const matchS = statusFilter === 'ALL' || r.status === statusFilter;
      const matchD = deptFilter === 'ALL' || r.responsible_team === deptFilter;
      return matchP && matchS && matchD;
    });
  }, [allRecs, priorityFilter, statusFilter, deptFilter]);

  const handleStatusChange = async (actionId, nextStatus) => {
    setUpdatingId(actionId);
    try {
      await api.updateRecommendationStatus(actionId, nextStatus);
      await reload();
    } finally {
      setUpdatingId(null);
    }
  };

  if (loading && !data) return <LoadingState message="Loading recommended actions..." />;
  if (error) return <ErrorState message={error} onRetry={reload} />;

  const counts = {
    criticalHigh: allRecs.filter((r) => r.priority === 'CRITICAL' || r.priority === 'HIGH').length,
    pending: allRecs.filter((r) => (r.status || 'Pending') === 'Pending').length,
    inProgress: allRecs.filter((r) => r.status === 'In Progress').length,
    completed: allRecs.filter((r) => r.status === 'Completed').length,
  };

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
        <div className="gloss-card rounded p-3">
          <div className="text-[10px] uppercase text-[#A8B4C0]">Urgent / High Actions</div>
          <div className="font-mono text-lg font-bold text-[#C65353] mt-0.5">{counts.criticalHigh}</div>
        </div>
        <div className="gloss-card rounded p-3">
          <div className="text-[10px] uppercase text-[#A8B4C0]">Pending</div>
          <div className="font-mono text-lg font-bold text-[#D99A32] mt-0.5">{counts.pending}</div>
        </div>
        <div className="gloss-card rounded p-3">
          <div className="text-[10px] uppercase text-[#A8B4C0]">In Progress</div>
          <div className="font-mono text-lg font-bold text-[#5B91C9] mt-0.5">{counts.inProgress}</div>
        </div>
        <div className="gloss-card rounded p-3">
          <div className="text-[10px] uppercase text-[#A8B4C0]">Completed</div>
          <div className="font-mono text-lg font-bold text-[#22A06B] mt-0.5">{counts.completed}</div>
        </div>
      </div>

      <Panel
        title="Recommended Actions (Plant & Maintenance)"
        subtitle="Clear step-by-step actions based on machine, stock, and shift issues"
        action={
          <div className="flex flex-wrap gap-2 text-xs">
            <select
              value={priorityFilter}
              onChange={(e) => setPriorityFilter(e.target.value)}
              className="bg-[#17212B] border border-[#354452] rounded px-2.5 py-1.5 text-[#F1F5F9]"
            >
              <option value="ALL">All Priorities</option>
              <option value="CRITICAL">Critical</option>
              <option value="HIGH">High</option>
              <option value="MEDIUM">Medium</option>
              <option value="LOW">Low</option>
            </select>
            <select
              value={deptFilter}
              onChange={(e) => setDeptFilter(e.target.value)}
              className="bg-[#17212B] border border-[#354452] rounded px-2.5 py-1.5 text-[#F1F5F9]"
            >
              <option value="ALL">All Teams</option>
              {departments.map((d) => (
                <option key={d} value={d}>
                  {d}
                </option>
              ))}
            </select>
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="bg-[#17212B] border border-[#354452] rounded px-2.5 py-1.5 text-[#F1F5F9]"
            >
              <option value="ALL">All Statuses</option>
              <option value="Pending">Pending</option>
              <option value="In Progress">In Progress</option>
              <option value="Completed">Completed</option>
            </select>
          </div>
        }
      >
        {recs.length === 0 ? (
          <EmptyState title="No actions match this filter" description="Reset priority, team, or status filters." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-[#2D3D4B] text-[#A8B4C0] uppercase text-[11px] border-b border-[#354452]">
                <tr>
                  <th className="py-2.5 px-2.5">Action to Take</th>
                  <th className="py-2.5 px-2.5">Why Needed</th>
                  <th className="py-2.5 px-2.5">Asset / Line</th>
                  <th className="py-2.5 px-2.5">Priority</th>
                  <th className="py-2.5 px-2.5">Expected Benefit</th>
                  <th className="py-2.5 px-2.5">Team &amp; Time</th>
                  <th className="py-2.5 px-2.5">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#354452]">
                {recs.map((rec) => (
                  <tr key={rec.action_id} className="hover:bg-[#2D3D4B]/50 align-top">
                    <td className="py-2.5 px-2.5 max-w-xs">
                      <div className="font-semibold text-[#F1F5F9]">{rec.title}</div>
                      <div className="text-[11px] text-[#A8B4C0] mt-0.5">{rec.description}</div>
                    </td>
                    <td className="py-2.5 px-2.5 text-[#A8B4C0] max-w-xs">
                      {rec.reason || rec.disruption_type}
                    </td>
                    <td className="py-2.5 px-2.5 font-mono text-[#5B91C9] whitespace-nowrap">
                      {rec.entity_id}
                    </td>
                    <td className="py-2.5 px-2.5">
                      <StatusBadge value={rec.priority} />
                    </td>
                    <td className="py-2.5 px-2.5 text-[#22A06B] max-w-xs">
                      {rec.expected_benefit}
                    </td>
                    <td className="py-2.5 px-2.5 whitespace-nowrap">
                      <div className="text-[#F1F5F9]">{rec.responsible_team}</div>
                      <div className="text-[11px] text-[#D99A32]">{rec.recommended_deadline}</div>
                    </td>
                    <td className="py-2.5 px-2.5 whitespace-nowrap">
                      <div className="flex items-center gap-1.5">
                        <select
                          aria-label={`Status for ${rec.action_id}`}
                          disabled={updatingId === rec.action_id}
                          value={rec.status || 'Pending'}
                          onChange={(e) => handleStatusChange(rec.action_id, e.target.value)}
                          className="bg-[#17212B] border border-[#354452] rounded px-2 py-1 text-xs text-[#F1F5F9]"
                        >
                          <option value="Pending">Pending</option>
                          <option value="In Progress">In Progress</option>
                          <option value="Completed">Completed</option>
                        </select>
                        {(rec.status || 'Pending') === 'Pending' && (
                          <button
                            type="button"
                            disabled={updatingId === rec.action_id}
                            onClick={() => handleStatusChange(rec.action_id, 'In Progress')}
                            className="p-1 rounded bg-[#2D3D4B] border border-[#354452] text-[#5B91C9]"
                            title="Start action"
                          >
                            <Play className="w-3 h-3" />
                          </button>
                        )}
                        {rec.status !== 'Completed' && (
                          <button
                            type="button"
                            disabled={updatingId === rec.action_id}
                            onClick={() => handleStatusChange(rec.action_id, 'Completed')}
                            className="p-1 rounded bg-[#22A06B]/20 border border-[#22A06B]/50 text-[#52C493]"
                            title="Mark completed"
                          >
                            <Check className="w-3 h-3" />
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
    </div>
  );
}
