import React from 'react';
import { CalendarCheck, XCircle, CheckCircle } from 'lucide-react';
import type { Appointment } from '../types';

interface AppointmentsLedgerProps {
  appointments: Appointment[];
  flashAppointmentId: string | null;
  onCancelAppointment: (phone: string) => void;
  isCancelling?: boolean;
}

export const AppointmentsLedger: React.FC<AppointmentsLedgerProps> = ({
  appointments,
  flashAppointmentId,
  onCancelAppointment,
  isCancelling = false,
}) => {
  return (
    <div className="flex flex-col gap-3">
      {/* Header */}
      <div className="flex items-center justify-between pb-3 border-b border-hairline">
        <div>
          <h2 className="text-xl font-serif-clinical text-clinic-ink tracking-tight flex items-center gap-2">
            <CalendarCheck className="w-5 h-5 text-clinic-accent" />
            Appointments Ledger
          </h2>
          <p className="text-xs text-clinic-muted mt-0.5">
            Real-time feed of active and cancelled clinic consultations.
          </p>
        </div>

        <span className="text-xs font-mono-tabular px-2.5 py-1 bg-clinic-subtle rounded-md text-clinic-secondary border border-hairline">
          Total: {appointments.length}
        </span>
      </div>

      {/* Ledger Table Container */}
      <div className="bg-clinic-surface border border-hairline rounded-xl overflow-hidden shadow-xs">
        {appointments.length === 0 ? (
          <div className="py-12 px-4 text-center">
            <CalendarCheck className="w-8 h-8 mx-auto text-clinic-muted/40 mb-2" />
            <p className="text-sm font-medium text-clinic-secondary">
              No appointments on the ledger.
            </p>
            <p className="text-xs text-clinic-muted mt-1">
              Start a voice call to schedule a consultation with Dr. Assistant.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs border-collapse">
              <thead>
                <tr className="bg-clinic-subtle/60 border-b border-hairline text-clinic-secondary uppercase font-mono-tabular text-[10px] tracking-wider">
                  <th className="py-2.5 px-4 font-semibold">Patient</th>
                  <th className="py-2.5 px-4 font-semibold">Phone (Masked)</th>
                  <th className="py-2.5 px-4 font-semibold">Physician</th>
                  <th className="py-2.5 px-4 font-semibold">Speciality</th>
                  <th className="py-2.5 px-4 font-semibold">Scheduled Time</th>
                  <th className="py-2.5 px-4 font-semibold">Status</th>
                  <th className="py-2.5 px-4 font-semibold text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-hairline">
                {appointments.map((appt) => {
                  const isFlash = flashAppointmentId === appt.id;
                  const isActive = appt.status === 'active';

                  return (
                    <tr
                      key={appt.id}
                      className={`transition-colors duration-500 hover:bg-clinic-subtle/30 ${
                        isFlash ? 'animate-row-flash' : ''
                      }`}
                    >
                      {/* Patient Name */}
                      <td className="py-3 px-4 font-medium text-clinic-ink">
                        {appt.patient_name}
                      </td>

                      {/* Phone Number */}
                      <td className="py-3 px-4 font-mono-tabular text-clinic-secondary">
                        {appt.masked_phone}
                      </td>

                      {/* Doctor */}
                      <td className="py-3 px-4 text-clinic-ink font-medium">
                        {appt.doctor_name}
                      </td>

                      {/* Speciality */}
                      <td className="py-3 px-4 text-clinic-secondary">
                        {appt.speciality}
                      </td>

                      {/* Date & Time */}
                      <td className="py-3 px-4 font-mono-tabular text-clinic-ink">
                        <span>{appt.date_display}</span>
                        <span className="text-clinic-muted ml-1.5">• {appt.time}</span>
                      </td>

                      {/* Status */}
                      <td className="py-3 px-4">
                        {isActive ? (
                          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-medium bg-emerald-50 text-emerald-800 border border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-300 dark:border-emerald-800">
                            <CheckCircle className="w-3 h-3 text-emerald-600 dark:text-emerald-400" />
                            Active
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-medium bg-stone-100 text-stone-600 border border-stone-200 dark:bg-stone-800 dark:text-stone-400">
                            <XCircle className="w-3 h-3 text-stone-400" />
                            Cancelled
                          </span>
                        )}
                      </td>

                      {/* Cancel Action */}
                      <td className="py-3 px-4 text-right">
                        {isActive ? (
                          <button
                            onClick={() => onCancelAppointment(appt.phone_number)}
                            disabled={isCancelling}
                            className="px-2.5 py-1 text-[11px] font-medium text-rose-700 dark:text-rose-400 bg-rose-50 dark:bg-rose-950/40 hover:bg-rose-100 dark:hover:bg-rose-900/40 border border-rose-200 dark:border-rose-900 rounded-md transition-colors cursor-pointer"
                            title="Cancel appointment and free slot"
                          >
                            Release Slot
                          </button>
                        ) : (
                          <span className="text-clinic-muted text-[11px] italic">
                            Released
                          </span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};
