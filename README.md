# Aura Clinic — Voice AI Doctor Appointment Assistant

An end-to-end, browser-based Voice AI Doctor Appointment Assistant powered by **Pipecat 1.17**, **Google Gemini 2.5 Flash**, **ElevenLabs STT & TTS**, **SmallWebRTC**, and a responsive editorial-clinical dashboard in **React 19 + TypeScript + Tailwind CSS**.

The voice assistant allows patients to check physician availability across medical departments, book consultations, and cancel bookings via voice alone. Caller identity is validated strictly by spoken 10-digit phone number, backed by code-enforced digit-by-digit readback verification.

---

## Architecture Diagram

```mermaid
flowchart TD
    subgraph Client ["Browser Client (React 19 + TypeScript)"]
        UI["Clinical Dashboard (3-Zone Layout)"]
        Phone["Phone Call Mockup (Waveform & Transcript)"]
        WebAudio["Web Audio Analyser & Synthesizer"]
        SmallWebRTC_Client["Pipecat Client + SmallWebRTC"]
        SSE_Client["EventSource (/api/events)"]
    end

    subgraph Backend ["FastAPI + Pipecat Backend (Python 3.11)"]
        Server["FastAPI Server (:8000)"]
        Store["DoctorStore (Thread-Safe In-Memory)"]
        SSE_Server["SSE Broadcast Engine"]
        
        subgraph Pipeline ["Pipecat Voice Pipeline"]
            InputTransport["SmallWebRTC Input Transport"]
            RTVI["RTVI Processor"]
            VAD["Silero VAD Analyzer"]
            STT["ElevenLabs Streaming STT"]
            ContextAgg["LLM Context Aggregator"]
            LLM["Google Gemini 2.5 Flash"]
            TTS["ElevenLabs Streaming TTS"]
            OutputTransport["SmallWebRTC Output Transport"]
        end

        subgraph Tools ["Function Tool Handlers"]
            T1["check_doctor_availability"]
            T2["book_appointment (confirmed: true)"]
            T3["cancel_appointment (confirmed: true)"]
        end
    end

    UI --> SmallWebRTC_Client
    SmallWebRTC_Client <-->|WebRTC Media Stream| InputTransport
    OutputTransport <-->|WebRTC Audio Out| Phone
    Server <-->|SDP Offer / Answer| SmallWebRTC_Client
    SSE_Server -->|appointment_booked, slot_updated| SSE_Client
    SSE_Client --> UI

    InputTransport --> RTVI --> VAD --> STT --> ContextAgg --> LLM --> TTS --> OutputTransport
    LLM <-->|Tool Calling| Tools
    Tools <-->|Lock-guarded Mutations| Store
    Store -->|Events| SSE_Server
```

---

## Key Features

1. **End-to-End Speech Pipeline**:
   - **Browser Mic** -> **SmallWebRTC** -> **Silero VAD** -> **ElevenLabs STT** -> **Google Gemini 2.5 Flash** -> **ElevenLabs TTS** -> **Browser Audio**.
2. **Strict Code-Enforced Confirmation**:
   - The LLM must read back the phone number digit by digit and receive explicit caller agreement.
   - Tools require `confirmed: true`. Calling tools without confirmation returns an immediate rejection forcing verification.
3. **Natural Spoken Normalization & Validation**:
   - Spoken numbers like *"four one five five five five one two three four"* or *"double five triple zero"* normalize to 10 clean digits.
   - Rejects invalid digit counts with actionable error messages.
4. **Resilient Clinical Conflict Handling**:
   - Prevents double-booking by the same telephone number.
   - Flags already-taken slots and offers nearest alternatives.
   - Gracefully recovers if no appointment is found during cancellation.
5. **Real-time Live Sync Dashboard**:
   - Server-Sent Events (`/api/events`) stream updates to the ledger and slot chips without polling.
   - CSS animations (`animate-row-flash`) visually highlight affected rows when bookings or cancellations occur.
6. **Crafted Physical Phone Screen**:
   - Device bezel, punch-hole notch, status bar ("9:41", "5G"), live timer, mute, and end-call controls.
   - Live Web Audio `AnalyserNode` waveform responding to both user and bot speech.
   - Synthesized Web Audio ring and end-call chimes (zero external audio files).
   - Sliding booking confirmation card upon successful reservation.
   - Responsive full-screen mobile sheet on small viewports.

---

## Why Google Gemini Flash?

