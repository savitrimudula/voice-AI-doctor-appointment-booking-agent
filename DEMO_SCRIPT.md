# Demo Video Walkthrough Script: Aura Voice AI Doctor Booking

**Target Duration**: 2 minutes 30 seconds  
**Objective**: Demonstrate real-time doctor availability search, strict telephone digit readback verification, appointment booking with instant dashboard synchronization, conflict handling, and cancellation.

---

## 1. Introduction (0:00 - 0:25)
* **Visual**: Show the Aura Clinic dashboard on desktop. Point out the clean editorial-clinical layout: the 6 physician profiles on the left (Cardiology, Dermatology, Pediatrics, Orthopedics, General Medicine, Neurology) with relative 7-day slot chips, the live Appointments Ledger on the right, and the active SSE sync indicator in the header.
* **Spoken**:
  > *"Welcome to Aura Clinic's Voice AI Doctor Assistant. This dashboard tracks real-time clinic schedules and consultation ledgers. We're going to launch our voice assistant, verify doctor availability, book an appointment using voice alone, and watch our live ledger update without refreshing."*

---

## 2. Launching the Phone Interface (0:25 - 0:45)
* **Visual**: Click **"Launch Voice Assistant"** in the top bar. The physical mobile phone bezel appears with speaker slit, camera punch hole, status bar ("9:41", "5G"), and audio visualizer.
* **Action**: Click **"Start Call with Assistant"**. The subtle dual-tone ringing chime plays, transitioning cleanly to "Active Call" with the live call timer.
* **Spoken**:
  > *"Clicking 'Launch Voice Assistant' opens our physical phone mockup. When we initiate the call, the Web Audio engine synthesizes a gentle ringing tone, connects over SmallWebRTC, and prepares our pipeline."*

---

## 3. Live Dialogue: Availability & Booking (0:45 - 1:45)
* **Dialogue**:
  * **Assistant (Aura)**: *"Hello, thank you for calling Aura Health Clinic. How may I help you today?"*
  * **Caller**: *"Hi, I'd like to check if Dr. Jenkins in Cardiology has any openings tomorrow."*
  * **Assistant (Aura)**: *(calls `check_doctor_availability`)*  
    *"Dr. Jenkins has openings tomorrow at nine in the morning and eleven thirty in the morning. Which time suits you best?"*
  * **Caller**: *"Nine in the morning works great. My name is Eleanor Vance."*
  * **Assistant (Aura)**: *"Wonderful, Eleanor. Could you please share your ten digit phone number?"*
  * **Caller**: *"Sure, it's four one five, five five five, one two three four."*
  * **Assistant (Aura)**: *(Enforces mandatory readback rule)*  
    *"Let me verify that number: four one five, five five five, one two three four. Is that correct?"*
  * **Caller**: *"Yes, that's correct."*
  * **Assistant (Aura)**: *(Calls `book_appointment` with `confirmed: true`)*  
    *"Your appointment with Dr. Jenkins is confirmed for tomorrow at nine in the morning. We look forward to seeing you!"*

* **Visual Highlights**:
  * The **live audio waveform** animates dynamically during caller and assistant speech.
  * The **Booking Confirmation Card** slides up inside the phone screen with Dr. Jenkins, tomorrow's date & time, and the masked phone number `(415) ***-1234`.
  * In the background dashboard, Dr. Jenkins' 9:00 AM slot chip flips to booked, and the top row of the **Appointments Ledger flashes in clinical green** with Eleanor Vance's active consultation.

---

## 4. Conflict & Cancellation Flow (1:45 - 2:20)
* **Dialogue**:
  * **Caller**: *"Actually, something just came up for tomorrow. Can I cancel that appointment?"*
  * **Assistant (Aura)**: *"I can certainly help you cancel. Please confirm your ten-digit phone number."*
  * **Caller**: *"It's four one five, five five five, one two three four."*
  * **Assistant (Aura)**: *"To confirm cancellation: four one five, five five five, one two three four. Is that right?"*
  * **Caller**: *"Yes, please cancel it."*
  * **Assistant (Aura)**: *(Calls `cancel_appointment` with `confirmed: true`)*  
    *"Your appointment has been cancelled and the slot has been released back to the schedule."*

* **Visual Highlights**:
  * The Appointments Ledger flashes as Eleanor Vance's status updates to **Cancelled (Slot Released)**.
  * Dr. Jenkins' 9:00 AM slot immediately becomes available again in real time.

---

## 5. Wrap-up (2:20 - 2:30)
* **Action**: Click the red End Call button in the phone mockup. The Web Audio end-call chime plays softly.
* **Spoken**:
  > *"The call ends with a clean Web Audio chime. Every tool call was validated in Python with strict phone readback enforcement, and our dashboard synchronized live over Server-Sent Events. Thank you!"*
