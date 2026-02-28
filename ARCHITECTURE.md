# ClipChat — Architecture & Data Model

> **Version:** 1.0  
> **Date:** 13 February 2026  
> **Author:** Auto-generated from codebase analysis

---

## Table of Contents

1. [System Overview](#1-system-overview)
2. [High-Level Architecture](#2-high-level-architecture)
3. [Component Breakdown](#3-component-breakdown)
4. [Data Flow](#4-data-flow)
5. [Data Models & Schemas](#5-data-models--schemas)
6. [API Contracts](#6-api-contracts)
7. [File & Directory Structure](#7-file--directory-structure)
8. [Frontend Architecture](#8-frontend-architecture)
9. [RAG (Retrieval-Augmented Generation)](#9-rag-retrieval-augmented-generation)
10. [Video Processing Pipeline](#10-video-processing-pipeline)
11. [Deployment Architecture](#11-deployment-architecture)
12. [Security & Configuration](#12-security--configuration)
13. [Design Decisions & Trade-offs](#13-design-decisions--trade-offs)

---

## 1. System Overview

**ClipChat** is an AI-powered video conversation tool that lets users chat with the transcript of any video. It combines chunked video playback with a RAG-enhanced chat interface powered by Azure OpenAI.

### Core Capabilities

| Capability | Description |
|---|---|
| **Multi-video library** | Landing page with catalogue of processed videos |
| **Video upload & processing** | Drag-and-drop upload with automatic transcription (faster-whisper) |
| **Chunked video playback** | Videos split into GitHub-hostable chunks (<95MB each) |
| **Synchronised transcript** | Searchable, clickable transcript synced with video playback |
| **RAG-powered chat** | Client-side keyword-based retrieval feeding transcript context to LLM |
| **SSE streaming** | Real-time token-by-token response streaming |
| **Cost tracking** | Session and lifetime token/cost tracking with AUD pricing |
| **Admin controls** | Configurable system prompt, RAG parameters, and generation settings |

---

## 2. High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                          USER'S BROWSER                             │
│                                                                     │
│  ┌───────────────┐  ┌──────────────┐  ┌──────────────────────────┐ │
│  │  Landing Page  │  │ Video Player │  │      Chat Interface      │ │
│  │  ─────────────│  │  ──────────  │  │  ────────────────────    │ │
│  │  Video Library │  │  Chunked     │  │  RAG Context Builder     │ │
│  │  Upload Zone   │  │  Playback    │  │  SSE Stream Reader       │ │
│  │  Delete Mgmt   │  │  Timeline    │  │  Markdown Renderer       │ │
│  └───────┬───────┘  │  Transcript   │  │  Token Estimator         │ │
│          │          └──────┬───────┘  └──────────┬───────────────┘ │
│          │                 │                      │                  │
│  ┌───────▼─────────────────▼──────────────────────▼───────────────┐ │
│  │                      localStorage                               │ │
│  │   clipchat_<videoId>_adminSettings                              │ │
│  │   clipchat_<videoId>_costData                                   │ │
│  └─────────────────────────────────────────────────────────────────┘ │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                     HTTP / SSE │
                               │
┌──────────────────────────────▼──────────────────────────────────────┐
│                       DEV SERVER (Node.js :4280)                    │
│                   — OR —                                            │
│              AZURE STATIC WEB APPS + AZURE FUNCTIONS                │
│                                                                     │
│  ┌──────────────┐  ┌──────────┐  ┌────────┐  ┌──────────────────┐ │
│  │ Static Files  │  │ /api/chat│  │/api/    │  │ /api/delete/     │ │
│  │ index.html    │  │ SSE Proxy│  │upload   │  │ <videoId>        │ │
│  │ videos/**     │  │          │  │upload/  │  │                  │ │
│  │               │  │          │  │status   │  │                  │ │
│  └──────────────┘  └────┬─────┘  └────┬────┘  └──────────────────┘ │
└──────────────────────────┼─────────────┼────────────────────────────┘
                           │             │
                  HTTPS    │             │  subprocess
                           │             │
              ┌────────────▼──┐   ┌──────▼──────────────┐
              │  Azure OpenAI │   │  process_video.py    │
              │  GPT-5.2-chat │   │  ──────────────────  │
              │  East US 2    │   │  ffmpeg (chunking)   │
              │               │   │  faster-whisper      │
              └───────────────┘   │  (transcription)     │
                                  └─────────────────────┘
```

---

## 3. Component Breakdown

### 3.1 Frontend — `index.html` (~3,400 lines)

A **zero-dependency, single-file SPA** with inline CSS and JavaScript. No build step, no framework.

| Layer | Implementation |
|---|---|
| **Styling** | CSS custom properties (design tokens) on `:root`, all styles inline in `<style>` |
| **Layout** | CSS Flexbox with draggable resize handles (horizontal + vertical) |
| **Routing** | URL query parameter `?video=<id>` — no client-side router |
| **State** | Plain JavaScript variables + localStorage for persistence |
| **Rendering** | Direct DOM manipulation, `innerHTML` templates |
| **Streaming** | `fetch()` with `ReadableStream` for SSE parsing |
| **Markdown** | Custom regex-based renderer (headings, bold, italic, code, lists, blockquotes, timestamps) |

### 3.2 Dev Server — `dev-server.js` (~400 lines)

A **zero-dependency Node.js HTTP server** that replicates the production Azure Static Web Apps + Azure Functions stack locally.

| Responsibility | Details |
|---|---|
| **Static file serving** | Serves from project root, SPA fallback to `index.html` |
| **API proxy** | Proxies `/api/chat` → Azure OpenAI with SSE streaming |
| **Upload handling** | Multipart parser, spawns `process_video.py`, job status polling |
| **Video deletion** | Removes video directory + updates `index.json` |
| **Range requests** | HTTP 206 partial content for `.mp4` files |

### 3.3 Video Processor — `process_video.py` (~680 lines)

A **Python CLI tool** that ingests a video (+ optional VTT) and produces the chunked output format ClipChat expects.

| Stage | Tool | Output |
|---|---|---|
| **Transcription** (optional) | `faster-whisper` | `.vtt` file |
| **Audio extraction** | `ffmpeg` | Temp `.wav` (16kHz mono) |
| **Transcript parsing** | Built-in VTT parser | Segment array |
| **Content analysis** | Keyword scoring + filler detection | Valuable vs filler segments |
| **Video chunking** | `ffmpeg` (H.264/AAC) | `chunk_XXX.mp4` files |
| **Manifest generation** | JSON serialisation | `manifest.json` |
| **Catalogue update** | JSON read/write | `videos/index.json` |

### 3.4 Azure Functions — `api/src/functions/chat.js`

Production-equivalent of the dev server's chat proxy. Runs as an Azure Functions v4 Node.js function.

---

## 4. Data Flow

### 4.1 Video Ingestion Flow

```
User drops video (.mp4)          User drops video (.mp4) + transcript (.vtt)
         │                                        │
         ▼                                        ▼
┌─────────────────┐                    ┌─────────────────┐
│ POST /api/upload │                    │ POST /api/upload │
│ (video only)     │                    │ (video + vtt)    │
└────────┬────────┘                    └────────┬────────┘
         │                                      │
         ▼                                      │
┌─────────────────┐                             │
│ faster-whisper   │                             │
│ Transcription    │                             │
│ → generates .vtt │                             │
└────────┬────────┘                             │
         │                                      │
         └──────────────┬───────────────────────┘
                        ▼
              ┌─────────────────┐
              │ VTT Parsing      │
              │ Speaker extract  │
              │ Filler detection │
              │ Scoring          │
              └────────┬────────┘
                       ▼
              ┌─────────────────┐
              │ ffmpeg Chunking  │
              │ Simple: equal    │
              │   time splits    │
              │ Smart: filler    │
              │   removed        │
              └────────┬────────┘
                       ▼
              ┌─────────────────────────┐
              │ Output:                  │
              │  videos/<id>/chunk_*.mp4 │
              │  videos/<id>/manifest.json│
              │  videos/index.json       │
              └─────────────────────────┘
```

### 4.2 Chat Flow (Request → Response)

```
User types question
         │
         ▼
┌──────────────────────────┐
│ buildTranscriptContext()  │
│ ─────────────────────    │
│ 1. Score all segments    │
│    against user query    │
│ 2. Take top 15 matches   │
│ 3. Expand ± N neighbours │
│ 4. Sort chronologically  │
│ 5. Build text up to      │
│    ctxBudget chars       │
└───────────┬──────────────┘
            ▼
┌──────────────────────────┐
│ Build messages array:    │
│                          │
│ [0] system: interpolated │
│     prompt template      │
│ [1] user: context +      │
│     "---" + question     │
│ ... conversation history │
│     (last N turns)       │
│ [N] user: context +      │
│     current question     │
└───────────┬──────────────┘
            ▼
┌──────────────────────────┐
│ POST /api/chat           │
│ {messages, max_tokens}   │
└───────────┬──────────────┘
            ▼
┌──────────────────────────┐
│ Dev Server / Azure Fn    │
│ ───────────────────      │
│ Proxy to Azure OpenAI    │
│ GPT-5.2-chat             │
│ stream: true             │
│ (no temperature param)   │
└───────────┬──────────────┘
            ▼
┌──────────────────────────┐
│ SSE Stream               │
│ data: {"choices":[{      │
│   "delta":{"content":    │
│   "..."}}]}              │
│ ...                      │
│ data: [DONE]             │
└───────────┬──────────────┘
            ▼
┌──────────────────────────┐
│ Frontend:                │
│ 1. Accumulate tokens     │
│ 2. Throttled render      │
│    (every 50ms)          │
│ 3. Parse markdown        │
│ 4. Estimate token count  │
│    (~4 chars/token)      │
│ 5. Record costs          │
│ 6. Highlight matched     │
│    transcript segments   │
└──────────────────────────┘
```

### 4.3 Video Playback Flow

```
loadManifest()
     │
     ▼
Fetch manifest.json → populate segments[], chunks[]
     │
     ▼
loadChunk(0) → set <video>.src = chunk_000.mp4
     │
     ▼
timeupdate event loop:
     │
     ├─→ Calculate globalTime = chunkStartTime + video.currentTime
     ├─→ Update globalTimeline progress bar
     ├─→ Find & highlight nearest transcript segment
     └─→ Update video context overlay (speaker + text)
     │
     ▼
On video ended → loadChunk(currentChunkIndex + 1)
```

---

## 5. Data Models & Schemas

### 5.1 Video Catalogue — `videos/index.json`

```json
{
  "videos": [
    {
      "id": "string",              // URL-safe slug (e.g. "copilot-day")
      "title": "string",           // Display title
      "description": "string",     // Short description
      "segments": 1704,            // Total transcript segments
      "chunks": 161                // Total video chunks
    }
  ],
  "updated": "2026-02-13T..."      // ISO 8601 (set on delete/update)
}
```

### 5.2 Video Manifest — `videos/<id>/manifest.json`

```json
{
  "id": "string",
  "title": "string",
  "description": "string",
  "suggestions": [                  // Up to 4 chat starter questions
    "What were the main topics?",
    "Summarise the key takeaways",
    "Who were the speakers?",
    "What was discussed at the beginning?"
  ],
  "keywords": ["string"],           // RAG scoring boost keywords
  "created": "ISO 8601",
  "original_video": "filename.mp4",
  "total_chunks": 161,
  "total_segments": 1704,
  "chunks": [
    {
      "index": 0,                   // Sequential chunk index
      "file": "chunk_000.mp4",      // Filename within videos/<id>/
      "size_mb": 0.76,              // File size
      "original_start": 0.0,        // Start time in original video (seconds)
      "original_end": 60.0,         // End time in original video (seconds)
      "duration": 60.0              // Chunk duration (seconds)
    }
  ],
  "segments": [
    {
      "original_start": 0.0,        // Segment start in original video (seconds)
      "original_end": 6.0,          // Segment end (seconds)
      "chunk_index": 0,             // Parent chunk index
      "chunk_file": "chunk_000.mp4",// Parent chunk filename
      "chunk_position": 0.0,        // Position within the chunk (seconds)
      "speaker": "Jane Smith",      // Speaker name (or "Unknown")
      "text": "transcript text..."  // Segment transcript text
    }
  ]
}
```

### 5.3 Admin Settings — localStorage

**Key:** `clipchat_<videoId>_adminSettings`

```json
{
  "systemPrompt": "string",        // System prompt template with {{placeholders}}
  "ctxBudget": 24000,              // Max chars of transcript context (4000–48000)
  "neighbors": 2,                  // Neighbour segment expansion (0–6)
  "convHistory": 6,                // Max conversation turns to include (0–20)
  "maxTokens": 2500,               // Max completion tokens (500–8000)
  "priceInputPer1M": 10.00,        // Input token price AUD per 1M tokens
  "priceOutputPer1M": 30.00        // Output token price AUD per 1M tokens
}
```

**System Prompt Placeholders:**

| Placeholder | Resolved To |
|---|---|
| `{{videoTitle}}` | `manifest.title` |
| `{{speakers}}` | Comma-separated unique speaker names from segments |
| `{{duration}}` | Formatted total duration (H:MM:SS) |
| `{{segmentCount}}` | `manifest.total_segments` |

### 5.4 Cost Data — localStorage

**Key:** `clipchat_<videoId>_costData`

```json
{
  "promptTokens": 0,               // Lifetime prompt (input) tokens
  "compTokens": 0,                 // Lifetime completion (output) tokens
  "requests": 0                    // Lifetime request count
}
```

**Session cost data** (in-memory only, resets on page reload):
- `sessionPromptTokens`, `sessionCompTokens`, `sessionRequests`
- `costLog[]` — array of `{ time, promptTokens, compTokens, cost }`

### 5.5 Upload Job — In-Memory (dev-server.js)

**Stored in:** `Map<jobId, Job>`

```json
{
  "status": "processing | complete | error",
  "progress": 0.0,                 // 0.0 – 1.0
  "message": "string",             // Human-readable status
  "title": "string",               // Derived video title
  "videoId": "string",             // Derived video ID slug
  "error": "string"                // Only when status = "error"
}
```

### 5.6 Conversation History — In-Memory (frontend)

```typescript
conversationHistory: Array<{
  role: "user" | "assistant",
  content: "string"
}>
```

Trimmed to last `adminSettings.convHistory` turns when building API request.

---

## 6. API Contracts

### 6.1 `POST /api/chat` — Chat Completion (SSE Stream)

**Request:**
```json
{
  "messages": [
    { "role": "system",    "content": "..." },
    { "role": "user",      "content": "..." },
    { "role": "assistant", "content": "..." }
  ],
  "max_tokens": 2500
}
```

**Response:** Server-Sent Events stream
```
Content-Type: text/event-stream

data: {"choices":[{"delta":{"content":"Hello"}}]}
data: {"choices":[{"delta":{"content":" world"}}]}
data: [DONE]
```

**Upstream:** Proxied to Azure OpenAI  
`POST {endpoint}/openai/deployments/{deployment}/chat/completions?api-version=2025-04-01-preview`

**Azure request body:**
```json
{
  "messages": [...],
  "max_completion_tokens": 2500,
  "stream": true
}
```

> **Note:** GPT-5.2-chat requires `max_completion_tokens` (not `max_tokens`) and does not accept a `temperature` parameter.

---

### 6.2 `POST /api/upload` — Upload Video

**Request:** `multipart/form-data`

| Field | Type | Required | Description |
|---|---|---|---|
| `video` | File | ✅ | Video file (.mp4, .webm, .mov) |
| `vtt` | File | ❌ | VTT transcript (auto-transcribes if omitted) |

**Response:**
```json
{
  "jobId": "uuid",
  "videoId": "derived-slug",
  "title": "Derived Title",
  "hasVtt": true
}
```

---

### 6.3 `GET /api/upload/status?jobId=<uuid>` — Processing Status

**Response (processing):**
```json
{
  "status": "processing",
  "progress": 0.4,
  "message": "Chunking video…",
  "title": "My Video",
  "videoId": "my-video"
}
```

**Response (complete):**
```json
{
  "status": "complete",
  "progress": 1,
  "message": "Video ready!",
  "title": "My Video",
  "videoId": "my-video"
}
```

**Response (error):**
```json
{
  "status": "error",
  "error": "Error message",
  "title": "My Video",
  "videoId": "my-video"
}
```

**Progress milestones:**

| Progress | Stage |
|---|---|
| 0.05 | Extracting audio (transcription mode) |
| 0.10 | Loading whisper model |
| 0.15 | Transcribing audio |
| 0.30 | Language detected |
| 0.35 | VTT generated |
| 0.40 | Parsing transcript |
| 0.60 | Chunking video |
| 0.85 | Building manifest |
| 1.00 | Complete |

---

### 6.4 `DELETE /api/delete/<videoId>` — Delete Video

**Response (success):**
```json
{
  "success": true,
  "message": "Video '<videoId>' deleted"
}
```

**Response (error):**
```json
{
  "error": "Video '<videoId>' not found"
}
```

**Side effects:**
- Recursively deletes `videos/<videoId>/` directory
- Removes entry from `videos/index.json`
- Adds `updated` timestamp to `index.json`

---

### 6.5 Static File Routes

| Method | Path | Purpose |
|---|---|---|
| GET | `/` | Landing page (`index.html`) |
| GET | `/?video=<id>` | App mode for specific video |
| GET | `/videos/index.json` | Video catalogue |
| GET | `/videos/<id>/manifest.json` | Video manifest |
| GET | `/videos/<id>/chunk_XXX.mp4` | Video chunks (supports HTTP 206 Range) |

---

## 7. File & Directory Structure

```
agent git/
│
├── index.html                      # Complete SPA (HTML + CSS + JS)
├── dev-server.js                   # Local dev server (git-ignored)
├── process_video.py                # Video processing CLI tool
├── staticwebapp.config.json        # Azure SWA production routing
├── ARCHITECTURE.md                 # This document
├── README.md                       # Project readme
├── .gitignore                      # Git exclusions
│
├── api/                            # Azure Functions backend
│   ├── host.json                   #   Functions runtime config
│   ├── package.json                #   Dependencies (@azure/functions)
│   ├── local.settings.json         #   API keys (git-ignored)
│   └── src/
│       └── functions/
│           └── chat.js             #   Chat proxy Azure Function
│
├── videos/                         # Processed video output
│   ├── index.json                  #   Video catalogue
│   └── <video-id>/                 #   Per-video directory
│       ├── manifest.json           #     Metadata + segment index
│       ├── chunk_000.mp4           #     Video chunk 0
│       ├── chunk_001.mp4           #     Video chunk 1
│       └── ...                     #     ...
│
└── _uploads/                       # Temporary upload staging (git-ignored)
    └── (auto-cleaned)
```

---

## 8. Frontend Architecture

### 8.1 Application States

```
URL has ?video=<id>  ──────►  APP MODE
         │                     ├── Load manifest
         │                     ├── Show left panel (video + transcript)
         │                     └── Show right panel (chat + tabs)
         │
No ?video param  ──────────►  LANDING MODE
                               ├── Show landing overlay
                               ├── Load video catalogue
                               └── Hide main app
```

### 8.2 Tab System

```
Right Panel Tabs
     │
     ├── 💬 Chat (default)
     │    ├── Welcome screen with suggestion buttons
     │    ├── Chat message area (scrollable)
     │    └── Input area (textarea + send button)
     │
     ├── 📊 Costs
     │    ├── Session stats (resets on reload)
     │    ├── Lifetime stats (persisted in localStorage)
     │    └── Request log table
     │
     └── ⚙️ Admin
          ├── System prompt textarea (with {{placeholder}} interpolation)
          ├── RAG settings (context budget, neighbours, conv history sliders)
          ├── Generation settings (max tokens slider)
          ├── Pricing settings (AUD per 1M tokens, input + output)
          └── Actions (Save, Reset Defaults, Clear Conversation)
```

### 8.3 Resize System

Three independent resize handles, all implemented as IIFEs with mousedown/mousemove/mouseup:

| Handle | Direction | Between | Constraints |
|---|---|---|---|
| `#resizeHandle` | Horizontal | Left panel ↔ Right panel | Min 300px left, 280px right |
| `#resizeHandleV` | Vertical | Video area ↔ Transcript | Min 150px video, 100px transcript |
| `#landingResizeHandle` | Horizontal | Landing sidebar ↔ Hero | Min 200px sidebar, 300px hero |

All handles: double-click to reset to defaults.

### 8.4 Design Tokens

| Token | Value | Usage |
|---|---|---|
| `--primary` | `#6366f1` | Indigo — buttons, links, accents |
| `--primary-hover` | `#818cf8` | Lighter indigo hover |
| `--bg-main` | `#212121` | Main background |
| `--bg-sidebar` | `#171717` | Panel/sidebar background |
| `--bg-chat` | `#2f2f2f` | Chat message bubbles |
| `--bg-input` | `#404040` | Input fields |
| `--bg-hover` | `#2a2a2a` | Hover states |
| `--text` | `#ececec` | Primary text |
| `--text-secondary` | `#b4b4b4` | Secondary text |
| `--text-muted` | `#8e8e8e` | Labels, hints |
| `--border` | `#444` | Borders |
| `--accent` | `#f59e0b` | Amber — timestamps |
| `--success` | `#22c55e` | Green — success states |
| `--error` | `#ef4444` | Red — errors, delete |
| `--radius` | `1rem` | Large border radius |
| `--radius-sm` | `0.5rem` | Small border radius |
| `--transition` | `0.2s ease` | Default transition |

---

## 9. RAG (Retrieval-Augmented Generation)

ClipChat implements **client-side keyword-based RAG** — no vector database or embeddings required.

### 9.1 Retrieval: `findRelevantSegments(query, limit=15)`

```
User Query
     │
     ▼
┌─────────────────────────┐
│ For each segment:       │
│                         │
│ +10  exact phrase match │
│  +2  each keyword match │
│  +3  speaker name match │
│  +1  long (>30 words)   │
│  +1  very long (>60)    │
│  -2  short (<5 words)   │
│                         │
│ Stop words filtered out │
│ (the, is, a, and, ...)  │
└───────────┬─────────────┘
            ▼
     Top 15 by score
```

### 9.2 Context Building: `buildTranscriptContext(query)`

```
Top 15 segment indices
         │
         ▼
┌─────────────────────────┐
│ Expand ± N neighbours    │
│ (adminSettings.neighbors)│
│ Deduplicate indices      │
│ Sort chronologically     │
└───────────┬─────────────┘
            ▼
┌─────────────────────────┐
│ Build text string:       │
│                          │
│ [HH:MM:SS] Speaker:     │
│ "segment text"           │
│ ---                      │
│ [HH:MM:SS] Speaker:     │
│ "segment text"           │
│ ...                      │
│                          │
│ Truncate at ctxBudget    │
│ chars (default: 24000)   │
└───────────┬─────────────┘
            ▼
┌─────────────────────────┐
│ Fallback (no matches):  │
│ Evenly sample segments  │
│ across full transcript   │
└─────────────────────────┘
```

### 9.3 Message Assembly

```json
[
  {
    "role": "system",
    "content": "<interpolated system prompt>"
  },
  // ... last N conversation turns (adminSettings.convHistory) ...
  {
    "role": "user",
    "content": "RELEVANT TRANSCRIPT CONTEXT:\n<context>\n\n---\n\nUSER QUESTION:\n<question>"
  }
]
```

### 9.4 Token Estimation

Since SSE streams from Azure OpenAI don't include a `usage` object, tokens are estimated:

```
tokens ≈ Math.ceil(text.length / 4)
```

This is a rough heuristic (English averages ~4 characters per token).

---

## 10. Video Processing Pipeline

### 10.1 CLI Interface

```bash
# With VTT transcript:
python process_video.py \
  --video "meeting.mp4" \
  --vtt "meeting.vtt" \
  --id team-meeting \
  --title "Team Meeting Q1" \
  --keywords "ai,cloud,strategy" \
  --suggestions "What was discussed?,Key decisions?"

# Without VTT (auto-transcribes):
python process_video.py \
  --video "meeting.mp4" \
  --id team-meeting \
  --title "Team Meeting Q1" \
  --whisper-model medium
```

### 10.2 Processing Modes

**Mode 1 — Simple Chunking (default):**
- Splits video into equal-duration chunks (~60s each, respecting max size)
- Keeps all transcript content
- Maps each segment to its containing chunk

**Mode 2 — Smart Chunking:**
- Scores segments using keyword matching and filler detection
- Removes filler content (um, uh, "can you hear me", etc.)
- Merges adjacent valuable segments into continuous ranges
- Chunks only the valuable content

### 10.3 Segment Scoring

| Criterion | Score |
|---|---|
| Duration < 2 seconds | -1 |
| Is filler text | -5 |
| Contains keyword | +3 |
| Word count > 20 | +1 |
| Word count > 50 | +1 |
| Contains question mark | +0.5 |

**Filler patterns detected:** um, uh, ah, oh, hmm, ok, yeah, "let me", "give me", "one sec", "can you hear", "can you see", "technical difficulties", "screen share", etc.

### 10.4 Transcription (faster-whisper)

When no VTT is provided:

```
Video (.mp4)
     │
     ▼
ffmpeg → WAV (mono, 16kHz, PCM s16le)
     │
     ▼
faster-whisper (model: medium, device: cpu, compute_type: int8)
     │  beam_size: 5, vad_filter: true
     │
     ▼
Write .vtt → continue to normal processing
```

---

## 11. Deployment Architecture

### 11.1 Local Development

```
┌─────────────────────────────────┐
│   dev-server.js (:4280)         │
│   ───────────────────           │
│   • Serves index.html + static  │
│   • Proxies /api/chat → Azure   │
│   • Handles /api/upload          │
│   • Handles /api/delete          │
│   • Range requests for .mp4     │
└─────────────────────────────────┘
```

### 11.2 Production (Azure)

```
┌────────────────────────────────────────────────┐
│           Azure Static Web Apps                 │
│   ──────────────────────────────               │
│   • Hosts index.html + videos/**               │
│   • SPA fallback via staticwebapp.config.json  │
│   • CDN + edge caching (Cache-Control: 1hr)    │
│                                                │
│   ┌────────────────────────────┐               │
│   │   Azure Functions (api/)    │               │
│   │   ────────────────────      │               │
│   │   POST /api/chat            │               │
│   │   → Azure OpenAI proxy      │               │
│   └────────────────────────────┘               │
└────────────────────────────────────────────────┘
              │
              ▼
┌────────────────────────────┐
│   Azure OpenAI Service      │
│   East US 2                 │
│   Deployment: gpt-5.2-chat  │
│   API Version: 2025-04-01   │
└────────────────────────────┘
```

### 11.3 Configuration — `staticwebapp.config.json`

| Setting | Value |
|---|---|
| SPA fallback | `index.html` (excludes `/api/*`, `*.mp4`, `*.json`, `*.vtt`) |
| API routes | Anonymous access |
| Cache | `public, max-age=3600` (1 hour) |
| MIME types | `.mp4`, `.vtt`, `.json` explicitly mapped |

---

## 12. Security & Configuration

### 12.1 Secrets Management

| Secret | Storage | Location |
|---|---|---|
| `AZURE_OPENAI_API_KEY` | Environment variable | `api/local.settings.json` (git-ignored) |
| `AZURE_OPENAI_ENDPOINT` | Environment variable | `api/local.settings.json` |
| `AZURE_OPENAI_DEPLOYMENT` | Environment variable | `api/local.settings.json` |

### 12.2 Security Measures

- **API key never exposed to browser** — proxied through server
- **Directory traversal protection** — static file paths validated against `STATIC_DIR`
- **Video ID validation** — delete endpoint rejects IDs containing `/`
- **CORS** — `Access-Control-Allow-Origin: *` (open for development)
- **Git-ignored files** — API keys, dev server, temp uploads, node_modules

### 12.3 Azure OpenAI Configuration

| Parameter | Value |
|---|---|
| Endpoint | `https://sams-mlexd6ev-eastus2.cognitiveservices.azure.com` |
| Deployment | `gpt-5.2-chat` |
| API Version | `2025-04-01-preview` |
| Auth | `api-key` header |
| Streaming | `stream: true` |
| Token limit | `max_completion_tokens` (GPT-5.2 requirement) |
| Temperature | Not set (GPT-5.2 does not accept custom temperature) |

---

## 13. Design Decisions & Trade-offs

### ✅ Decisions Made

| Decision | Rationale |
|---|---|
| **Single HTML file** | Zero build step, instant deployment, no framework overhead |
| **No database** | JSON files on disk are sufficient for video metadata; no user accounts |
| **Client-side RAG** | Avoids embedding infrastructure; keyword matching works well for transcript search |
| **Token estimation** | Azure OpenAI SSE streams don't include `usage` data; `chars/4` is a reasonable heuristic |
| **Video chunking** | GitHub LFS has a 100MB limit; chunks must be <95MB for reliable hosting |
| **H.264/AAC encoding** | Universal browser support, good compression |
| **Per-video localStorage** | Isolates settings/costs so each video can have different admin config |
| **Custom dev server** | Azure Functions Core Tools incompatible with Node.js v25; simple HTTP server replicates the same routes |
| **faster-whisper for transcription** | Runs on CPU, good accuracy, produces timestamped output suitable for VTT |

### ⚠️ Known Limitations

| Limitation | Impact | Potential Improvement |
|---|---|---|
| No vector embeddings | RAG misses semantic similarity | Add embedding-based search (Azure AI Search) |
| No authentication | Anyone with the URL can access | Add Azure AD / SWA auth |
| In-memory upload jobs | Lost on server restart | Use Redis or SQLite for job persistence |
| Interactive mode in process_video.py | Blocks automated uploads (mode selection prompt) | Add `--mode simple` CLI flag |
| Single-threaded dev server | One upload blocks other requests | Use worker threads or queue |
| No video thumbnail generation | Cards have no preview image | Add ffmpeg thumbnail extraction |
| Token estimation is approximate | Cost tracking has ~10-20% margin of error | Parse `usage` from final SSE chunk if available |

---

*This document reflects the codebase as of 13 February 2026.*
