FRANZ_SYSTEM_TECHNICAL_REPORT = """
================================================================================
FRANZ SYSTEM — COMPLETE TECHNICAL ANALYSIS AND REFERENCE
================================================================================
Version:    5-MITM
Platform:   Python 3.13, Windows 11
Date:       2025-07-14

================================================================================
TABLE OF CONTENTS
================================================================================

  1.  System Overview
  2.  File Inventory and Responsibilities
  3.  Architecture Diagram
  4.  Detailed Message Flow
  5.  Panel Proxy (panel.py) — Internals
  6.  Dashboard (panel.html) — Internals
  7.  Agent Loop (main.py) — Internals
  8.  Executor (execute.py) — Internals
  9.  Screen Capture (capture.py) — Internals
  10. Input Simulation (tools.py) — Internals
  11. Configuration (config.py)
  12. MITM Firewall System
  13. SST (Single Source of Truth) Verification
  14. SSE Event Protocol
  15. REST API Reference
  16. Layout Engine (Quadrant System)
  17. Data Integrity Guarantees
  18. Concurrency Model
  19. Logging and Persistence
  20. Security Considerations
  21. Known Limitations
  22. Startup and Operation Guide

================================================================================
1. SYSTEM OVERVIEW
================================================================================

FRANZ is an autonomous computer-use agent with a real-time observation panel.
A Vision-Language Model (VLM) running in LM Studio observes screenshots of the
desktop and emits narrative text containing Python function calls.  These calls
are extracted and executed physically on the host machine (mouse clicks, typing,
dragging).  The results and a new screenshot are fed back to the VLM in the next
turn, forming a closed perception-action loop.

The panel sits between the agent and the VLM as an HTTP proxy.  It serves three
purposes simultaneously:

  (a) Wireshark — displays the exact request and response data exchanged
      between the agent and the VLM with zero truncation.
  (b) MITM Firewall — can hold, inspect, approve, reject, edit, or inject
      every VLM request before it reaches the upstream server.
  (c) Control Surface — pause/resume, configure tools, set crop regions,
      debug-execute actions manually.

The system consists of seven files with zero third-party dependencies beyond
the Python 3.13 standard library and the Windows ctypes API:

  panel.py     — HTTP proxy server and dashboard backend
  panel.html   — Single-page browser dashboard
  main.py      — Agent main loop
  execute.py   — Action extraction and execution subprocess
  capture.py   — GDI-based screen capture subprocess
  tools.py     — Win32 input simulation (mouse, keyboard, memory)
  config.py    — Runtime-reloadable configuration constants

================================================================================
2. FILE INVENTORY AND RESPONSIBILITIES
================================================================================

panel.py (approximately 550 lines)
───────────────────────────────────
  - HTTP server on 127.0.0.1:1234 (threaded, one thread per request)
  - Reverse proxy: forwards VLM requests to LM Studio on :1235
  - SSE (Server-Sent Events) broadcaster for live dashboard updates
  - MITM hold/approve/reject/edit/inject machinery
  - SST (Single Source of Truth) prefix verification with SHA-256
  - Turn logging to disk (JSON batches of 15, PNG screenshots)
  - In-memory turn store (200 entries) for on-demand screenshot fetch
  - Subprocess manager: launches, monitors, restarts main.py
  - Pause/unpause via filesystem sentinel files
  - Crop region and allowed-tools persistence (JSON files in run dir)
  - Debug executor endpoint (runs execute.py on demand)
  - Preview capture endpoint (live screen thumbnail)
  - Screen size endpoint (via capture.screen_size)

panel.html (approximately 700 lines)
─────────────────────────────────────
  - Four-quadrant display: VLM Input, VLM Output, Turn Info, Screenshot
  - Draggable cross-hair divider with pixel-perfect gap calculation
  - SSE consumer: receives turn data, pending requests, MITM mode changes
  - MITM control: approve/reject/edit/inject buttons with overlay editors
  - Turn navigation: first/prev/next/last, keyboard arrows, Home/End
  - Debug mode: editable text areas, prefill buttons, run executor
  - Region selection overlay: live preview, drag-select, apply crop
  - Tools overlay: enable/disable individual tool functions
  - Pause/resume button synced with server health polling
  - Auto-advance toggle for live-following new turns
  - On-demand screenshot fetch per turn (no base64 in SSE stream)

main.py (approximately 120 lines)
──────────────────────────────────
  - Agent main loop: execute → capture → infer → sleep → repeat
  - State persistence: story, turn counter, fail streak (state.json)
  - Story accumulation: previous VLM output + "\\n\\n" + executor feedback
  - Retry logic: 5 attempts with exponential backoff (1s → 16s)
  - No socket timeout on inference call (allows indefinite MITM hold)
  - Auto-pause after 8 consecutive malformed-action failures
  - Hot-reloads config.py every turn via importlib.reload()
  - Filesystem pause detection (PAUSED sentinel file)

execute.py (approximately 130 lines)
─────────────────────────────────────
  - Reads JSON from stdin: {raw, run_dir}
  - Extracts function calls from VLM output using AST parsing
  - Supports fenced code blocks (```python ... ```)
  - Filters by allowed tools (loaded from allowed_tools.json)
  - Executes calls in sandboxed namespace with restricted builtins
  - Runs capture.py subprocess for post-action screenshot
  - Returns JSON to stdout: {executed, extracted_code, malformed,
    screenshot_b64, feedback}
  - Generates human-readable feedback strings with error hints

capture.py (approximately 200 lines)
─────────────────────────────────────
  - Pure Win32 GDI screen capture via ctypes (no PIL/Pillow)
  - DPI-aware (calls SetProcessDpiAwareness(2))
  - Creates DIB sections for zero-copy pixel access
  - Crop support: extracts sub-region before resize
  - Resize via StretchBlt with HALFTONE mode
  - Pure-Python PNG encoder (IHDR + zlib-compressed IDAT + IEND)
  - Two entry points:
    - capture(crop=...) → full pipeline with config-based resize
    - preview_b64(max_width=800) → quick thumbnail for panel overlay
  - Subprocess mode: reads JSON from stdin, writes {screenshot_b64} to stdout

tools.py (approximately 200 lines)
───────────────────────────────────
  - Win32 SendInput wrapper for mouse and keyboard events
  - Seven tool functions: click, right_click, double_click, drag, write,
    remember, recall
  - Coordinate system: 0-1000 virtual → physical pixel remapping
  - Crop-aware remapping: coordinates map to crop region if active
  - Smooth mouse movement: 21-step cubic Hermite interpolation
  - Unicode text input via KEYEVENTF_UNICODE scan codes
  - Persistent memory: remember/recall backed by memory.json
  - Recording: all calls logged to _executed list for feedback generation
  - Physical/virtual mode: when physical=False, calls are recorded but
    not executed (for testing)

config.py (7 lines)
────────────────────
  - TEMPERATURE: float = 0.5
  - TOP_P: float = 0.8
  - MAX_TOKENS: int = 300
  - MODEL: str = "huihui-qwen3-vl-2b-instruct-abliterated"
  - WIDTH: int = 512  (capture resize width; 0 = native)
  - HEIGHT: int = 288  (capture resize height; 0 = native)
  - PHYSICAL_EXECUTION: bool = True
  - LOOP_DELAY: float = 2.0  (seconds between turns)
  - CAPTURE_DELAY: float = 1.0  (seconds before capture, lets animations settle)
  - CACHE_PROMPT: bool = True  (LM Studio KV cache hint)

================================================================================
3. ARCHITECTURE DIAGRAM
================================================================================

  ┌─────────────────────────────────────────────────────────────┐
  │                    BROWSER (panel.html)                     │
  │  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐      │
  │  │ VLM IN   │ │ VLM OUT  │ │ TURN INF │ │ SCREEN   │      │
  │  └──────────┘ └──────────┘ └──────────┘ └──────────┘      │
  │        SSE ◄────────────────────────────────────────┐      │
  │        XHR ──────────────────────────────────┐      │      │
  └──────────────────────────────────────────────┼──────┼──────┘
                                                 │      │
                                          ┌──────┴──────┴──────┐
                                          │   panel.py :1234   │
                                          │   HTTP Server      │
                                          │   ┌─────────────┐  │
                                          │   │ MITM Engine  │  │
                                          │   │ Pending Reg. │  │
                                          │   │ SSE Bcast    │  │
                                          │   │ SST Verify   │  │
                                          │   │ Turn Store   │  │
                                          │   │ Log Manager  │  │
                                          │   └─────────────┘  │
                                          │         │          │
                          ┌───────────────┼─────────┤          │
                          │               │         │          │
                    ┌─────┴─────┐   ┌─────┴─────┐   │          │
                    │  main.py  │   │ LM Studio │   │          │
                    │  Agent    │   │   :1235   │   │          │
                    │  Loop     │   │  (VLM)    │   │          │
                    └─────┬─────┘   └───────────┘   │          │
                          │                         │          │
                    ┌─────┴─────┐                   │          │
                    │execute.py │                   │          │
                    │ Subprocess│                   │          │
                    └─────┬─────┘                   │          │
                          │                         │          │
                 ┌────────┴────────┐                │          │
                 │   capture.py    │                │          │
                 │   tools.py      │                │          │
                 │   (Win32 API)   │                │          │
                 └─────────────────┘                │          │
                                                    │          │
                                          ┌─────────┴──────────┤
                                          │  panel_log/        │
                                          │  run_YYYYMMDD_.../  │
                                          │    turns_NNNN.json  │
                                          │    turn_NNNN.png    │
                                          │    state.json       │
                                          │    crop.json        │
                                          │    allowed_tools.json│
                                          │    memory.json      │
                                          │    PAUSED           │
                                          └────────────────────┘

================================================================================
4. DETAILED MESSAGE FLOW
================================================================================

Turn N lifecycle:

  1. main.py calls _run_executor(story) as a subprocess (execute.py)
     - execute.py extracts function calls from 'story' (previous VLM output)
     - Calls are executed via tools.py (physical mouse/keyboard actions)
     - capture.py takes a post-action screenshot
     - Returns: {executed, malformed, feedback, screenshot_b64}

  2. main.py calls _infer(story, feedback, screenshot_b64)
     - Constructs user_text = f"{story}\\n\\n{feedback}"
     - Builds OpenAI-compatible JSON payload:
       {
         "model": "...",
         "messages": [
           {"role": "system", "content": SYSTEM_PROMPT},
           {"role": "user", "content": [
             {"type": "text", "text": user_text},
             {"type": "image_url", "image_url": {"url": "data:image/png;base64,..."}}
           ]}
         ],
         "temperature": 0.5, "top_p": 0.8, "max_tokens": 300
       }
     - POSTs to http://localhost:1234/v1/chat/completions (panel proxy)

  3. panel.py do_POST() receives raw request bytes
     - _parse_req(raw): extracts model, sampling, message count, user text,
       image URI, system prompt — NO TRUNCATION
     - _verify_sst(sst_text): prefix check against previous VLM output

  4. MITM decision point:
     - If _mitm_mode is SET (manual mode):
       - Creates PendingRequest with unique ID
       - Stores in _pending registry
       - SSE broadcasts {"type": "pending", "id": ..., "turn": ..., "request": ...}
       - Thread BLOCKS on pending.event.wait() (no timeout)
       - Browser shows pending banner; human chooses:
         * Approve → _forward(original raw bytes) to LM Studio
         * Reject → return 403 to main.py
         * Edit → _forward(modified raw bytes) to LM Studio
         * Inject → return crafted response directly to main.py
       - SSE broadcasts {"type": "resolved", "id": ..., "decision": ...}
     - If _mitm_mode is CLEAR (auto mode):
       - _forward(raw_req) immediately to LM Studio :1235

  5. panel.py receives upstream response
     - _parse_resp(raw_resp): extracts vlm_text, finish_reason, usage, etc.
     - Stores vlm_text as _last_vlm for next turn's SST check
     - Returns raw response bytes verbatim to main.py
     - Builds full entry dict with all parsed fields (NO TRUNCATION)
     - _store_turn(): saves entry in memory (200-entry ring buffer)
     - _log_turn(): appends to disk batch (strips only image_data_uri)
     - _save_screenshot(): decodes base64 image, saves as PNG
     - SSE broadcasts entry (strips only image_data_uri for bandwidth)

  6. main.py receives response
     - Extracts choices[0].message.content as new 'story'
     - Saves state to state.json
     - Sleeps for LOOP_DELAY seconds
     - Goto step 1 for turn N+1

================================================================================
5. PANEL PROXY (panel.py) — INTERNALS
================================================================================

Threading Model:
  - Main thread: sleeps in while-True loop, handles KeyboardInterrupt
  - Server thread: srv.serve_forever() (daemon)
  - Per-request threads: Server.process_request() spawns daemon thread
  - Main.py manager thread: _run_main() launches/monitors subprocess
  - Pipe reader threads: two daemon threads per main.py instance
    (stdout, stderr)

Global State:
  _turns (int, lock-protected)       — monotonic turn counter
  _last_vlm (str|None, lock-prot.)   — previous VLM output for SST
  _main_proc (Popen, lock-protected) — main.py subprocess handle
  _sse_clients (list[Queue], lock)   — active SSE client queues
  _log_batch (list[dict], lock)      — pending log entries
  _pending (dict[str, Pending], lock) — MITM pending request registry
  _mitm_mode (Event)                 — SET = manual, CLEAR = auto
  _shutdown (Event)                  — SET = shutting down
  _turn_store (dict[int, dict], lock) — in-memory entry cache

SSE Queue Management:
  - Each client gets Queue(maxsize=2000)
  - On full: drain one old message and retry once
  - If still full: client is dropped from _sse_clients
  - No hard client cap (removed the previous 20-client limit)
  - Keepalive: ": keepalive\\n\\n" sent every 15 seconds of inactivity

Log Batching:
  - Entries accumulated in _log_batch
  - Flushed to disk every 15 entries or at shutdown
  - Filename: turns_NNNN_NNNN.json
  - image_data_uri stripped from disk logs (saved as separate PNG)
  - On flush failure: error logged, batch cleared (no retry)

Shutdown Sequence:
  1. _shutdown.set()
  2. _stop_main(): SIGTERM → wait 10s → SIGKILL → wait 5s
  3. Release all pending MITM requests (auto-approve)
  4. _flush_log(): write remaining batch to disk
  5. srv.shutdown(): stop accepting new connections

================================================================================
6. DASHBOARD (panel.html) — INTERNALS
================================================================================

Layout Engine (Quadrant System):
  - .main div is the layout container (position: relative)
  - Four .q divs positioned absolutely within .main
  - Divider position tracked by (sx, sy) in normalized [0.10, 0.90] range
  - GAP = 4px half-gap on each side of divider
  - On layout():
    * divX = round(width * sx), divY = round(height * sy)
    * TL: [0, divX-GAP] x [0, divY-GAP]
    * TR: [divX+GAP, width] x [0, divY-GAP]
    * BL: [0, divX-GAP] x [divY+GAP, height]
    * BR: [divX+GAP, width] x [divY+GAP, height]
    * Cross handle: 20x20px circle centered at (divX, divY)
  - Quadrant widths/heights guaranteed non-negative via Math.max(0, ...)
  - All four quadrants exactly tile the container minus the 2*GAP gap
  - layout() called on: window resize, cross drag, bar show/hide

Cross Drag:
  - mousedown on cross → drag=true, cursor=move
  - mousemove on document → update sx, sy from mouse position relative
    to .main bounding rect, call layout()
  - mouseup on document → drag=false, restore cursor
  - user-select: none during drag to prevent text selection

Height Recalculation:
  - recalcHeight() computes extra height consumed by optional bars:
    * debugBar visible: +32px
    * pendingBanner visible: +40px
  - Sets .main height to calc(100vh - header - controls - extra)
  - Calls layout() to reflow quadrants
  - Called at: init, debug toggle, pending show/hide

Screenshot Display:
  - SSE events do NOT include image_data_uri (too large)
  - When show(idx) is called, it fires XHR GET /turn/<n>/screenshot
  - Server returns {image_data_uri: "data:image/png;base64,..."}
    from in-memory turn store or from disk PNG file
  - If user navigates away before response arrives, stale update is
    suppressed by checking ci !== idx

Screen Size:
  - screenW and screenH initialized to 1920x1080
  - Updated every 5 seconds from /health response (screen_w, screen_h)
  - Used by region selection overlay for pixel coordinate calculation

XHR Helper:
  - All AJAX calls use the xhr() helper function
  - timeout = 0 (no timeout) to support arbitrarily long MITM holds
  - Content-Type: application/json set when body is not null
  - String bodies sent as-is; objects JSON-stringified

Overlay System:
  - Four overlays: regionOverlay, toolsOverlay, editOverlay, injectOverlay
  - Overlays use position:absolute, z-index:200, cover entire .main
  - Keyboard navigation suppressed when any overlay is visible
  - Each overlay has its own close/cancel mechanism

================================================================================
7. AGENT LOOP (main.py) — INTERNALS
================================================================================

State Machine:
  1. Load state from state.json (story, turn, fail_streak)
  2. Loop:
     a. Check PAUSED file → sleep-poll until removed
     b. Increment turn
     c. Reload config.py (hot-reload)
     d. Run executor subprocess with current story
     e. Collect feedback and screenshot
     f. Track fail streak (consecutive malformed-only turns)
     g. Auto-pause at fail_streak >= 8
     h. Call _infer(story, feedback, screenshot)
     i. Update story = VLM output (or "click(500, 500)" fallback)
     j. Save state
     k. Sleep LOOP_DELAY seconds

Inference (_infer):
  - Constructs multimodal user content (text + optional image)
  - No socket timeout on urlopen (allows MITM hold)
  - 5 retry attempts with exponential backoff (1, 2, 4, 8, 16 seconds)
  - Retries on URLError, HTTPError, TimeoutError, OSError
  - Raises RuntimeError after all attempts exhausted

Story Accumulation:
  - user_text = f"{story}\\n\\n{feedback}" when both are non-empty
  - story = VLM_output if non-empty, else "click(500, 500)"
  - This means each turn's input contains the full previous output
    as a prefix, followed by \\n\\n and the executor feedback
  - The SST check in panel.py verifies this prefix property

================================================================================
8. EXECUTOR (execute.py) — INTERNALS
================================================================================

Call Extraction Pipeline:
  1. Search for fenced code blocks (```python ... ```)
  2. If found, combine all fenced blocks; also include raw text
  3. Split all sources into lines, deduplicate
  4. For each line:
     a. Try ast.parse(line, mode="eval")
     b. Skip on SyntaxError
     c. Check if AST is a Call node
     d. Extract function name (Name or Attribute)
     e. Keep only if name is in allowed set

Execution:
  - Sandboxed namespace with restricted __builtins__
  - All tool functions injected into namespace
  - print() redirected to tools.write()
  - Each call compiled and eval'd individually
  - Exceptions caught per-call; error message with hint appended

Feedback Generation:
  - "action -> OK" for each executed call
  - Hint-enriched error messages for exceptions:
    * NameError: lists available functions
    * ValueError with "1000": reminds of coordinate range
    * TypeError: suggests checking function signature
  - "(Screenshot failed)" if capture returns empty

================================================================================
9. SCREEN CAPTURE (capture.py) — INTERNALS
================================================================================

GDI Pipeline:
  1. GetDC(0) — get screen device context
  2. CreateCompatibleDC — create memory DC
  3. CreateDIBSection — allocate DIB (32-bit BGRA, top-down)
  4. BitBlt — copy screen pixels to DIB
  5. Read DIB bits via ctypes.from_address

Crop: Extract sub-rectangle from BGRA buffer by row-wise memcpy.

Resize: StretchBlt with HALFTONE mode (high-quality downscale).

PNG Encoding (pure Python):
  - BGRA → RGBA conversion with alpha=255
  - Filter type 0 (None) for each row
  - zlib.compress(level=6) for IDAT
  - Minimal valid PNG: IHDR + IDAT + IEND

Two modes:
  - capture(crop=...): full pipeline, uses config WIDTH/HEIGHT
  - preview_b64(max_width=800): quick thumbnail, no crop

DPI Awareness:
  - SetProcessDpiAwareness(2) called at module load
  - Ensures GetSystemMetrics returns physical pixel dimensions

================================================================================
10. INPUT SIMULATION (tools.py) — INTERNALS
================================================================================

Coordinate System:
  - All tool functions accept coordinates in 0-1000 range
  - _remap(v, dim) converts to physical pixels:
    * Without crop: pixel = (v / 1000) * screen_dimension
    * With crop: pixel = crop_start + (v / 1000) * crop_size

Mouse Movement:
  - _smooth_move(): 21-step cubic Hermite interpolation
  - Each step: 10ms sleep (total ~200ms for full movement)
  - Uses absolute coordinates via MOUSEEVENTF_ABSOLUTE
  - Coordinates normalized to 0-65535 range for SendInput

Click Timing:
  - Move to target → 120ms pause → down → 20ms → up
  - Double-click: same + 60ms pause + second click

Drag:
  - Move to start → 80ms → button down → 60ms → move to end → 60ms → up

Keyboard:
  - Unicode via KEYEVENTF_UNICODE scan codes
  - \\r filtered out; \\n sent as 0x000D
  - Each character: key down + key up events

Memory:
  - remember(text): append to memory.json in run_dir
  - recall(): read memory.json, format as bullet list
  - Returns "(no memories yet)" if file doesn't exist

================================================================================
11. CONFIGURATION (config.py)
================================================================================

  TEMPERATURE      float   0.5    Sampling temperature for VLM
  TOP_P            float   0.8    Nucleus sampling parameter
  MAX_TOKENS       int     300    Maximum output tokens per turn
  MODEL            str     ...    Model name sent in API requests
  WIDTH            int     512    Screenshot resize width (0=native)
  HEIGHT           int     288    Screenshot resize height (0=native)
  PHYSICAL_EXECUTION bool  True   Whether to actually send input events
  LOOP_DELAY       float   2.0    Seconds between turns (minimum 1.0)
  CAPTURE_DELAY    float   1.0    Seconds to wait before capture
  CACHE_PROMPT     bool    True   Send cache_prompt hint to LM Studio

Hot-reloaded every turn via importlib.reload(config).
Changes take effect on the next turn without restart.

================================================================================
12. MITM FIREWALL SYSTEM
================================================================================

Activation:
  - Browser: click "MITM: Off" button → POST /mitm/enable
  - Server: _mitm_mode.set()
  - SSE broadcast: {"type": "mitm_mode", "enabled": true}
  - All subsequent VLM requests are held for human approval

Deactivation:
  - Browser: click "MITM: On" button → POST /mitm/disable
  - Server: _mitm_mode.clear(), auto-approve all pending
  - SSE broadcast: {"type": "mitm_mode", "enabled": false}

Request Lifecycle (manual mode):
  1. panel.py receives POST from main.py
  2. Creates PendingRequest(id, turn, raw_request, parsed, created)
  3. Stores in _pending[id]
  4. SSE broadcasts {"type": "pending", ...}
  5. Handler thread blocks on pending.event.wait() — NO TIMEOUT
  6. Browser shows pending banner with four action buttons
  7. Human clicks one:

     APPROVE: POST /pending/<id>/approve
       → decision = "approved", event.set()
       → _forward(original raw) to LM Studio
       → return upstream response to main.py

     REJECT: POST /pending/<id>/reject
       → decision = "rejected", event.set()
       → return 403 {"error": "Rejected by operator"} to main.py

     EDIT: Opens edit overlay with full request JSON
       → Human modifies JSON
       → POST /pending/<id>/edit (body = modified JSON)
       → decision = "edited", edited_raw = body, event.set()
       → _forward(edited_raw) to LM Studio
       → return upstream response to main.py

     INJECT: Opens inject overlay with response JSON template
       → Human writes custom response
       → POST /pending/<id>/inject (body = crafted response JSON)
       → decision = "injected", injected_response = body, event.set()
       → return crafted response directly to main.py (no LM Studio call)

  8. SSE broadcasts {"type": "resolved", "id": ..., "decision": ...}
  9. Browser hides pending banner

Deadlock Prevention:
  - Each request is handled in its own daemon thread
  - Blocking one thread does not affect SSE, other requests, or admin endpoints
  - On shutdown: all pending requests are auto-approved
  - On MITM disable: all pending requests are auto-approved

Timeout Coordination:
  - main.py has NO socket timeout on inference calls
  - main.py blocks indefinitely until panel responds
  - Human review can take arbitrarily long without causing timeouts
  - Each turn is independent; blocking one turn does not affect system state

================================================================================
13. SST (SINGLE SOURCE OF TRUTH) VERIFICATION
================================================================================

Purpose:
  Verify that each turn's input correctly preserves the previous turn's
  output as a prefix, ensuring the VLM's narrative continuity is not broken.

Expected Invariant:
  current_input.startswith(previous_output)
  followed by "\\n\\n" separator and executor feedback

Implementation (_verify_sst in panel.py):
  1. Retrieve _last_vlm (previous VLM output, stored globally)
  2. If None (first turn): return match=True
  3. If current_input.startswith(previous_output):
     - Check if remainder starts with "\\n\\n"
     - Return match=True with prefix_match=True, has_separator info
     - Include prev_sha256 (first 16 hex chars of SHA-256)
  4. If not a prefix match:
     - Find first divergence position
     - Return match=False with diverge_pos, prev_sha256, sst_prefix_sha256

Hash Details:
  - Uses hashlib.sha256 (deterministic, cryptographic)
  - NOT Python's built-in hash() (non-deterministic across runs)
  - prev_sha256: SHA-256 of full previous output, truncated to 16 hex chars
  - sst_prefix_sha256: SHA-256 of current input's first prev_len chars

Known Limitations:
  - When story is empty (first turn or after failure), main.py sends only
    feedback without prefix → SST will show "First turn" (prev=None)
  - When VLM returns empty output and main.py falls back to
    "click(500, 500)", the SST check on the next turn will fail because
    panel.py stored the empty string, but main.py used the fallback

================================================================================
14. SSE EVENT PROTOCOL
================================================================================

Connection: Browser connects to GET /events (EventSource)

Event Format: "data: {json}\\n\\n" (standard SSE)

Event Types:

  {"type": "connected"}
    Sent immediately on connection.  No payload.

  {"type": "mitm_mode", "enabled": true|false}
    Sent when MITM mode is toggled.  Browser updates button state.

  {"type": "pending", "id": "...", "turn": N, "request": {...}, "sst_check": {...}}
    Sent when a VLM request is held in MITM mode.
    request contains all parsed fields EXCEPT image_data_uri.
    Browser shows pending banner and populates quadrants.

  {"type": "resolved", "id": "...", "decision": "approved|rejected|edited|injected"}
    Sent when a pending request is resolved.
    Browser hides pending banner.

  {turn, timestamp, latency_ms, request, response, sst_check}
    Normal turn data (no "type" field).
    request.feedback_text contains FULL user input text (no truncation).
    request.image_data_uri is EXCLUDED (fetched on demand via XHR).
    response.vlm_text contains FULL VLM output text.
    Browser appends to turns[] array and updates display.

Keepalive: ": keepalive\\n\\n" sent every 15 seconds of inactivity.

================================================================================
15. REST API REFERENCE
================================================================================

GET  /                          → panel.html (dashboard)
GET  /events                    → SSE stream
GET  /health                    → {status, turn, uptime_s, sse_clients,
                                   main_running, paused, mitm_mode,
                                   screen_w, screen_h}
GET  /preview                   → {image_b64}  (live screen thumbnail)
GET  /crop                      → {x1,y1,x2,y2} or {}
GET  /allowed_tools             → ["click", "right_click", ...]
GET  /pending                   → [{id, turn, decision, created, request}, ...]
GET  /pending/<id>              → {id, turn, decision, created, request,
                                   raw_request_size}
GET  /mitm_mode                 → {mitm: true|false}
GET  /turn/<n>/screenshot       → {image_data_uri} or 404

POST /v1/chat/completions       → Proxy to LM Studio (with MITM intercept)
POST /pause                     → {paused: true, ok: bool}
POST /unpause                   → {paused: false, ok: bool}
POST /crop                      → {ok: bool, crop: {...}}
POST /allowed_tools             → {ok: bool, tools: [...]}
POST /debug/execute             → {executed, malformed, feedback, screenshot_b64}
POST /mitm/enable               → {mitm: true}
POST /mitm/disable              → {mitm: false}
POST /pending/<id>/approve      → {ok: true, id, decision}
POST /pending/<id>/reject       → {ok: true, id, decision}
POST /pending/<id>/edit         → {ok: true, id, decision}
                                   (body = replacement request JSON)
POST /pending/<id>/inject       → {ok: true, id, decision}
                                   (body = crafted response JSON)

================================================================================
16. LAYOUT ENGINE (QUADRANT SYSTEM)
================================================================================

The four-quadrant layout is controlled by two normalized coordinates (sx, sy)
representing the divider intersection position within the .main container.

Coordinate Space:
  sx, sy ∈ [0.10, 0.90]  (clamped)
  Default: sx=0.55, sy=0.50

Pixel Calculation:
  divX = round(width * sx)    — horizontal divider center
  divY = round(height * sy)   — vertical divider center
  GAP = 4                     — half-gap in pixels

  TL: left=0, top=0, width=divX-GAP, height=divY-GAP
  TR: left=divX+GAP, top=0, width=w-divX-GAP, height=divY-GAP
  BL: left=0, top=divY+GAP, width=divX-GAP, height=h-divY-GAP
  BR: left=divX+GAP, top=divY+GAP, width=w-divX-GAP, height=h-divY-GAP

Guarantees:
  - TL.right + 2*GAP + TR.width = total width  (exact)
  - TL.bottom + 2*GAP + BL.height = total height  (exact)
  - All widths and heights clamped to >= 0
  - Cross handle (20x20px) centered exactly at (divX, divY)
  - Cross visible at all times (background + border colors set in CSS)

Recalculation Triggers:
  - Window resize event
  - Cross drag (mousemove)
  - Debug bar show/hide
  - Pending banner show/hide
  - Initial page load

================================================================================
17. DATA INTEGRITY GUARANTEES
================================================================================

Zero Truncation Policy:
  - feedback_text: FULL user input text (no [:200] truncation)
  - vlm_text: FULL VLM output text
  - SSE broadcasts: all text fields sent in full
  - Only image_data_uri excluded from SSE (available on demand via
    /turn/<n>/screenshot)

Data Paths and What's Preserved:

  Component           feedback_text   vlm_text   image_data_uri
  ─────────────────   ─────────────   ────────   ──────────────
  Raw request/resp    ✓ (full)        ✓ (full)   ✓ (full)
  Panel parsing       ✓ (full)        ✓ (full)   ✓ (full)
  SSE broadcast       ✓ (full)        ✓ (full)   ✗ (excluded)
  Disk log            ✓ (full)        ✓ (full)   ✗ (saved as PNG)
  In-memory store     ✓ (full)        ✓ (full)   ✓ (full, 200 turns)
  On-demand fetch     n/a             n/a        ✓ (from store or PNG)

================================================================================
18. CONCURRENCY MODEL
================================================================================

Thread Inventory (steady state):
  1. Main thread: sleep loop (signal handler)
  2. Server thread: srv.serve_forever()
  3. Main.py manager thread: _run_main()
  4. Stdout pipe reader thread (daemon)
  5. Stderr pipe reader thread (daemon)
  6. N request handler threads (one per active request, daemon)
  7. M SSE handler threads (one per connected browser, daemon)

Lock Inventory:
  _turns_lock       — protects _turns counter
  _last_vlm_lock    — protects _last_vlm string
  _main_lock        — protects _main_proc reference
  _sse_lock         — protects _sse_clients list
  _log_lock         — protects _log_batch and _log_start
  _pending_lock     — protects _pending registry
  _turn_store_lock  — protects _turn_store dict

Thread Safety:
  - All shared state accessed under appropriate locks
  - PendingRequest.event is a threading.Event (thread-safe by design)
  - _mitm_mode is a threading.Event (thread-safe by design)
  - _shutdown is a threading.Event (thread-safe by design)
  - queue.Queue operations are thread-safe by design
  - No deadlock risk: no lock is held while acquiring another lock

MITM Blocking:
  - When MITM is active, the request handler thread blocks on event.wait()
  - This does NOT block other threads (SSE, admin endpoints, other requests)
  - The blocked thread is a daemon thread; it dies automatically on shutdown

================================================================================
19. LOGGING AND PERSISTENCE
================================================================================

Run Directory Structure:
  panel_log/
    run_20250714_123456/
      turns_0001_0015.json    — batch of 15 turn entries
      turns_0016_0030.json    — next batch
      turn_0001.png           — screenshot for turn 1
      turn_0002.png           — screenshot for turn 2
      state.json              — agent state (story, turn, fail_streak)
      crop.json               — crop region {x1,y1,x2,y2}
      allowed_tools.json      — ["click", "write", ...]
      memory.json             — ["memory 1", "memory 2", ...]
      PAUSED                  — sentinel file (presence = paused)

Turn Entry Schema (JSON):
  {
    "turn": 1,
    "timestamp": "2025-07-14T12:34:56.789",
    "latency_ms": 1234.5,
    "request": {
      "model": "...",
      "feedback_text": "...(full text)...",
      "has_image": true,
      "sampling": {"temperature": 0.5, "top_p": 0.8, "max_tokens": 300},
      "messages_count": 2,
      "system_prompt": "...",
      "body_size": 123456,
      "parse_error": null
    },
    "response": {
      "status": 200,
      "response_id": "chatcmpl-...",
      "created": 1720960496,
      "system_fingerprint": "...",
      "vlm_text": "...(full text)...",
      "vlm_text_length": 234,
      "finish_reason": "stop",
      "usage": {"prompt_tokens": 100, "completion_tokens": 50, "total_tokens": 150},
      "body_size": 567,
      "parse_error": null,
      "error": ""
    },
    "sst_check": {
      "verified": true,
      "match": true,
      "prev_available": true,
      "prefix_match": true,
      "has_separator": true,
      "prev_len": 200,
      "sst_len": 450,
      "prev_sha256": "a1b2c3d4e5f6g7h8",
      "detail": "Prefix match (200 chars), separator=yes"
    }
  }

  Note: image_data_uri is EXCLUDED from disk logs (saved as separate PNG).
  In-memory turn store retains image_data_uri for 200 turns.

================================================================================
20. SECURITY CONSIDERATIONS
================================================================================

Execute.py Sandboxing:
  - Restricted __builtins__: only safe functions (range, int, str, etc.)
  - No import, exec, eval, open, __import__, os, sys in namespace
  - Only whitelisted tool functions available
  - Each call parsed as AST before execution; only Call nodes accepted
  - Function name must match allowed set (configurable via panel)

Network Exposure:
  - panel.py binds to 127.0.0.1 only (not exposed to network)
  - LM Studio on 127.0.0.1:1235 (not exposed to network)
  - No authentication on panel endpoints (local-only assumption)
  - No TLS (local loopback, not needed)

Physical Execution:
  - tools.py uses SendInput (Win32 API) for physical mouse/keyboard
  - PHYSICAL_EXECUTION config flag can disable physical actions
  - Allowed tools configurable at runtime via panel

MITM Trust Model:
  - The panel operator is trusted to approve/reject/edit/inject
  - No authentication on approval endpoints (local-only assumption)
  - Injected responses are returned verbatim; operator responsible for
    valid JSON structure

================================================================================
21. KNOWN LIMITATIONS
================================================================================

  1. Single-agent only: one main.py instance at a time.  _last_vlm is
     a single global; concurrent agents would corrupt SST state.

  2. No SSE replay: if the browser reconnects, it receives no historical
     turns.  The turns[] array in JavaScript is lost on page reload.

  3. Log batch loss: up to 14 turn entries may be lost if the process
     crashes between flushes (every 15 entries).

  4. In-memory turn store: limited to 200 entries.  Older screenshots
     fall back to disk PNG files (which are always written).

  5. No multi-message conversation: the OpenAI payload always contains
     exactly two messages (system + user).  Full conversation history
     is accumulated in the user message text itself.

  6. Story fallback: when VLM returns empty/whitespace output, main.py
     substitutes "click(500, 500)".  This breaks SST on the next turn
     because panel.py stored the empty string as _last_vlm.

  7. Edit overlay limitation: the edit UI reconstructs a request JSON
     from parsed fields.  If the original request had additional fields
     (e.g., cache_prompt), they may be lost in the edited version.

  8. Capture subprocess: every screenshot spawns a new Python process.
     This adds ~100-200ms overhead per turn on Windows.

  9. PNG encoder: pure Python, no compression optimization.  Large
     screenshots (4K) may take 1-2 seconds to encode.

  10. No streaming support: LM Studio streaming mode is not supported.
      The proxy waits for the full response before returning to main.py.

================================================================================
22. STARTUP AND OPERATION GUIDE
================================================================================

Prerequisites:
  - Python 3.13 (Windows 11)
  - LM Studio running on http://127.0.0.1:1235 with a VLM loaded
  - All seven files in the same directory

Startup:
  1. Start LM Studio and load the model specified in config.py
  2. Configure LM Studio server to listen on port 1235
  3. Run: python panel.py
  4. Panel will:
     a. Create panel_log/run_<timestamp>/ directory
     b. Start HTTP server on http://127.0.0.1:1234
     c. Wait 10 seconds, then launch main.py as subprocess
  5. Open browser to http://127.0.0.1:1234

Normal Operation:
  - Dashboard auto-advances to show each new turn
  - Use arrow keys or nav buttons to browse turn history
  - VLM Input (top-left) shows full text sent to the model
  - VLM Output (top-right) shows full model response
  - Turn Info (bottom-left) shows metadata and SST status
  - Screenshot (bottom-right) shows the screen capture sent with the request

MITM Operation:
  1. Click "MITM: Off" button → becomes "MITM: On" (purple)
  2. Next VLM request will show a purple pending banner
  3. Review the input in the VLM Input quadrant
  4. Choose action:
     - Approve: forward as-is to LM Studio
     - Reject: return error to main.py (turn is skipped)
     - Edit & Send: modify request JSON in overlay, then forward
     - Inject Response: craft a response without calling LM Studio
  5. Click "MITM: On" again to return to auto mode

Pause/Resume:
  - Click "Pause" button → main.py stops sending requests
  - Click "Resume" → main.py continues from where it left off
  - Auto-pause triggers after 8 consecutive malformed-action turns

Debug Mode:
  - Click "Debug" button → top quadrants become editable textareas
  - Use prefill buttons to insert example tool calls
  - Click "Run Executor" to execute tool calls without VLM involvement
  - Results shown in bottom quadrants (metadata + screenshot)

Region Selection:
  - Click "Select Region" → opens overlay with live screen preview
  - Drag to select crop region (updates every 3 seconds)
  - Click "Apply Crop" to save → subsequent captures use this region
  - Click "Clear Selection" to return to full screen

Tools Configuration:
  - Click "Tools" → opens overlay with checkbox list
  - Uncheck tools to prevent the executor from running them
  - Changes take effect on the next turn

Configuration Changes:
  - Edit config.py with a text editor
  - Changes are picked up automatically on the next turn
  - No restart required

Shutdown:
  - Press Ctrl+C in the panel.py terminal
  - Panel will terminate main.py, flush logs, and exit cleanly

================================================================================
END OF TECHNICAL REPORT
================================================================================
"""