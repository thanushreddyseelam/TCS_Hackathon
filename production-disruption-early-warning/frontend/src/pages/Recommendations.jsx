import React, { useMemo, useState } from 'react';
import { EmptyState, ErrorState, LoadingState } from '../components/common/DataStates';
import Panel from '../components/common/Panel';
import StatusBadge from '../components/common/StatusBadge';
import { useApiData } from '../hooks/useApiData';
import { api } from '../services/api';

export default function Recommendations({ refreshTick }) {
  const { data, loading, error, reload } = useApiData(() => api.getRecommendations(), [refreshTick]);
  const [priorityFilter, setPriorityFilter] = useState('ALL');
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [updatingId, setUpdatingId] = useState(null);

  const recs = useMemo(() => {
    return (data?.recommendations || []).filter((r) => {
      const matchP = priorityFilter === 'ALL' || r.priority === priorityFilter;
      const matchS = statusFilter === 'ALL' || r.status === statusFilter;
      return matchP && matchS;
    });
  }, [data, priorityFilter, statusFilter]);

  const handleStatusChange = async (actionId, nextStatus) => {
    setUpdatingId(actionId);
    try {
      await api.updateRecommendationStatus(actionId, nextStatus);
      await reload();
    } finally {
      setUpdatingId(null);
    }
  };

  if (loading && !data) return <LoadingState message="Loading preventive action playbooks..." />;
  if (error) return <ErrorState message={error} onRetry={reload} />;

  return (
    <Panel
      title="Preventive Action Recommendations"
      subtitle="Rule-driven operational playbooks triggered by active disruption indicators (persisted status tracking)"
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
        <EmptyState title="No recommendations match active filters" description="Reset priority or status filters." />
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="bg-[#2D3D4B] text-[#A8B4C0] uppercase text-[11px] border-b border-[#354452]">
              <tr>
                <th className="py-2.5 px-2.5">Recommended Action</th>
                <th className="py-2.5 px-2.5">Reason</th>
                <th className="py-2.5 px-2.5">Asset / Line</th>
                <th className="py-2.5 px-2.5">Priority</th>
                <th className="py-2.5 px-2.5">Expected Benefit</th>
                <th className="py-2.5 px-2.5">Department</th>
                <th className="py-2.5 px-2.5">Action Status</th>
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
                  <td className="py-2.5 px-2.5 text-[#F1F5F9] whitespace-nowrap">
                    {rec.responsible_team}
                  </td>
                  <td className="py-2.5 px-2.5 whitespace-nowrap">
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
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Panel>
  );
}
