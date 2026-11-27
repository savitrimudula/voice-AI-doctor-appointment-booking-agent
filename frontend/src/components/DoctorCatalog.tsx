import React, { useState } from 'react';
import { Stethoscope, MapPin } from 'lucide-react';
import type { Doctor, TimeSlot } from '../types';

interface DoctorCatalogProps {
  doctors: Doctor[];
  updatedSlotId: string | null;
  onSelectSlot?: (doctor: Doctor, slot: TimeSlot) => void;
}

export const DoctorCatalog: React.FC<DoctorCatalogProps> = ({
  doctors,
  updatedSlotId,
  onSelectSlot,
}) => {
  const [selectedSpeciality, setSelectedSpeciality] = useState<string>('all');
  const [searchQuery, setSearchQuery] = useState<string>('');

  const specialities = [
    'all',
    ...Array.from(new Set(doctors.map((d) => d.speciality))),
  ];

  const filteredDoctors = doctors.filter((doc) => {
    const matchesSpeciality =
      selectedSpeciality === 'all' || doc.speciality === selectedSpeciality;
    const matchesQuery =
      doc.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
      doc.speciality.toLowerCase().includes(searchQuery.toLowerCase()) ||
      doc.bio.toLowerCase().includes(searchQuery.toLowerCase());
    return matchesSpeciality && matchesQuery;
  });

  return (
    <div className="flex flex-col gap-4">
      {/* Header and Filter Controls */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-3 border-b border-hairline">
        <div>
          <h2 className="text-xl font-serif-clinical text-clinic-ink tracking-tight flex items-center gap-2">
            <Stethoscope className="w-5 h-5 text-clinic-accent" />
            Physician Directory & Availability
          </h2>
          <p className="text-xs text-clinic-muted mt-0.5">
            Real-time schedule ledger across the next 7 clinical days.
          </p>
        </div>

        {/* Search input */}
        <div className="flex items-center gap-2">
          <input
            type="text"
            placeholder="Search physician or condition..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="px-3 py-1.5 text-xs bg-clinic-surface border border-hairline rounded-lg focus:outline-none focus:border-clinic-accent text-clinic-ink placeholder:text-clinic-muted w-full sm:w-56"
          />
        </div>
      </div>

      {/* Speciality Filter Pills */}
      <div className="flex items-center gap-1.5 overflow-x-auto pb-1 scrollbar-none">
        {specialities.map((spec) => (
          <button
            key={spec}
            onClick={() => setSelectedSpeciality(spec)}
            className={`px-3 py-1 rounded-full text-xs font-medium capitalize whitespace-nowrap transition-colors ${
              selectedSpeciality === spec
                ? 'bg-clinic-accent text-white shadow-xs'
                : 'bg-clinic-surface hover:bg-clinic-subtle text-clinic-secondary border border-hairline'
            }`}
          >
            {spec === 'all' ? 'All Specialties' : spec}
          </button>
        ))}
      </div>

      {/* Doctors Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {filteredDoctors.map((doc) => {
          const availableCount = doc.slots.filter((s) => s.status === 'available').length;

          return (
            <div
              key={doc.id}
              className="bg-clinic-surface border border-hairline rounded-xl p-4 shadow-xs transition-shadow hover:shadow-sm flex flex-col justify-between"
            >
              <div>
                {/* Doctor Head Info */}
                <div className="flex items-start justify-between gap-2 mb-2">
                  <div>
                    <h3 className="font-semibold text-sm text-clinic-ink tracking-tight">
                      {doc.name}
                    </h3>
                    <div className="flex items-center gap-2 text-xs text-clinic-secondary mt-0.5">
                      <span className="font-medium text-clinic-accent">
                        {doc.speciality}
                      </span>
                      <span>•</span>
                      <span className="flex items-center gap-1 text-clinic-muted">
                        <MapPin className="w-3 h-3" />
                        {doc.room}
                      </span>
                    </div>
                  </div>

                  <span
                    className={`inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-mono-tabular ${
                      availableCount > 0
                        ? 'bg-emerald-50 text-emerald-800 border border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-300 dark:border-emerald-800'
                        : 'bg-stone-100 text-stone-600 border border-stone-200 dark:bg-stone-800 dark:text-stone-400'
                    }`}
                  >
                    {availableCount} open
                  </span>
                </div>

                <p className="text-xs text-clinic-secondary line-clamp-2 mb-3.5 leading-relaxed">
                  {doc.bio}
                </p>

                {/* Slots Matrix */}
                <div className="space-y-2">
                  <div className="text-[11px] uppercase tracking-wider font-mono-tabular text-clinic-muted">
                    Upcoming Open Slots
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {doc.slots.map((slot) => {
                      const isFlash = updatedSlotId === slot.id;
                      const isAvailable = slot.status === 'available';

                      return (
                        <button
                          key={slot.id}
                          disabled={!isAvailable}
                          onClick={() => onSelectSlot && onSelectSlot(doc, slot)}
                          title={
                            isAvailable
                              ? `${slot.date_display} at ${slot.time}`
                              : `Booked by ${slot.patient_name || 'caller'}`
                          }
                          className={`text-xs px-2.5 py-1 rounded-md font-mono-tabular transition-all duration-300 flex items-center gap-1 border ${
                            isFlash ? 'animate-row-flash ring-2 ring-clinic-accent' : ''
                          } ${
                            isAvailable
                              ? 'bg-clinic-surface hover:bg-clinic-accent hover:text-white border-hairline text-clinic-ink cursor-pointer active:scale-95'
                              : 'bg-stone-100/70 dark:bg-stone-800/40 text-stone-400 border-transparent line-through cursor-not-allowed opacity-60'
                          }`}
                        >
                          <span>{slot.time}</span>
                          <span className="text-[10px] opacity-75">
                            ({slot.date_display.split(' ')[0]})
                          </span>
                        </button>
                      );
                    })}
                  </div>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
