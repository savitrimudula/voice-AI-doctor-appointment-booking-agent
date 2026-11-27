"""Thread-safe in-memory clinic store for doctor availability, bookings, and cancellations.

Handles:
- Loading doctor profiles and generating relative 7-day slots from doctors.json
- Spoken phone number normalization (handling words, double/triple prefixes, formatting)
- Conflict detection: slot already booked, double booking by same phone number
- Slot release on cancellation
- Real-time event broadcasting to SSE and WebRTC channels
"""

import asyncio
from dataclasses import asdict, dataclass, field
import datetime
import json
import logging
import os
from pathlib import Path
import re
from typing import Any, AsyncGenerator, Dict, List, Optional

logger = logging.getLogger("clinic_store")
logger.setLevel(logging.INFO)

# Spoken number word mapping
WORD_TO_DIGIT: Dict[str, str] = {
    "zero": "0",
    "oh": "0",
    "o": "0",
    "one": "1",
    "two": "2",
    "to": "2",
    "too": "2",
    "three": "3",
    "four": "4",
    "for": "4",
    "five": "5",
    "six": "6",
    "seven": "7",
    "eight": "8",
    "ate": "8",
    "nine": "9",
}

MULTIPLIERS: Dict[str, int] = {
    "double": 2,
    "triple": 3,
    "quadruple": 4,
}


def normalize_phone_number(raw_input: str) -> str:
    """Normalize spoken or text phone numbers into a standard 10-digit format.

    Handles natural speech variations:
    - "nine eight seven six five four three two one zero"
    - "double five, triple zero"
    - "(415) 555-1234"
    - "415 555 1234"
    """
    if not raw_input or not isinstance(raw_input, str):
        raise ValueError("Phone number must be a non-empty string.")

    text = raw_input.lower().strip()

    # Expand multiplier phrases like 'double five' -> 'five five'
    for mult_word, count in MULTIPLIERS.items():
        pattern = re.compile(rf"\b{mult_word}\s+([a-z0-9]+)\b")

        def repl(match: re.Match) -> str:
            target = match.group(1)
            return " ".join([target] * count)

        text = pattern.sub(repl, text)

    # Tokenize words and convert number words to digits
    tokens = re.split(r"[\s\-\,\.\(\)]+", text)
    converted_chars: List[str] = []
    for token in tokens:
        if not token:
            continue
        if token in WORD_TO_DIGIT:
            converted_chars.append(WORD_TO_DIGIT[token])
        else:
            # Keep any explicit numeric digits in the token
            digits_in_token = re.sub(r"\D", "", token)
            if digits_in_token:
                converted_chars.append(digits_in_token)

    joined_digits = "".join(converted_chars)
    # Strip any leading +1 / 1 if user gave 11 digits
    if len(joined_digits) == 11 and joined_digits.startswith("1"):
        joined_digits = joined_digits[1:]

    if len(joined_digits) != 10:
        raise ValueError(
            f"Invalid phone number length ({len(joined_digits)} digits). "
            f"Expected a standard 10-digit number. Given: '{raw_input}'."
        )

    return joined_digits


def format_phone_display(phone: str) -> str:
    """Format 10-digit phone number as (XXX) XXX-XXXX."""
    if len(phone) == 10:
        return f"({phone[:3]}) {phone[3:6]}-{phone[6:]}"
    return phone


def format_phone_digits_spaced(phone: str) -> str:
    """Format phone digits spaced out for TTS readback, e.g. '4 1 5, 5 5 5, 1 2 3 4'."""
    clean = re.sub(r"\D", "", phone)
    if len(clean) == 10:
        area = " ".join(clean[:3])
        mid = " ".join(clean[3:6])
        last = " ".join(clean[6:])
        return f"{area}, {mid}, {last}"
    return " ".join(clean)


def mask_phone_number(phone: str) -> str:
    """Mask phone number for privacy display: (XXX) ***-1234."""
    clean = re.sub(r"\D", "", phone)
    if len(clean) == 10:
        return f"({clean[:3]}) ***-{clean[6:]}"
    return phone


