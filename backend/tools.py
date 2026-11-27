"""Pipecat function tool definitions and handlers for Aura Clinic.

Registers three primary tools:
1. check_doctor_availability(doctor_name?, speciality?, date?)
2. book_appointment(doctor_id, slot_id, patient_name, phone_number, confirmed: bool)
3. cancel_appointment(phone_number, confirmed: bool)

Strictly enforces readback confirmation in code: tools require `confirmed: true`.
If confirmed is missing or False, the tool returns an explicit error instructing
the model to read the phone number back digit by digit first.
"""

import json
import logging
import time
from typing import Any, Callable, Dict, List

from pipecat.adapters.llm.schemas.function_schema import FunctionSchema
from pipecat.services.llm_service import FunctionCallParams

from .store import DoctorStore, format_phone_display

logger = logging.getLogger("clinic_tools")
logger.setLevel(logging.INFO)


def create_tools_schema() -> List[FunctionSchema]:
    """Define the function schemas exposed to the Gemini LLM service."""
    return [
        FunctionSchema(
            name="check_doctor_availability",
            description=(
                "Check available appointment slots for doctors. Filter by doctor name, "
                "medical speciality (Cardiology, Dermatology, Pediatrics, Orthopedics, "
                "General Medicine, Neurology), or date (e.g. 'today', 'tomorrow', or 'YYYY-MM-DD')."
            ),
            properties={
                "doctor_name": {
                    "type": "string",
                    "description": "Optional name of the doctor (e.g., 'Jenkins', 'Dr. Chen').",
                },
                "speciality": {
                    "type": "string",
                    "description": "Optional medical specialty (e.g., 'Cardiology', 'Pediatrics').",
                },
                "date": {
                    "type": "string",
                    "description": "Optional target date or day (e.g., 'today', 'tomorrow', '2026-11-28').",
                },
            },
            required=[],
        ),
        FunctionSchema(
            name="book_appointment",
            description=(
                "Book an appointment for a patient. CRITICAL: You MUST have already read "
                "the phone number back to the caller digit-by-digit and received their explicit "
                "confirmation before calling this tool with confirmed: true."
            ),
            properties={
                "doctor_id": {
                    "type": "string",
                    "description": "The unique doctor id (e.g. 'doc_jenkins') or doctor name.",
                },
                "slot_id": {
                    "type": "string",
                    "description": "The exact slot ID to book (e.g. 'slot_doc_jenkins_0_1000AM').",
                },
                "patient_name": {
                    "type": "string",
                    "description": "Full name of the patient.",
                },
                "phone_number": {
                    "type": "string",
                    "description": "The caller's 10-digit phone number as spoken.",
                },
                "confirmed": {
                    "type": "boolean",
                    "description": (
                        "MUST be true. You must have read the digits back to the caller "
                        "and received an explicit 'yes' before setting this to true."
                    ),
                },
            },
            required=["doctor_id", "slot_id", "patient_name", "phone_number", "confirmed"],
        ),
        FunctionSchema(
            name="cancel_appointment",
            description=(
                "Cancel an active appointment using the caller's phone number. "
                "CRITICAL: You MUST read the phone number back digit-by-digit and get "
                "explicit confirmation before setting confirmed: true."
            ),
            properties={
                "phone_number": {
                    "type": "string",
                    "description": "The 10-digit phone number associated with the booking.",
                },
                "confirmed": {
                    "type": "boolean",
                    "description": (
                        "MUST be true. You must have read the digits back to the caller "
                        "and received an explicit 'yes' before setting this to true."
                    ),
                },
            },
            required=["phone_number", "confirmed"],
        ),
    ]


