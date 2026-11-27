export interface TimeSlot {
  id: string;
  doctor_id: string;
  date: string;
  date_display: string;
  time: string;
  duration_minutes: number;
  status: 'available' | 'booked';
  appointment_id?: string;
  patient_name?: string;
  phone_number?: string;
}

export interface Doctor {
  id: string;
  name: string;
  speciality: string;
  room: string;
  bio: string;
  slots: TimeSlot[];
}

export interface Appointment {
  id: string;
  doctor_id: string;
  doctor_name: string;
  speciality: string;
  room: string;
  slot_id: string;
  date: string;
  date_display: string;
  time: string;
  patient_name: string;
  phone_number: string;
  masked_phone: string;
  status: 'active' | 'cancelled';
  created_at: string;
}

export interface TranscriptItem {
  id: string;
  role: 'user' | 'assistant';
  text: string;
  is_final: boolean;
  timestamp: string;
}

export type CallStatus = 'idle' | 'connecting' | 'connected' | 'ended' | 'error';
