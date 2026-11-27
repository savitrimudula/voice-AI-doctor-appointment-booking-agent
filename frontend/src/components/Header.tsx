import React from 'react';
import { Phone, Moon, Sun, HeartPulse } from 'lucide-react';

interface HeaderProps {
  isSseConnected: boolean;
  onOpenCall: () => void;
  isDarkMode: boolean;
  onToggleDarkMode: () => void;
}

export const Header: React.FC<HeaderProps> = ({
  isSseConnected,
  onOpenCall,
  isDarkMode,
  onToggleDarkMode,
}) => {
  return (
    <header className="border-b border-hairline bg-clinic-surface/80 backdrop-blur-md sticky top-0 z-40">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 py-3.5 flex items-center justify-between">
        
        {/* Brand & Editorial Title */}
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-lg bg-clinic-accent text-white flex items-center justify-center shadow-xs">
            <HeartPulse className="w-5 h-5 text-white" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-lg font-serif-clinical tracking-tight text-clinic-ink">
                Aura Clinical Group
              </h1>
              <span className="hidden sm:inline-block px-1.5 py-0.5 text-[10px] font-mono-tabular uppercase tracking-wider bg-clinic-subtle text-clinic-secondary border border-hairline rounded">
                Voice AI Assistant
              </span>
            </div>
            <p className="text-[11px] text-clinic-muted">
              Live consultation scheduling & automated triage ledger
            </p>
          </div>
        </div>

        {/* Right Actions */}
        <div className="flex items-center gap-3">
          {/* Live Sync Status */}
          <div
            className="hidden md:flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-clinic-subtle border border-hairline text-xs font-mono-tabular"
            title={isSseConnected ? 'Connected to live event stream' : 'Reconnecting to stream...'}
          >
            <span
              className={`w-2 h-2 rounded-full ${
                isSseConnected ? 'bg-emerald-500 animate-pulse' : 'bg-amber-500'
              }`}
            />
            <span className="text-clinic-secondary text-[11px]">
              {isSseConnected ? 'Live Ledger Sync' : 'Reconnecting...'}
            </span>
          </div>

          {/* Dark Mode Toggle */}
          <button
            onClick={onToggleDarkMode}
            className="p-2 rounded-lg bg-clinic-surface hover:bg-clinic-subtle text-clinic-secondary border border-hairline transition-colors cursor-pointer"
            title="Toggle color theme"
          >
            {isDarkMode ? <Sun className="w-4 h-4 text-amber-400" /> : <Moon className="w-4 h-4" />}
          </button>

          {/* Primary Call Trigger Button */}
          <button
            onClick={onOpenCall}
            className="px-4 py-2 rounded-lg bg-clinic-accent hover:bg-[#144f39] text-white text-xs font-medium flex items-center gap-2 shadow-xs transition-all active:scale-[0.98] cursor-pointer"
          >
            <Phone className="w-3.5 h-3.5" />
            <span className="hidden sm:inline">Launch Voice Assistant</span>
            <span className="sm:hidden">Call</span>
          </button>
        </div>
      </div>
    </header>
  );
};
