# Voice Pipeline Architecture & Review

I built this pipeline around Pipecat 1.17 to connect the browser directly to Gemini and ElevenLabs without relying on paid third-party orchestrators.

When a caller speaks, browser audio streams over WebRTC through SmallWebRTC into Silero VAD for local voice activity detection. Speech frames pass to ElevenLabs streaming STT. Spoken transcripts aggregate into an LLM context fed to Google Gemini 2.5 Flash, chosen for its fast time-to-first-token and native tool-calling capabilities on the free tier. When Gemini invokes tools (`check_doctor_availability`, `book_appointment`, `cancel_appointment`), Python handlers validate telephone normalization, conflict rules, and mandatory digit-by-digit readback confirmations before returning structured results. Model output streams to ElevenLabs TTS, returning audio tracks to the browser peer connection.

I used AI to draft the initial boilerplate across Pipecat’s newest modules, but manually verified all class signatures (`SmallWebRTCTransport`, `GoogleLLMService`, `RTVIProcessor`), fixed deprecated APIs, and confirmed WebRTC signaling end to end.
