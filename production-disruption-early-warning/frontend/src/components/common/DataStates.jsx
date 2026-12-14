import React from 'react';
import { AlertCircle, Inbox, RefreshCw } from 'lucide-react';

export function LoadingState({ message = 'Loading operational telemetry...' }) {
  return (
    <div className="bg-[#253442] border border-[#354452] rounded-md py-14 px-6 flex flex-col items-center justify-center gap-3 text-center">
      <div className="w-6 h-6 border-2 border-[#5B91C9] border-t-transparent rounded-full animate-spin" />
      <p className="text-xs text-[#A8B4C0] font-medium">{message}</p>
    </div>
  );
}

export function EmptyState({ title = 'No records available', description = 'Adjust active filters or refresh data.' }) {
  return (
    <div className="bg-[#253442] border border-[#354452] rounded-md py-12 px-6 flex flex-col items-center justify-center gap-2 text-center">
      <Inbox className="w-6 h-6 text-[#A8B4C0]" />
      <p className="text-sm font-medium text-[#F1F5F9]">{title}</p>
      <p className="text-xs text-[#A8B4C0] max-w-md">{description}</p>
    </div>
  );
}

export function ErrorState({ message, onRetry }) {
  return (
    <div className="bg-[#253442] border border-[#C65353]/60 rounded-md p-5 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
      <div className="flex items-start gap-3">
        <AlertCircle className="w-5 h-5 text-[#C65353] shrink-0 mt-0.5" />
        <div>
          <p className="text-sm font-semibold text-[#F1F5F9]">Backend Connection Error</p>
          <p className="text-xs text-[#A8B4C0] mt-0.5">{message}</p>
        </div>
      </div>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded bg-[#2D3D4B] hover:bg-[#354452] border border-[#354452] text-xs font-medium text-[#F1F5F9]"
        >
          <RefreshCw className="w-3.5 h-3.5" /> Retry
        </button>
      )}
    </div>
  );
}
