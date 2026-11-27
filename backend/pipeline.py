"""Pipecat pipeline orchestrating the voice interaction.

Pipeline Architecture:
Browser Mic -> SmallWebRTC Transport Input
           -> RTVI Processor (transcripts & control)
           -> Silero VAD (voice activity detection)
           -> ElevenLabs STT (streaming speech-to-text)
           -> LLM User Context Aggregator
           -> Google Gemini Flash LLM (tool execution & reasoning)
           -> ElevenLabs TTS (natural speech synthesis)
           -> SmallWebRTC Transport Output (browser audio track)
           -> LLM Assistant Context Aggregator
"""

import asyncio
import logging
import os
from typing import Any, Optional

import aiohttp
from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.frames.frames import (
    Frame,
    InterimTranscriptionFrame,
    LLMFullResponseEndFrame,
    LLMTextFrame,
    TranscriptionFrame,
)
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.task import PipelineParams, PipelineTask
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import LLMContextAggregatorPair
from pipecat.processors.audio.vad_processor import VADProcessor
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor
from pipecat.processors.frameworks.rtvi.observer import RTVIObserver
from pipecat.processors.frameworks.rtvi.processor import RTVIProcessor
from pipecat.services.elevenlabs.stt import ElevenLabsSTTService
from pipecat.services.elevenlabs.tts import ElevenLabsTTSService
from pipecat.services.google.llm import GoogleLLMService
from pipecat.transports.base_transport import TransportParams
from pipecat.transports.smallwebrtc.connection import SmallWebRTCConnection
from pipecat.transports.smallwebrtc.transport import SmallWebRTCTransport

from .prompts import CLINIC_SYSTEM_PROMPT
from .store import DoctorStore
from .tools import create_tools_schema, register_tool_handlers

logger = logging.getLogger("clinic_pipeline")
logger.setLevel(logging.INFO)


class TranscriptBroadcaster(FrameProcessor):
    """Intercepts transcription and LLM text frames to broadcast live to SSE subscribers."""

    def __init__(self, store: DoctorStore, **kwargs):
        super().__init__(**kwargs)
        self._store = store

    async def process_frame(self, frame: Frame, direction: FrameDirection):
        await super().process_frame(frame, direction)

        try:
            if isinstance(frame, InterimTranscriptionFrame):
                asyncio.create_task(
                    self._store.broadcast_event(
                        "transcript",
                        {"role": "user", "text": frame.text, "is_final": False},
                    )
                )
            elif isinstance(frame, TranscriptionFrame):
                asyncio.create_task(
                    self._store.broadcast_event(
                        "transcript",
                        {"role": "user", "text": frame.text, "is_final": True},
                    )
                )
            elif isinstance(frame, LLMTextFrame):
                asyncio.create_task(
                    self._store.broadcast_event(
                        "transcript",
                        {"role": "assistant", "text": frame.text, "is_final": False},
                    )
                )
            elif isinstance(frame, LLMFullResponseEndFrame):
                asyncio.create_task(
                    self._store.broadcast_event(
                        "transcript",
                        {"role": "assistant", "text": "", "is_final": True},
                    )
                )
        except Exception as e:
            logger.debug(f"Broadcast frame exception: {e}")

        await self.push_frame(frame, direction)


async def run_voice_pipeline(
    connection: SmallWebRTCConnection,
    store: DoctorStore,
    aiohttp_session: aiohttp.ClientSession,
) -> None:
    """Build and run a dedicated Pipecat voice pipeline for an active WebRTC peer connection."""
    google_api_key = os.getenv("GOOGLE_API_KEY", "")
    elevenlabs_api_key = os.getenv("ELEVENLABS_API_KEY", "")
    gemini_model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    elevenlabs_voice_id = os.getenv("ELEVENLABS_VOICE_ID", "21m00Tcm4TlvDq8ikWAM")  # Rachel

    if not google_api_key:
        logger.warning(
            "GOOGLE_API_KEY is not set. GoogleLLMService will fail if real LLM calls are executed."
        )
    if not elevenlabs_api_key:
        logger.warning(
            "ELEVENLABS_API_KEY is not set. ElevenLabs STT/TTS will fail if real voice calls are executed."
        )

    logger.info(f"Initializing voice pipeline with Gemini model '{gemini_model}' and ElevenLabs voice '{elevenlabs_voice_id}'")

    # 1. WebRTC Transport
    transport_params = TransportParams(
        audio_in_enabled=True,
        audio_out_enabled=True,
    )
    transport = SmallWebRTCTransport(
        webrtc_connection=connection,
        params=transport_params,
    )

    # 2. Silero VAD
    vad_analyzer = SileroVADAnalyzer()
    vad_processor = VADProcessor(vad_analyzer=vad_analyzer)

    # 3. Speech-to-Text (ElevenLabs STT)
    stt_service = ElevenLabsSTTService(
        api_key=elevenlabs_api_key or "placeholder_key",
        aiohttp_session=aiohttp_session,
    )

    # 4. LLM Service (Google Gemini)
    llm_service = GoogleLLMService(
        api_key=google_api_key or "placeholder_key",
        model=gemini_model,
    )

    # 5. Text-to-Speech (ElevenLabs TTS)
    tts_service = ElevenLabsTTSService(
        api_key=elevenlabs_api_key or "placeholder_key",
        voice_id=elevenlabs_voice_id,
    )

    # 6. Tools and Context
    tools = create_tools_schema()
    context = LLMContext(
        messages=[
            {"role": "system", "content": CLINIC_SYSTEM_PROMPT},
        ],
        tools=tools,
    )
    context_aggregator = LLMContextAggregatorPair(context=context)

    # Register the three tool handlers
    register_tool_handlers(llm_service, store)

    # 7. RTVI for client-server protocol
    rtvi_processor = RTVIProcessor()
    rtvi_observer = RTVIObserver(rtvi_processor=rtvi_processor)

    # 8. Live SSE Transcript Broadcaster
    transcript_broadcaster = TranscriptBroadcaster(store=store)

    # 9. Assemble Pipeline
    pipeline = Pipeline([
        transport.input(),
        rtvi_processor,
        vad_processor,
        stt_service,
        transcript_broadcaster,
        context_aggregator.user(),
        llm_service,
        tts_service,
        transport.output(),
        context_aggregator.assistant(),
    ])

    task = PipelineTask(
        pipeline,
        params=PipelineParams(allow_interruptions=True),
        observers=[rtvi_observer],
    )

    # Handle client disconnect cleanly
    @connection.event_handler("closed")
    async def on_closed(_conn: SmallWebRTCConnection):
        logger.info(f"WebRTC connection {_conn.pc_id} closed, cancelling pipeline task.")
        await task.cancel()

    runner = PipelineRunner()
    logger.info(f"Starting pipeline runner for connection {connection.pc_id}")

    try:
        await runner.run(task)
    except asyncio.CancelledError:
        logger.info(f"Pipeline task for {connection.pc_id} was cancelled gracefully.")
    except Exception as e:
        logger.error(f"Error in pipeline runner for {connection.pc_id}: {e}", exc_info=True)
    finally:
        logger.info(f"Pipeline finished for connection {connection.pc_id}")
