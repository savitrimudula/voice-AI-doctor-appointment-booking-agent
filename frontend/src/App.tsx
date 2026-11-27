import React, { useEffect, useRef, useState } from 'react';
import { PipecatClient, RTVIEvent } from '@pipecat-ai/client-js';
import { SmallWebRTCTransport } from '@pipecat-ai/small-webrtc-transport';
import { sounds } from './audio/sounds';
import { AppointmentsLedger } from './components/AppointmentsLedger';
import { DoctorCatalog } from './components/DoctorCatalog';
import { Header } from './components/Header';
import { PhoneCallModal } from './components/PhoneCallModal';
import type { Appointment, CallStatus, Doctor, TranscriptItem } from './types';

export const App: React.FC = () => {
  // Clinic state
  const [doctors, setDoctors] = useState<Doctor[]>([]);
  const [appointments, setAppointments] = useState<Appointment[]>([]);
  const [isSseConnected, setIsSseConnected] = useState<boolean>(false);
  const [isDarkMode, setIsDarkMode] = useState<boolean>(false);

  // Real-time flash highlight states
  const [flashAppointmentId, setFlashAppointmentId] = useState<string | null>(null);
  const [updatedSlotId, setUpdatedSlotId] = useState<string | null>(null);
  const [latestBooking, setLatestBooking] = useState<Appointment | null>(null);

  // Call & WebRTC state
  const [isPhoneOpen, setIsPhoneOpen] = useState<boolean>(false);
  const [callStatus, setCallStatus] = useState<CallStatus>('idle');
  const [isMuted, setIsMuted] = useState<boolean>(false);
  const [callErrorMessage, setCallErrorMessage] = useState<string | null>(null);
  const [transcripts, setTranscripts] = useState<TranscriptItem[]>([]);

  // Web Audio Analyser for live waveform
  const [analyser, setAnalyser] = useState<AnalyserNode | null>(null);
  const audioContextRef = useRef<AudioContext | null>(null);
  const pipecatClientRef = useRef<PipecatClient | null>(null);
  const localStreamRef = useRef<MediaStream | null>(null);

  // 1. Initial REST data fetching
  const fetchData = async () => {
    try {
      const [docRes, apptRes] = await Promise.all([
        fetch('/api/doctors'),
        fetch('/api/appointments'),
      ]);
      if (docRes.ok) {
        const docData = await docRes.json();
        setDoctors(docData.doctors || []);
      }
      if (apptRes.ok) {
        const apptData = await apptRes.json();
        setAppointments(apptData.appointments || []);
      }
    } catch (err) {
      console.error('Failed to fetch clinic data:', err);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  // 2. Server-Sent Events (SSE) Stream Subscription
  useEffect(() => {
    let eventSource: EventSource | null = null;

    const connectSSE = () => {
      eventSource = new EventSource('/api/events');

      eventSource.onopen = () => {
        setIsSseConnected(true);
      };

      eventSource.addEventListener('ping', () => {
        setIsSseConnected(true);
      });

      // Live slot updates
      eventSource.addEventListener('slot_updated', (e) => {
        try {
          const payload = JSON.parse(e.data);
          setUpdatedSlotId(payload.slot_id);
          setTimeout(() => setUpdatedSlotId(null), 2500);

          setDoctors((prevDocs) =>
            prevDocs.map((doc) => {
              if (doc.id !== payload.doctor_id) return doc;
              return {
                ...doc,
                slots: doc.slots.map((s) =>
                  s.id === payload.slot_id ? { ...s, status: payload.status } : s
                ),
              };
            })
          );
        } catch (err) {
          console.error('Error handling slot_updated event:', err);
        }
      });

      // Live booking event
      eventSource.addEventListener('appointment_booked', (e) => {
        try {
          const newAppt: Appointment = JSON.parse(e.data);
          sounds.playSuccessPing();
          setLatestBooking(newAppt);
          setFlashAppointmentId(newAppt.id);
          setTimeout(() => setFlashAppointmentId(null), 3000);

          setAppointments((prev) => [newAppt, ...prev.filter((a) => a.id !== newAppt.id)]);
        } catch (err) {
          console.error('Error handling appointment_booked event:', err);
        }
      });

      // Live cancellation event
      eventSource.addEventListener('appointment_cancelled', (e) => {
        try {
          const cancelledAppt: Appointment = JSON.parse(e.data);
          setFlashAppointmentId(cancelledAppt.id);
          setTimeout(() => setFlashAppointmentId(null), 3000);

          setAppointments((prev) =>
            prev.map((a) => (a.id === cancelledAppt.id ? { ...a, status: 'cancelled' } : a))
          );
        } catch (err) {
          console.error('Error handling appointment_cancelled event:', err);
        }
      });

      // Live transcripts stream over SSE (synchronized for all dashboard watchers)
      eventSource.addEventListener('transcript', (e) => {
        try {
          const tData = JSON.parse(e.data);
          setTranscripts((prev) => {
            const last = prev[prev.length - 1];
            if (last && last.role === tData.role && !last.is_final) {
              if (tData.text === '' && tData.is_final) {
                return [
                  ...prev.slice(0, -1),
                  { ...last, is_final: true },
                ];
              }
              return [
                ...prev.slice(0, -1),
                { ...last, text: tData.text, is_final: tData.is_final },
              ];
            }
            if (!tData.text) return prev;
            return [
              ...prev,
              {
                id: `t_${Date.now()}_${Math.random()}`,
                role: tData.role,
                text: tData.text,
                is_final: tData.is_final,
                timestamp: new Date().toLocaleTimeString(),
              },
            ];
          });
        } catch (err) {
          console.error('Error parsing transcript SSE:', err);
        }
      });

      eventSource.onerror = () => {
        setIsSseConnected(false);
      };
    };

    connectSSE();

    return () => {
      if (eventSource) {
        eventSource.close();
      }
    };
  }, []);

  // 3. Web Audio Setup for Waveform
  const setupWebAudio = (stream: MediaStream) => {
    try {
      const AudioCtx =
        window.AudioContext ||
        (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      const audioCtx = new AudioCtx();
      audioContextRef.current = audioCtx;

      const analyserNode = audioCtx.createAnalyser();
      analyserNode.fftSize = 128;
      analyserNode.smoothingTimeConstant = 0.8;

      const source = audioCtx.createMediaStreamSource(stream);
      source.connect(analyserNode);

      setAnalyser(analyserNode);
    } catch (err) {
      console.warn('Could not setup Web Audio Analyser:', err);
    }
  };

  // 4. Voice Call Start Handler
  const startCall = async () => {
    setCallErrorMessage(null);
    setCallStatus('connecting');
    sounds.startRinging();

    try {
      // Request local microphone stream
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
        },
      });
      localStreamRef.current = stream;
      setupWebAudio(stream);

      // Initialize SmallWebRTC transport with Pipecat Client
      const transport = new SmallWebRTCTransport({
        webrtcRequestParams: {
          endpoint: '/api/webrtc/offer',
        },
      });

      const client = new PipecatClient({
        transport,
      });

      pipecatClientRef.current = client;

      // Register Pipecat client event handlers
      client.on(RTVIEvent.Connected, () => {
        sounds.stopRinging();
        setCallStatus('connected');
      });

      client.on(RTVIEvent.Disconnected, () => {
        sounds.playEndCallChime();
        setCallStatus('ended');
      });

      client.on(RTVIEvent.Error, (err: unknown) => {
        console.error('Pipecat RTVI error:', err);
        setCallErrorMessage(
          err instanceof Error ? err.message : 'Voice call encountered an issue.'
        );
      });

      // Client-side transcript events from RTVI data channel
      client.on(RTVIEvent.UserTranscript, (data: { text: string; final?: boolean }) => {
        setTranscripts((prev) => [
          ...prev,
          {
            id: `usr_${Date.now()}`,
            role: 'user',
            text: data.text,
            is_final: Boolean(data.final),
            timestamp: new Date().toLocaleTimeString(),
          },
        ]);
      });

      client.on(RTVIEvent.BotTranscript, (data: { text: string }) => {
        setTranscripts((prev) => [
          ...prev,
          {
            id: `bot_${Date.now()}`,
            role: 'assistant',
            text: data.text,
            is_final: true,
            timestamp: new Date().toLocaleTimeString(),
          },
        ]);
      });

      // Connect devices and start connection
      await client.initDevices();
      await client.connect();
    } catch (err: unknown) {
      sounds.stopRinging();
      setCallStatus('error');
      const msg =
        err instanceof Error
          ? err.name === 'NotAllowedError'
            ? 'Microphone permission denied. Please allow microphone access to talk with Dr. Assistant.'
            : err.message
          : 'Could not connect to voice service.';
      setCallErrorMessage(msg);
      console.error('Failed to start call:', err);
    }
  };

  // 5. Voice Call End Handler
  const endCall = async () => {
    sounds.playEndCallChime();
    setCallStatus('ended');

    if (pipecatClientRef.current) {
      try {
        await pipecatClientRef.current.disconnect();
      } catch (e) {
        console.debug('Error disconnecting client:', e);
      }
      pipecatClientRef.current = null;
    }

    if (localStreamRef.current) {
      localStreamRef.current.getTracks().forEach((track) => track.stop());
      localStreamRef.current = null;
    }

    if (audioContextRef.current && audioContextRef.current.state !== 'closed') {
      audioContextRef.current.close();
      audioContextRef.current = null;
    }
    setAnalyser(null);
    setIsMuted(false);
  };

  // 6. Microphone Mute Toggle
  const toggleMute = () => {
    if (localStreamRef.current) {
      const audioTracks = localStreamRef.current.getAudioTracks();
      const nextMuted = !isMuted;
      audioTracks.forEach((t) => (t.enabled = !nextMuted));
      setIsMuted(nextMuted);
    }
  };

  // 7. Manual Cancel from Ledger Action
  const handleCancelAppointment = async (phone: string) => {
    try {
      const res = await fetch('/api/appointments/cancel', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ phone_number: phone, confirmed: true }),
      });
      if (!res.ok) {
        const err = await res.json();
        alert(`Cancellation error: ${err.detail || 'Could not cancel'}`);
      }
    } catch (e) {
      console.error('Cancel request error:', e);
    }
  };

  // 8. Dark Mode Toggle
  const toggleDarkMode = () => {
    setIsDarkMode((prev) => {
      const next = !prev;
      if (next) {
        document.documentElement.classList.add('dark');
      } else {
        document.documentElement.classList.remove('dark');
      }
      return next;
    });
  };

  return (
    <div className="min-h-screen flex flex-col bg-clinic-bg text-clinic-ink selection:bg-clinic-accent selection:text-white">
      {/* Top Clinical Header */}
      <Header
        isSseConnected={isSseConnected}
        onOpenCall={() => setIsPhoneOpen(true)}
        isDarkMode={isDarkMode}
        onToggleDarkMode={toggleDarkMode}
      />

      {/* Main 3-Zone Dashboard Layout */}
      <main className="flex-1 max-w-7xl w-full mx-auto p-4 sm:p-6 lg:p-8 flex flex-col gap-8">
        
        {/* Intro Subtitle Bar */}
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 pb-2 border-b border-hairline">
          <div>
            <span className="text-[11px] font-mono-tabular uppercase tracking-wider text-clinic-muted">
              Live Clinical Workspace
            </span>
            <h2 className="text-2xl sm:text-3xl font-serif-clinical text-clinic-ink tracking-tight mt-0.5">
              Consultation Schedule & Voice Agent Console
            </h2>
          </div>
          <div className="flex items-center gap-3">
            <button
              onClick={() => setIsPhoneOpen(true)}
              className="px-4 py-2 rounded-lg bg-clinic-surface hover:bg-clinic-subtle text-clinic-ink text-xs font-medium border border-hairline transition-colors flex items-center gap-2 cursor-pointer shadow-xs"
            >
              <span className="w-2 h-2 rounded-full bg-clinic-accent animate-pulse" />
              <span>Open Phone Screen</span>
            </button>
          </div>
        </div>

        {/* Catalog and Ledger Columns */}
        <div className="grid grid-cols-1 xl:grid-cols-12 gap-8 items-start">
          
          {/* Left Zone: Physician Availability Matrix (7 cols) */}
          <div className="xl:col-span-7 flex flex-col gap-6">
            <DoctorCatalog
              doctors={doctors}
              updatedSlotId={updatedSlotId}
              onSelectSlot={() => {
                setIsPhoneOpen(true);
              }}
            />
          </div>

          {/* Right Zone: Appointments Ledger (5 cols) */}
          <div className="xl:col-span-5 flex flex-col gap-6">
            <AppointmentsLedger
              appointments={appointments}
              flashAppointmentId={flashAppointmentId}
              onCancelAppointment={handleCancelAppointment}
            />
          </div>
        </div>
      </main>

      {/* Phone Screen Modal / Sheet */}
      <PhoneCallModal
        isOpen={isPhoneOpen}
        onClose={() => setIsPhoneOpen(false)}
        status={callStatus}
        transcripts={transcripts}
        latestBooking={latestBooking}
        onStartCall={startCall}
        onEndCall={endCall}
        isMuted={isMuted}
        onToggleMute={toggleMute}
        analyser={analyser}
        errorMessage={callErrorMessage}
      />
    </div>
  );
};

export default App;
