"""Unit tests for Aura Clinic DoctorStore and tool verification logic.

Tests:
1. Spoken phone number normalization (words, multipliers, formatting, invalid lengths)
2. Tool confirmation enforcement (confirmed=True required in code)
3. Slot availability queries by doctor name, specialty, and date
4. Booking flow and conflict detection (slot already taken, double-booking by same phone number)
5. Cancellation flow (slot release and re-availability, non-existent booking lookup)
6. Real-time event broadcasting to subscribers
"""

import asyncio
import pytest

from backend.store import (
    DoctorStore,
    format_phone_digits_spaced,
    format_phone_display,
    mask_phone_number,
    normalize_phone_number,
)


def test_phone_number_normalization_spoken_words():
    # Spoken individual digits
    assert normalize_phone_number("four one five five five five one two three four") == "4155551234"
    # Spoken with 'oh'
    assert normalize_phone_number("nine oh eight seven six five four three two one") == "9087654321"
    # Natural speech with 'double' and 'triple'
    assert normalize_phone_number("double five double six triple seven one two three") == "5566777123"
    # Formatted phone number
    assert normalize_phone_number("(415) 555-2671") == "4155552671"
    # 11 digits with country code 1
    assert normalize_phone_number("+1 415 555 9999") == "4155559999"


def test_phone_number_normalization_invalid():
    with pytest.raises(ValueError, match="Invalid phone number length"):
        normalize_phone_number("12345")  # Too short

    with pytest.raises(ValueError, match="Invalid phone number length"):
        normalize_phone_number("four one five five five five")  # Incomplete words

    with pytest.raises(ValueError, match="non-empty string"):
        normalize_phone_number("")


def test_phone_formatting_helpers():
    phone = "4155551234"
    assert format_phone_display(phone) == "(415) 555-1234"
    assert mask_phone_number(phone) == "(415) ***-1234"
    assert format_phone_digits_spaced(phone) == "4 1 5, 5 5 5, 1 2 3 4"


@pytest.mark.asyncio
async def test_store_seeding_and_availability():
    store = DoctorStore()
    doctors = await store.get_all_doctors()
    assert len(doctors) >= 5

    # Check availability without filters returns available slots
    slots = await store.check_doctor_availability()
    assert len(slots) > 0

    # Filter by specialty
    cardio_slots = await store.check_doctor_availability(speciality="Cardiology")
    assert all(s["speciality"] == "Cardiology" for s in cardio_slots)
    assert any("Jenkins" in s["doctor_name"] for s in cardio_slots)

    # Filter by doctor name
    chen_slots = await store.check_doctor_availability(doctor_name="Chen")
    assert all("Chen" in s["doctor_name"] for s in chen_slots)


@pytest.mark.asyncio
async def test_confirmation_enforcement():
    store = DoctorStore()
    slots = await store.check_doctor_availability()
    target_slot = slots[0]

    # Attempt booking without confirmation MUST fail
    with pytest.raises(ValueError, match="Confirmation required"):
        await store.book_appointment(
            doctor_id=target_slot["doctor_id"],
            slot_id=target_slot["slot_id"],
            patient_name="Alex Smith",
            phone_number="4155551234",
            confirmed=False,
        )

    # Attempt cancellation without confirmation MUST fail
    with pytest.raises(ValueError, match="Confirmation required"):
        await store.cancel_appointment(
            phone_number="4155551234",
            confirmed=False,
        )


@pytest.mark.asyncio
async def test_booking_and_conflicts():
    store = DoctorStore()
    subscriber_queue = store.subscribe()

    slots = await store.check_doctor_availability(doctor_name="Jenkins")
    assert len(slots) >= 2
    slot_a = slots[0]
    slot_b = slots[1]

    # Successful booking
    appt = await store.book_appointment(
        doctor_id=slot_a["doctor_id"],
        slot_id=slot_a["slot_id"],
        patient_name="Sarah Connor",
        phone_number="415-555-7890",
        confirmed=True,
    )
    assert appt["patient_name"] == "Sarah Connor"
    assert appt["phone_number"] == "4155557890"
    assert appt["status"] == "active"

    # Verify event emission
    event_1 = await asyncio.wait_for(subscriber_queue.get(), timeout=1.0)
    assert event_1["event"] == "slot_updated"
    assert event_1["data"]["status"] == "booked"

    event_2 = await asyncio.wait_for(subscriber_queue.get(), timeout=1.0)
    assert event_2["event"] == "appointment_booked"
    assert event_2["data"]["id"] == appt["id"]

    # Conflict 1: Attempt to book the already taken slot
    with pytest.raises(ValueError, match="already booked"):
        await store.book_appointment(
            doctor_id=slot_a["doctor_id"],
            slot_id=slot_a["slot_id"],
            patient_name="John Doe",
            phone_number="415-555-1111",
            confirmed=True,
        )

    # Conflict 2: Double-booking by the same phone number for another slot
    with pytest.raises(ValueError, match="already have an active appointment"):
        await store.book_appointment(
            doctor_id=slot_b["doctor_id"],
            slot_id=slot_b["slot_id"],
            patient_name="Sarah Connor",
            phone_number="415-555-7890",
            confirmed=True,
        )

    store.unsubscribe(subscriber_queue)


@pytest.mark.asyncio
async def test_cancellation_flow():
    store = DoctorStore()
    slots = await store.check_doctor_availability(doctor_name="Patel")
    slot = slots[0]

    # Book slot
    await store.book_appointment(
        doctor_id=slot["doctor_id"],
        slot_id=slot["slot_id"],
        patient_name="Michael Scott",
        phone_number="212-555-0199",
        confirmed=True,
    )

    # Cancel appointment
    cancelled = await store.cancel_appointment(
        phone_number="212-555-0199",
        confirmed=True,
    )
    assert cancelled["status"] == "cancelled"

    # Verify the slot is freed and available again
    available_again = await store.check_doctor_availability(doctor_name="Patel")
    assert any(s["slot_id"] == slot["slot_id"] for s in available_again)

    # Attempting to cancel again when no appointment is active raises ValueError
    with pytest.raises(ValueError, match="No active appointment was found"):
        await store.cancel_appointment(
            phone_number="212-555-0199",
            confirmed=True,
        )
