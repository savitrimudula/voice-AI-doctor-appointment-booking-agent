import React, { useEffect, useRef, useState } from 'react';
import {
  Mic,
  MicOff,
  PhoneOff,
  PhoneCall,
  Volume2,
  CheckCircle2,
  AlertCircle,
  X,
} from 'lucide-react';
import type { Appointment, CallStatus, TranscriptItem } from '../types';
import { Waveform } from './Waveform';

interface PhoneCallModalProps {
  isOpen: boolean;
  onClose: () => void;
  status: CallStatus;
  transcripts: TranscriptItem[];
  latestBooking: Appointment | null;
  onStartCall: () => void;
  onEndCall: () => void;
  isMuted: boolean;
  onToggleMute: () => void;
  analyser: AnalyserNode | null;
  errorMessage: string | null;
}

export const PhoneCallModal: React.FC<PhoneCallModalProps> = ({
  isOpen,
  onClose,
  status,
  transcripts,
  latestBooking,
  onStartCall,
  onEndCall,
  isMuted,
  onToggleMute,
  analyser,
  errorMessage,
}) => {
  const [callDuration, setCallDuration] = useState<number>(0);
  const transcriptEndRef = useRef<HTMLDivElement | null>(null);

  // Call timer logic
  useEffect(() => {
    let timer: number;
    if (status === 'connected') {
      timer = window.setInterval(() => {
        setCallDuration((prev) => prev + 1);
      }, 1000);
    } else if (status === 'idle') {
      setCallDuration(0);
    }
    return () => clearInterval(timer);
  }, [status]);

  // Auto-scroll transcript container
  useEffect(() => {
    if (transcriptEndRef.current) {
      transcriptEndRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  }, [transcripts]);

  if (!isOpen) return null;

  const formatTimer = (totalSeconds: number) => {
    const mins = Math.floor(totalSeconds / 60)
      .toString()
      .padStart(2, '0');
    const secs = (totalSeconds % 60).toString().padStart(2, '0');
    return `${mins}:${secs}`;
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-0 md:p-6 bg-black/60 backdrop-blur-sm transition-opacity duration-300">
      {/* Mobile Backdrop Tap */}
      <div className="absolute inset-0" onClick={status === 'connected' ? undefined : onClose} />

      {/* Physical Phone Container */}
      <div className="relative w-full h-full md:h-[720px] md:max-w-[390px] bg-[#0c100e] text-[#f0f3f1] md:rounded-[48px] shadow-2xl border-[6px] border-[#222925] flex flex-col overflow-hidden z-10 transition-all duration-300">
        
        {/* Physical Top Speaker Slit & Front Camera Notch */}
        <div className="pt-3 pb-1 px-7 flex items-center justify-between text-xs font-mono-tabular text-[#7d8780] select-none border-b border-white/5">
          <span>9:41</span>
          <div className="flex items-center gap-2">
            <div className="w-14 h-4 bg-[#181e1a] rounded-full flex items-center justify-center">
              <div className="w-2.5 h-2.5 bg-[#0a0d0b] rounded-full border border-white/10" />
            </div>
          </div>
          <div className="flex items-center gap-1.5">
            <span className="text-[10px] text-[#4ade80] font-semibold">5G</span>
            <div className="w-4 h-2 border border-[#7d8780] rounded-xs p-[1px] flex">
              <div className="w-full h-full bg-[#4ade80] rounded-[0.5px]" />
            </div>
          </div>
        </div>

        {/* Close Button on Desktop Header */}
        <button
          onClick={onClose}
          className="absolute top-4 right-4 z-30 p-2 text-[#7d8780] hover:text-white rounded-full bg-white/5 hover:bg-white/10 transition-colors cursor-pointer"
          title="Minimize call pane"
        >
          <X className="w-4 h-4" />
        </button>

        {/* Main Phone Call Stage */}
        <div className="flex-1 flex flex-col p-5 overflow-hidden">
          
          {/* Header Caller Identity */}
          <div className="text-center pt-2 pb-3">
            <div className="w-14 h-14 mx-auto mb-2 rounded-full bg-[#1b6348]/20 border border-[#1b6348]/50 flex items-center justify-center text-[#34d399] relative">
              <PhoneCall className={`w-6 h-6 ${status === 'connecting' ? 'animate-bounce' : ''}`} />
              {status === 'connected' && (
                <span className="absolute -bottom-0.5 -right-0.5 flex h-3.5 w-3.5">
                  <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-[#10b981] opacity-75"></span>
                  <span className="relative inline-flex rounded-full h-3.5 w-3.5 bg-[#10b981] border-2 border-[#0c100e]"></span>
                </span>
              )}
            </div>

            <h2 className="text-lg font-medium tracking-tight text-[#f4f7f5]">
              Aura Health Assistant
            </h2>
            <p className="text-xs text-[#8c9790] font-serif-clinical italic">
              Dr. Appointment & Triage Line
            </p>

            {/* Status & Timer Badges */}
            <div className="mt-2 flex items-center justify-center gap-2">
              {status === 'connecting' && (
                <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-mono-tabular bg-amber-500/10 text-amber-400 border border-amber-500/20">
                  <span className="w-1.5 h-1.5 rounded-full bg-amber-400 mr-1.5 animate-pulse" />
                  Ringing / Connecting...
                </span>
              )}
              {status === 'connected' && (
                <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-mono-tabular bg-[#1b6348]/30 text-[#34d399] border border-[#1b6348]">
                  <span className="w-1.5 h-1.5 rounded-full bg-[#34d399] mr-1.5 animate-ping" />
                  Active Call • {formatTimer(callDuration)}
                </span>
              )}
              {status === 'ended' && (
                <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-mono-tabular bg-white/10 text-[#9da6a0]">
                  Call Ended
                </span>
              )}
              {status === 'idle' && (
                <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-mono-tabular bg-white/5 text-[#9da6a0]">
                  Ready to Call
                </span>
              )}
            </div>
          </div>

          {/* Error Banner */}
          {errorMessage && (
            <div className="mb-3 p-2.5 rounded-lg bg-rose-950/60 border border-rose-500/30 text-rose-300 text-xs flex items-start gap-2">
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5 text-rose-400" />
              <span>{errorMessage}</span>
            </div>
          )}

          {/* Live Waveform Display */}
          <div className="my-1">
            <Waveform
              analyser={analyser}
              isActive={status === 'connected'}
              color="#34d399"
              height={44}
            />
          </div>

          {/* Scrollable Live Transcript Stream */}
          <div className="flex-1 my-2 p-3 bg-[#131915] rounded-2xl border border-white/5 overflow-y-auto flex flex-col gap-2.5 text-xs text-left">
            <div className="text-[10px] uppercase font-mono-tabular text-[#67736b] tracking-wider text-center py-0.5 border-b border-white/5">
              Live Voice Transcript
            </div>

            {transcripts.length === 0 ? (
              <div className="flex-1 flex flex-col items-center justify-center text-center text-[#6e7b73] px-4">
                <Volume2 className="w-6 h-6 mb-1.5 opacity-40" />
                <p>Speak to check availability, book an appointment, or cancel.</p>
                <p className="text-[11px] text-[#55615a] mt-1">
                  Say your 10-digit number when asked.
                </p>
              </div>
            ) : (
              transcripts.map((t) => (
                <div
                  key={t.id}
                  className={`flex flex-col ${
                    t.role === 'user' ? 'items-end' : 'items-start'
                  }`}
                >
                  <div className="flex items-center gap-1 text-[10px] text-[#6e7b73] mb-0.5 px-1 font-mono-tabular">
                    <span>{t.role === 'user' ? 'You' : 'Aura'}</span>
                    {!t.is_final && (
                      <span className="text-amber-400/80 italic text-[9px]">
                        (speaking...)
                      </span>
                    )}
                  </div>
                  <div
                    className={`max-w-[85%] px-3 py-2 rounded-2xl text-[12.5px] leading-relaxed ${
                      t.role === 'user'
                        ? 'bg-[#1b6348] text-[#f0fbf5] rounded-br-xs'
                        : 'bg-[#1d2520] text-[#e4ede7] border border-white/5 rounded-bl-xs'
                    } ${!t.is_final ? 'opacity-90 ring-1 ring-white/10' : ''}`}
                  >
                    {t.text}
                  </div>
                </div>
              ))
            )}
            <div ref={transcriptEndRef} />
          </div>

          {/* Sliding Booking Confirmation Card (Bonus) */}
          {latestBooking && (
            <div className="animate-slide-up mb-2 p-3.5 rounded-xl bg-gradient-to-br from-[#12281e] to-[#0d1d16] border border-[#24825f]/50 shadow-lg text-left">
              <div className="flex items-center justify-between pb-1.5 border-b border-[#24825f]/30">
                <div className="flex items-center gap-1.5 text-xs font-semibold text-[#34d399]">
                  <CheckCircle2 className="w-4 h-4 text-[#34d399]" />
                  <span>Booking Confirmed</span>
                </div>
                <span className="text-[10px] font-mono-tabular text-[#78a88f]">
                  {latestBooking.room}
                </span>
              </div>
              <div className="mt-2 space-y-1 text-xs text-[#d1e0d7]">
                <div className="flex items-center justify-between">
                  <span className="text-[#88a394]">Doctor:</span>
                  <span className="font-medium text-[#f0f9f4]">
                    {latestBooking.doctor_name}
                  </span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-[#88a394]">Date & Time:</span>
                  <span className="font-mono-tabular text-[#f0f9f4]">
                    {latestBooking.date_display} • {latestBooking.time}
                  </span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-[#88a394]">Patient:</span>
                  <span className="text-[#f0f9f4]">{latestBooking.patient_name}</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-[#88a394]">Phone:</span>
                  <span className="font-mono-tabular text-[#34d399]">
                    {latestBooking.masked_phone}
                  </span>
                </div>
              </div>
            </div>
          )}

          {/* Call Control Actions Toolbar */}
          <div className="pt-2 pb-1 flex items-center justify-around">
            {status === 'connected' ? (
              <>
                {/* Mute Button */}
                <button
                  onClick={onToggleMute}
                  className={`p-3.5 rounded-full transition-all cursor-pointer ${
                    isMuted
                      ? 'bg-amber-500 text-black'
                      : 'bg-[#1e2722] text-[#f0f3f1] hover:bg-[#2b3730]'
                  }`}
                  title={isMuted ? 'Unmute microphone' : 'Mute microphone'}
                >
                  {isMuted ? <MicOff className="w-5 h-5" /> : <Mic className="w-5 h-5" />}
                </button>

                {/* End Call Button */}
                <button
                  onClick={onEndCall}
                  className="p-4 rounded-full bg-rose-600 hover:bg-rose-500 text-white shadow-lg shadow-rose-900/40 transition-transform active:scale-95 cursor-pointer"
                  title="End voice call"
                >
                  <PhoneOff className="w-6 h-6" />
                </button>
              </>
            ) : status === 'connecting' ? (
              <button
                onClick={onEndCall}
                className="p-4 rounded-full bg-rose-600 hover:bg-rose-500 text-white shadow-lg transition-transform active:scale-95 cursor-pointer"
                title="Cancel connecting"
              >
                <PhoneOff className="w-6 h-6" />
              </button>
            ) : (
              <button
                onClick={onStartCall}
                className="w-full py-3.5 px-6 rounded-2xl bg-[#1b6348] hover:bg-[#227b59] text-white font-medium flex items-center justify-center gap-2 shadow-lg shadow-emerald-950/50 transition-all active:scale-[0.98] cursor-pointer"
              >
                <PhoneCall className="w-5 h-5" />
                <span>Start Call with Assistant</span>
              </button>
            )}
          </div>
        </div>

        {/* Bottom Home Indicator Bar */}
        <div className="pb-2 pt-1 flex justify-center">
          <div className="w-32 h-1 bg-white/20 rounded-full" />
        </div>
      </div>
    </div>
  );
};
