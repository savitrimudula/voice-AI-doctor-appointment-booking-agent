"""FastAPI application for Aura Clinic Voice AI Assistant.

Provides:
- REST endpoints for doctor availability and appointment ledger
- Server-Sent Events (SSE) stream for live updates (bookings, cancellations, slot status, transcripts)
- SmallWebRTC signaling endpoints for browser-based voice calls (offer and trickle ICE)
- CORS support for local frontend development
"""

import asyncio
from contextlib import asynccontextmanager
import json
import logging
import os
from typing import Any, AsyncGenerator, Dict, Optional

import aiohttp
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from pipecat.transports.smallwebrtc.connection import SmallWebRTCConnection
from pipecat.transports.smallwebrtc.request_handler import (
    IceCandidate,
    SmallWebRTCPatchRequest,
    SmallWebRTCRequest,
    SmallWebRTCRequestHandler,
)

from .pipeline import run_voice_pipeline
from .store import DoctorStore

# Load environment variables
load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("aura_app")

store: DoctorStore = DoctorStore()
request_handler: Optional[SmallWebRTCRequestHandler] = None
session: Optional[aiohttp.ClientSession] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global request_handler, session
    logger.info("Initializing Aura Clinic Voice AI backend services...")
    session = aiohttp.ClientSession()
    # Configure SmallWebRTC handler (multiple connection mode allows concurrent calls if needed)
    request_handler = SmallWebRTCRequestHandler()
    yield
    logger.info("Shutting down Aura Clinic Voice AI backend services...")
    if session and not session.closed:
        await session.close()
    if request_handler:
        await request_handler.close()


app = FastAPI(
    title="Aura Clinic Voice AI Backend",
    description="Browser-based voice assistant for doctor availability, bookings, and cancellations.",
    version="1.0.0",
    lifespan=lifespan,
)

# Enable CORS for Vite frontend (running on port 3000 or custom)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
async def health_check() -> Dict[str, Any]:
    """Basic health check and configuration status."""
    doctors = await store.get_all_doctors()
    appointments = await store.get_all_appointments()
    has_google = bool(os.getenv("GOOGLE_API_KEY"))
    has_elevenlabs = bool(os.getenv("ELEVENLABS_API_KEY"))
    return {
        "status": "healthy",
        "doctors_count": len(doctors),
        "appointments_count": len(appointments),
        "configured": {
            "google_gemini": has_google,
            "elevenlabs": has_elevenlabs,
            "gemini_model": os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
        },
    }


@app.get("/api/doctors")
async def get_doctors() -> JSONResponse:
    """Return all doctors with their relative 7-day available and booked slots."""
    doctors = await store.get_all_doctors()
    return JSONResponse(content={"doctors": doctors})


@app.get("/api/appointments")
async def get_appointments() -> JSONResponse:
    """Return all active and cancelled appointments."""
    appointments = await store.get_all_appointments()
    return JSONResponse(content={"appointments": appointments})


@app.post("/api/appointments/book")
async def manual_book(request: Request) -> JSONResponse:
    """Direct REST booking endpoint for dashboard or testing."""
    body = await request.json()
    try:
        appt = await store.book_appointment(
            doctor_id=body["doctor_id"],
            slot_id=body["slot_id"],
            patient_name=body["patient_name"],
            phone_number=body["phone_number"],
            confirmed=body.get("confirmed", True),
        )
        return JSONResponse(content={"success": True, "appointment": appt})
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        logger.error(f"Manual booking error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal booking error")


@app.post("/api/appointments/cancel")
async def manual_cancel(request: Request) -> JSONResponse:
    """Direct REST cancellation endpoint for dashboard or testing."""
    body = await request.json()
    try:
        cancelled = await store.cancel_appointment(
            phone_number=body["phone_number"],
            confirmed=body.get("confirmed", True),
        )
        return JSONResponse(content={"success": True, "cancelled_appointment": cancelled})
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        logger.error(f"Manual cancellation error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal cancellation error")


@app.get("/api/events")
async def sse_events(request: Request) -> StreamingResponse:
    """Server-Sent Events (SSE) stream emitting real-time updates to the dashboard.

    Emitted events:
    - appointment_booked
    - appointment_cancelled
    - slot_updated
    - transcript (interim and final)
    """
    queue = store.subscribe()

    async def event_generator() -> AsyncGenerator[str, None]:
        # Send initial connected heartbeat
        yield f"event: ping\ndata: {json.dumps({'status': 'connected'})}\n\n"
        try:
            while True:
                if await request.is_disconnected():
                    break
                try:
                    # Timeout periodically to send keepalive comments
                    event_payload = await asyncio.wait_for(queue.get(), timeout=15.0)
                    event_type = event_payload.get("event", "message")
                    event_data = json.dumps(event_payload.get("data", {}))
                    yield f"event: {event_type}\ndata: {event_data}\n\n"
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            store.unsubscribe(queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.post("/api/webrtc/offer")
async def webrtc_offer(request: Request) -> JSONResponse:
    """SmallWebRTC offer exchange endpoint.

    The browser client posts its SDP offer here. The backend initializes a
    SmallWebRTCConnection, launches the Pipecat pipeline in the background,
    and returns the SDP answer.
    """
    if not request_handler:
        raise HTTPException(status_code=500, detail="WebRTC handler not ready")

    body = await request.json()
    try:
        webrtc_req = SmallWebRTCRequest.from_dict(body)

        async def on_connection(conn: SmallWebRTCConnection) -> None:
            logger.info(f"New WebRTC peer connection established: {conn.pc_id}")
            # Launch the Pipecat pipeline as a background task
            asyncio.create_task(run_voice_pipeline(conn, store, session))

        answer = await request_handler.handle_web_request(webrtc_req, on_connection)
        return JSONResponse(content=answer)
    except Exception as e:
        logger.error(f"Error handling WebRTC offer: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.patch("/api/webrtc/offer")
async def webrtc_patch(request: Request) -> JSONResponse:
    """SmallWebRTC trickle ICE candidate exchange."""
    if not request_handler:
        raise HTTPException(status_code=500, detail="WebRTC handler not ready")

    body = await request.json()
    try:
        pc_id = body["pc_id"]
        raw_candidates = body.get("candidates", [])
        candidates = []
        for c in raw_candidates:
            if isinstance(c, dict):
                candidates.append(
                    IceCandidate(
                        candidate=c.get("candidate", ""),
                        sdp_mid=c.get("sdp_mid") or c.get("sdpMid", ""),
                        sdp_mline_index=c.get("sdp_mline_index") or c.get("sdpMLineIndex", 0),
                    )
                )
            else:
                candidates.append(c)

        patch_req = SmallWebRTCPatchRequest(pc_id=pc_id, candidates=candidates)
        await request_handler.handle_patch_request(patch_req)
        return JSONResponse(content={"status": "ok"})
    except Exception as e:
        logger.error(f"Error handling WebRTC patch: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))