@dataclass
class TimeSlot:
    id: str
    doctor_id: str
    date: str  # YYYY-MM-DD
    date_display: str  # e.g. "Tomorrow (Nov 28)"
    time: str  # e.g. "10:00 AM"
    duration_minutes: int
    status: str = "available"  # "available" | "booked"
    appointment_id: Optional[str] = None
    patient_name: Optional[str] = None
    phone_number: Optional[str] = None


@dataclass
class Doctor:
    id: str
    name: str
    speciality: str
    room: str
    bio: str
    slots: List[TimeSlot] = field(default_factory=list)


@dataclass
class Appointment:
    id: str
    doctor_id: str
    doctor_name: str
    speciality: str
    room: str
    slot_id: str
    date: str
    date_display: str
    time: str
    patient_name: str
    phone_number: str
    masked_phone: str
    status: str = "active"  # "active" | "cancelled"
    created_at: str = field(
        default_factory=lambda: datetime.datetime.now(datetime.timezone.utc).isoformat()
    )


class DoctorStore:
    """In-memory thread-safe store for doctors, slots, and appointments."""

    def __init__(self, data_path: Optional[str] = None):
        self._lock = asyncio.Lock()
        self._doctors: Dict[str, Doctor] = {}
        self._slots: Dict[str, TimeSlot] = {}
        self._appointments: Dict[str, Appointment] = {}
        # Active phone to appointment id mapping for fast double-booking check
        self._phone_to_active_appointment: Dict[str, str] = {}
        # Event broadcast queues for SSE
        self._subscribers: List[asyncio.Queue] = []

        if not data_path:
            base_dir = Path(__file__).resolve().parent
            data_path = str(base_dir / "data" / "doctors.json")
        self._data_path = data_path
        self._load_seed_data()

    def _load_seed_data(self) -> None:
        """Seed doctor data and generate dynamic dates relative to today."""
        if not os.path.exists(self._data_path):
            logger.warning(f"Seed file not found at {self._data_path}")
            return

        with open(self._data_path, "r", encoding="utf-8") as f:
            raw_docs = json.load(f)

        today = datetime.date.today()

        for doc_item in raw_docs:
            doc_id = doc_item["id"]
            slots: List[TimeSlot] = []

            for template in doc_item.get("slot_templates", []):
                day_offset = template["day_offset"]
                slot_date = today + datetime.timedelta(days=day_offset)
                date_iso = slot_date.isoformat()

                if day_offset == 0:
                    date_display = f"Today ({slot_date.strftime('%a, %b %d')})"
                elif day_offset == 1:
                    date_display = f"Tomorrow ({slot_date.strftime('%a, %b %d')})"
                else:
                    date_display = slot_date.strftime("%A, %b %d")

                time_str = template["time"]
                time_clean = time_str.replace(" ", "").replace(":", "")
                slot_id = f"slot_{doc_id}_{day_offset}_{time_clean}"

                slot = TimeSlot(
                    id=slot_id,
                    doctor_id=doc_id,
                    date=date_iso,
                    date_display=date_display,
                    time=time_str,
                    duration_minutes=template.get("duration_minutes", 30),
                    status="available",
                )
                slots.append(slot)
                self._slots[slot_id] = slot

            doctor = Doctor(
                id=doc_id,
                name=doc_item["name"],
                speciality=doc_item["speciality"],
                room=doc_item["room"],
                bio=doc_item["bio"],
                slots=slots,
            )
            self._doctors[doc_id] = doctor

        logger.info(f"Loaded {len(self._doctors)} doctors with {len(self._slots)} total slots.")

    async def broadcast_event(self, event_type: str, data: Dict[str, Any]) -> None:
        """Send an event payload to all active SSE subscribers."""
        payload = {"event": event_type, "data": data, "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat()}
        dead_queues = []
        for q in self._subscribers:
            try:
                q.put_nowait(payload)
            except Exception:
                dead_queues.append(q)
        for dead in dead_queues:
            if dead in self._subscribers:
                self._subscribers.remove(dead)

    def subscribe(self) -> asyncio.Queue:
        """Register a new SSE subscriber queue."""
        q: asyncio.Queue = asyncio.Queue()
        self._subscribers.append(q)
        return q

    def unsubscribe(self, q: asyncio.Queue) -> None:
        """Remove a disconnected SSE subscriber queue."""
        if q in self._subscribers:
            self._subscribers.remove(q)

    async def get_all_doctors(self) -> List[Dict[str, Any]]:
        """Return all doctors with their current slots."""
        async with self._lock:
            result = []
            for doc in self._doctors.values():
                doc_dict = asdict(doc)
                result.append(doc_dict)
            return result

    async def get_all_appointments(self) -> List[Dict[str, Any]]:
        """Return all appointments in reverse chronological order."""
        async with self._lock:
            appts = sorted(
                self._appointments.values(),
                key=lambda a: a.created_at,
                reverse=True,
            )
            return [asdict(a) for a in appts]

    async def check_doctor_availability(
        self,
        doctor_name: Optional[str] = None,
        speciality: Optional[str] = None,
        date: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Query available slots filtered by doctor name, speciality, or date."""
        async with self._lock:
            matched_doctors = list(self._doctors.values())

            if doctor_name:
                query = doctor_name.lower().replace("dr.", "").replace("doctor", "").strip()
                matched_doctors = [
                    d for d in matched_doctors
                    if query in d.name.lower() or query in d.id.lower()
                ]

            if speciality:
                spec_query = speciality.lower().strip()
                matched_doctors = [
                    d for d in matched_doctors
                    if spec_query in d.speciality.lower()
                ]

            available_slots: List[Dict[str, Any]] = []
            today_str = datetime.date.today().isoformat()

            for doc in matched_doctors:
                for slot in doc.slots:
                    if slot.status != "available":
                        continue
                    # Slot must not be in the past
                    if slot.date < today_str:
                        continue

                    # Filter by date if requested
                    if date:
                        d_norm = date.lower().strip()
                        date_matches = (
                            d_norm in slot.date
                            or d_norm in slot.date_display.lower()
                            or ("today" in d_norm and "today" in slot.date_display.lower())
                            or ("tomorrow" in d_norm and "tomorrow" in slot.date_display.lower())
                        )
                        if not date_matches:
                            continue

                    available_slots.append({
                        "slot_id": slot.id,
                        "doctor_id": doc.id,
                        "doctor_name": doc.name,
                        "speciality": doc.speciality,
                        "room": doc.room,
                        "date": slot.date,
                        "date_display": slot.date_display,
                        "time": slot.time,
                        "duration_minutes": slot.duration_minutes,
                    })

            return available_slots

    async def book_appointment(
        self,
        doctor_id: str,
        slot_id: str,
        patient_name: str,
        phone_number: str,
        confirmed: bool = False,
    ) -> Dict[str, Any]:
        """Book a doctor slot for a caller.

        Strictly enforces:
        1. confirmed=True (readback confirmation verification)
        2. Valid phone number normalization
        3. Double booking check (one active appointment per phone number)
        4. Slot availability check
        """
        # Hard requirement: explicit confirmed flag check in code
        if not confirmed:
            raise ValueError(
                "Confirmation required: You MUST read back the caller's phone number "
                "digit by digit, ask for explicit confirmation ('Is that correct?'), "
                "and only proceed with confirmed=true when they answer yes."
            )

        if not patient_name or not patient_name.strip():
            raise ValueError("Patient name is required to book an appointment.")

        norm_phone = normalize_phone_number(phone_number)

        async with self._lock:
            # Check for double-booking by this phone number
            if norm_phone in self._phone_to_active_appointment:
                existing_appt_id = self._phone_to_active_appointment[norm_phone]
                existing_appt = self._appointments.get(existing_appt_id)
                raise ValueError(
                    f"You already have an active appointment with {existing_appt.doctor_name} "
                    f"on {existing_appt.date_display} at {existing_appt.time}. "
                    "Please cancel your existing booking first if you wish to reschedule."
                )

            # Validate doctor exists
            doc = self._doctors.get(doctor_id)
            if not doc:
                # Attempt lookup by matching doctor_name if doctor_id wasn't exact
                matched = [
                    d for d in self._doctors.values()
                    if doctor_id.lower() in d.name.lower() or doctor_id.lower() in d.id.lower()
                ]
                if matched:
                    doc = matched[0]
                    doctor_id = doc.id
                else:
                    raise ValueError(f"Doctor '{doctor_id}' not found.")

            # Validate slot exists
            slot = self._slots.get(slot_id)
            if not slot:
                # Try finding slot inside the doctor's slots matching time/date
                found = None
                for s in doc.slots:
                    if s.id == slot_id or slot_id.lower() in s.time.lower():
                        found = s
                        break
                if found:
                    slot = found
                    slot_id = slot.id
                else:
                    raise ValueError(f"Slot '{slot_id}' not found for doctor {doc.name}.")

            # Slot availability check
            if slot.status != "available":
                raise ValueError(
                    f"Slot on {slot.date_display} at {slot.time} with {doc.name} "
                    "is already booked. Please choose an alternative slot."
                )

            # Generate appointment record
            appt_id = f"appt_{int(datetime.datetime.now().timestamp() * 1000)}"
            masked = mask_phone_number(norm_phone)
            appointment = Appointment(
                id=appt_id,
                doctor_id=doc.id,
                doctor_name=doc.name,
                speciality=doc.speciality,
                room=doc.room,
                slot_id=slot.id,
                date=slot.date,
                date_display=slot.date_display,
                time=slot.time,
                patient_name=patient_name.strip(),
                phone_number=norm_phone,
                masked_phone=masked,
                status="active",
            )

            # Mutate slot state
            slot.status = "booked"
            slot.appointment_id = appt_id
            slot.patient_name = patient_name.strip()
            slot.phone_number = norm_phone

            self._appointments[appt_id] = appointment
            self._phone_to_active_appointment[norm_phone] = appt_id

        # Broadcast events outside lock
        await self.broadcast_event("slot_updated", {
            "doctor_id": doc.id,
            "slot_id": slot.id,
            "status": "booked",
        })
        await self.broadcast_event("appointment_booked", asdict(appointment))

        logger.info(f"Booked appointment {appt_id} for {patient_name} with {doc.name} at {slot.time}")
        return asdict(appointment)

    async def cancel_appointment(
        self,
        phone_number: str,
        confirmed: bool = False,
    ) -> Dict[str, Any]:
        """Cancel an existing appointment by caller's phone number.

        Strictly enforces:
        1. confirmed=True (readback confirmation verification)
        2. Valid phone number normalization
        3. Active appointment existence check
        """
        if not confirmed:
            raise ValueError(
                "Confirmation required: You MUST read back the caller's phone number "
                "digit by digit, ask for explicit confirmation ('Is that correct?'), "
                "and only proceed with confirmed=true when they answer yes."
            )

        norm_phone = normalize_phone_number(phone_number)

        async with self._lock:
            if norm_phone not in self._phone_to_active_appointment:
                raise ValueError(
                    f"No active appointment was found for phone number {format_phone_display(norm_phone)}. "
                    "Please verify the number."
                )

            appt_id = self._phone_to_active_appointment.pop(norm_phone)
            appointment = self._appointments[appt_id]
            appointment.status = "cancelled"

            # Free the slot
            slot = self._slots.get(appointment.slot_id)
            if slot:
                slot.status = "available"
                slot.appointment_id = None
                slot.patient_name = None
                slot.phone_number = None

        # Broadcast events outside lock
        if slot:
            await self.broadcast_event("slot_updated", {
                "doctor_id": appointment.doctor_id,
                "slot_id": slot.id,
                "status": "available",
            })
        await self.broadcast_event("appointment_cancelled", asdict(appointment))

        logger.info(f"Cancelled appointment {appt_id} for phone {norm_phone}")
        return asdict(appointment)