def register_tool_handlers(llm_service: Any, store: DoctorStore) -> None:
    """Register Python handlers on the Pipecat LLM service with structured logging."""

    async def handle_check_availability(params: FunctionCallParams) -> None:
        start_time = time.perf_counter()
        args = params.arguments
        doctor_name = args.get("doctor_name")
        speciality = args.get("speciality")
        date = args.get("date")

        logger.info(
            f"[TOOL CALL] check_doctor_availability | "
            f"doctor_name={doctor_name}, speciality={speciality}, date={date}"
        )

        try:
            slots = await store.check_doctor_availability(
                doctor_name=doctor_name,
                speciality=speciality,
                date=date,
            )
            elapsed_ms = (time.perf_counter() - start_time) * 1000
            logger.info(f"[TOOL SUCCESS] check_doctor_availability found {len(slots)} slots ({elapsed_ms:.1f}ms)")

            if not slots:
                result = {
                    "status": "no_availability",
                    "message": "No available slots found for the specified criteria. Offer to check other dates or doctors.",
                    "slots": [],
                }
            else:
                # Present top 4 slots cleanly to avoid overwhelming TTS audio output
                sample_slots = slots[:4]
                result = {
                    "status": "success",
                    "total_available": len(slots),
                    "slots": sample_slots,
                }
            await params.result_callback(result)
        except Exception as e:
            logger.error(f"[TOOL ERROR] check_doctor_availability failed: {e}", exc_info=True)
            await params.result_callback({"status": "error", "message": str(e)})

    async def handle_book_appointment(params: FunctionCallParams) -> None:
        start_time = time.perf_counter()
        args = params.arguments
        doctor_id = args.get("doctor_id")
        slot_id = args.get("slot_id")
        patient_name = args.get("patient_name")
        phone_number = args.get("phone_number")
        confirmed = args.get("confirmed", False)

        logger.info(
            f"[TOOL CALL] book_appointment | "
            f"doctor_id={doctor_id}, slot_id={slot_id}, patient={patient_name}, "
            f"phone={phone_number}, confirmed={confirmed}"
        )

        try:
            # Code-enforced confirmation check
            if not confirmed:
                logger.warning("[TOOL REJECTED] book_appointment rejected: confirmed is False")
                await params.result_callback({
                    "status": "confirmation_required",
                    "error": (
                        "ACTION REJECTED: You have not verified the phone number. "
                        "You MUST read the phone number back digit by digit to the caller "
                        "and ask: 'Is that correct?'. Only call this tool again after they say yes."
                    ),
                })
                return

            appointment = await store.book_appointment(
                doctor_id=doctor_id,
                slot_id=slot_id,
                patient_name=patient_name,
                phone_number=phone_number,
                confirmed=confirmed,
            )
            elapsed_ms = (time.perf_counter() - start_time) * 1000
            logger.info(f"[TOOL SUCCESS] book_appointment booked {appointment['id']} ({elapsed_ms:.1f}ms)")
            await params.result_callback({
                "status": "success",
                "message": (
                    f"Appointment successfully confirmed for {appointment['patient_name']} "
                    f"with {appointment['doctor_name']} on {appointment['date_display']} at {appointment['time']}."
                ),
                "appointment": appointment,
            })
        except ValueError as ve:
            logger.warning(f"[TOOL VALIDATION ERROR] book_appointment: {ve}")
            await params.result_callback({
                "status": "error",
                "error_type": "validation_error",
                "message": str(ve),
            })
        except Exception as e:
            logger.error(f"[TOOL ERROR] book_appointment unhandled: {e}", exc_info=True)
            await params.result_callback({
                "status": "error",
                "error_type": "server_error",
                "message": f"Could not book appointment: {str(e)}",
            })

    async def handle_cancel_appointment(params: FunctionCallParams) -> None:
        start_time = time.perf_counter()
        args = params.arguments
        phone_number = args.get("phone_number")
        confirmed = args.get("confirmed", False)

        logger.info(f"[TOOL CALL] cancel_appointment | phone={phone_number}, confirmed={confirmed}")

        try:
            # Code-enforced confirmation check
            if not confirmed:
                logger.warning("[TOOL REJECTED] cancel_appointment rejected: confirmed is False")
                await params.result_callback({
                    "status": "confirmation_required",
                    "error": (
                        "ACTION REJECTED: You have not verified the phone number. "
                        "You MUST read the phone number back digit by digit to the caller "
                        "and ask: 'Is that correct?'. Only call this tool again after they say yes."
                    ),
                })
                return

            cancelled = await store.cancel_appointment(
                phone_number=phone_number,
                confirmed=confirmed,
            )
            elapsed_ms = (time.perf_counter() - start_time) * 1000
            logger.info(f"[TOOL SUCCESS] cancel_appointment cancelled {cancelled['id']} ({elapsed_ms:.1f}ms)")
            await params.result_callback({
                "status": "success",
                "message": (
                    f"Appointment for {cancelled['patient_name']} with {cancelled['doctor_name']} "
                    f"on {cancelled['date_display']} has been successfully cancelled and the slot is now open."
                ),
                "cancelled_appointment": cancelled,
            })
        except ValueError as ve:
            logger.warning(f"[TOOL VALIDATION ERROR] cancel_appointment: {ve}")
            await params.result_callback({
                "status": "error",
                "error_type": "validation_error",
                "message": str(ve),
            })
        except Exception as e:
            logger.error(f"[TOOL ERROR] cancel_appointment unhandled: {e}", exc_info=True)
            await params.result_callback({
                "status": "error",
                "error_type": "server_error",
                "message": f"Could not cancel appointment: {str(e)}",
            })

    # Register each tool with the Pipecat LLM service
    llm_service.register_function("check_doctor_availability", handle_check_availability)
    llm_service.register_function("book_appointment", handle_book_appointment)
    llm_service.register_function("cancel_appointment", handle_cancel_appointment)
    logger.info("Registered 3 Pipecat tool handlers: check_doctor_availability, book_appointment, cancel_appointment")
