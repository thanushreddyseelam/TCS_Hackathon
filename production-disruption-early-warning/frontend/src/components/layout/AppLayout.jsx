import React, { useState } from 'react';
import Sidebar from './Sidebar';
import TopNav from './TopNav';

export default function AppLayout({
  pageTitle,
  plants,
  lines,
  selectedPlant,
  selectedLine,
  dateRange,
  onPlantChange,
  onLineChange,
  onDateRangeChange,
  activeAlertCount,
  onRefresh,
  children,
}) {
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <div className="min-h-screen flex bg-[#17212B] text-[#F1F5F9]">
      {mobileOpen && (
        <div
          className="fixed inset-0 bg-black/60 z-30 lg:hidden"
          onClick={() => setMobileOpen(false)}
        />
      )}

      <Sidebar
        activeAlertCount={activeAlertCount}
        mobileOpen={mobileOpen}
        onClose={() => setMobileOpen(false)}
      />

      <div className="flex-1 flex flex-col min-w-0">
        <TopNav
          pageTitle={pageTitle}
          plants={plants}
          lines={lines}
          selectedPlant={selectedPlant}
          selectedLine={selectedLine}
          dateRange={dateRange}
          onPlantChange={onPlantChange}
          onLineChange={onLineChange}
          onDateRangeChange={onDateRangeChange}
          activeAlertCount={activeAlertCount}
          onRefresh={onRefresh}
          onOpenMobileMenu={() => setMobileOpen(true)}
        />

        <main className="flex-1 p-4 md:p-5 overflow-y-auto">{children}</main>
      </div>
    </div>
  );
}