We selected **Google Gemini 2.5 Flash** (`gemini-2.5-flash`) via the Pipecat Google LLM service because:
1. **Low Time-to-First-Token (TTFT)**: Crucial for natural conversational voice latency, eliminating awkward pauses.
2. **Reliable Function Calling**: Accurately outputs typed JSON tool arguments (`check_doctor_availability`, `book_appointment`, `cancel_appointment`) without hallucinations.
3. **Generous Free Tier**: Requires only a free Google AI Studio API key, eliminating subscription barriers.
4. **Configurability**: Model identifier is fully configurable via the `GEMINI_MODEL` environment variable.

---

## Tool Descriptions

| Tool Name | Parameters | Description |
| :--- | :--- | :--- |
| `check_doctor_availability` | `doctor_name?`, `speciality?`, `date?` | Queries open slots across 6 clinic specialties for the next 7 days. |
| `book_appointment` | `doctor_id`, `slot_id`, `patient_name`, `phone_number`, `confirmed: bool` | Books an open slot. Enforces `confirmed: true` and 10-digit phone verification. |
| `cancel_appointment` | `phone_number`, `confirmed: bool` | Releases a previously booked slot back into circulation. Enforces `confirmed: true`. |

---

## Project Structure

```
├── backend/
│   ├── app.py                 # FastAPI application, REST endpoints, SSE, WebRTC signaling
│   ├── pipeline.py            # Pipecat audio pipeline (SmallWebRTC, STT, Gemini, TTS, VAD)
│   ├── tools.py               # Tool function schemas, confirmation checks, structured logging
│   ├── store.py               # Thread-safe in-memory clinic store, phone normalizer, SSE bus
│   ├── prompts.py             # System prompt optimized for spoken TTS responses
│   ├── data/
│   │   └── doctors.json       # Seed data for 6 doctors across specialties & relative slots
│   ├── tests/
│   │   └── test_store_and_tools.py # Unit tests for store, tools, conflicts, and normalizer
│   └── requirements.txt       # Pinned backend dependencies
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── DoctorCatalog.tsx       # Physicians directory & interactive slot chips
│   │   │   ├── AppointmentsLedger.tsx  # Live appointments ledger table with flash highlights
│   │   │   ├── PhoneCallModal.tsx      # Phone bezel, live transcript, controls, booking card
│   │   │   ├── Waveform.tsx            # Web Audio AnalyserNode responsive waveform
│   │   │   └── Header.tsx              # Editorial clinical header & sync indicator
│   │   ├── audio/
│   │   │   └── sounds.ts               # Web Audio synthesized ring tone and end-call chime
│   │   ├── types.ts                    # TypeScript schemas
│   │   ├── App.tsx                     # Main state container & WebRTC client lifecycle
│   │   └── index.css                   # Theme tokens, Instrument Serif typography, flash keyframes
│   ├── package.json
│   └── vite.config.ts
├── .env.example               # Example configuration file
├── PIPELINE.md                # Concise plainspoken review of the pipeline
├── DEMO_SCRIPT.md             # Walkthrough script & sample caller dialogue for video
└── README.md
```

---

## Setup & Running

### Prerequisites
- Python 3.11+
- Node.js 18+ and npm

### 1. Environment Variables
Create a `.env` file in the project root:
```bash
cp .env.example .env
```
Fill in your API keys:
```ini
GOOGLE_API_KEY=your_google_gemini_key
ELEVENLABS_API_KEY=your_elevenlabs_key
ELEVENLABS_VOICE_ID=21m00Tcm4TlvDq8ikWAM
GEMINI_MODEL=gemini-2.5-flash
```

### 2. Run the Backend
```bash
# In the project root:
python -m venv venv
.\venv\Scripts\activate          # On Windows (or source venv/bin/activate on Unix)
pip install -r backend/requirements.txt
uvicorn backend.app:app --host 127.0.0.1 --port 8000 --reload
```

### 3. Run the Frontend
```bash
# In another terminal:
cd frontend
npm install
npm run dev
```
Open **`http://localhost:3000`** in Chrome or Edge.

---

## Running Unit Tests

Run the test suite covering telephone normalization, confirmation enforcement, booking conflicts, and slot cancellations:
```bash
.\venv\Scripts\pytest backend\tests -v
```

---

## Known Limitations

1. **Local Media Permissions**: The browser must be granted microphone access to initiate the WebRTC audio stream. In headless environments, a mock device or manual grant is needed.
2. **Third-Party Rate Limits**: Free tier Google Gemini and ElevenLabs accounts have concurrency and RPM limits. If rate-limited, tool errors return user-friendly spoken warnings.
3. **Ephemerality**: Mock doctor slots and appointments are held in an in-memory thread-safe store seeded on startup from `doctors.json`. Restarting the backend server resets the ledger.
