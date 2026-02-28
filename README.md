# ClipChat 🎬

An AI-powered video chat assistant. Drop in any video with a transcript (VTT), and instantly get a searchable, timestamped, AI-powered chat interface.

## Features

- 🤖 **GPT-5.2 Powered Chat** — Ask natural language questions, get answers grounded in the transcript
- 📹 **Chunked Video Playback** — Large videos auto-split into small chunks for easy hosting
- ⏱️ **Clickable Timestamps** — AI responses include `[H:MM:SS]` timestamps that jump to the exact moment
- 📝 **Full Transcript** — Searchable transcript panel synced with video playback
- 👥 **Speaker Identification** — See who said what and when
- 📊 **Cost Tracker** — Token usage & cost monitoring per session and lifetime
- ⚙️ **Admin Panel** — Editable system prompt, RAG settings, token pricing
- 🎛️ **Resizable Panels** — Drag to resize video/transcript and video/chat split
- 📂 **Multi-Video** — Host multiple videos, each with its own manifest and settings

## Quick Start

### 1. Process a Video

```bash
python process_video.py \
  --video "My Meeting.mp4" \
  --vtt "My Meeting.vtt" \
  --id my-meeting \
  --title "My Meeting Title" \
  --keywords "ai,strategy,roadmap" \
  --suggestions "What were the action items?,Who presented?,Summarise the key decisions"
```

This creates `videos/my-meeting/` with chunked video files and a `manifest.json`.

### 2. Start the Dev Server

```bash
# Edit api/local.settings.json with your Azure OpenAI credentials
node dev-server.js
```

### 3. Open in Browser

```
http://localhost:4280/?video=my-meeting
```

## Adding More Videos

Just run `process_video.py` again with a different `--id`:

```bash
python process_video.py --video "keynote.mp4" --vtt "keynote.vtt" --id keynote --title "Q1 Keynote"
```

Each video gets its own folder under `videos/`, its own localStorage namespace, and its own URL:

```
http://localhost:4280/?video=keynote
```

The `videos/index.json` is automatically updated with each new video.

## Architecture

```
┌─────────────────┐     ┌──────────────────────────────────────┐
│                 │     │       Azure Static Web App            │
│   User Browser  │────▶│  ┌──────────────┐  ┌──────────────┐  │
│                 │     │  │  index.html  │  │  /api/chat   │  │
└─────────────────┘     │  │  (frontend)  │  │  (function)  │  │
                        │  └──────────────┘  └──────┬───────┘  │
                        └───────────────────────────│──────────┘
                                                    │
                                                    ▼
                                     ┌─────────────────────────┐
                                     │    Azure OpenAI API     │
                                     │  (credentials secure)   │
                                     └─────────────────────────┘
```

## File Structure

```
agent git/
├── index.html                    # ClipChat SPA (video player + chat + admin + costs)
├── dev-server.js                 # Local dev server (static files + API proxy)
├── process_video.py              # CLI tool to process videos into chunks
├── videos/                       # All processed videos
│   ├── index.json                # Video catalogue
│   ├── copilot-day/              # One folder per video
│   │   ├── manifest.json         # Metadata + chunks + transcript segments
│   │   ├── chunk_000.mp4
│   │   └── ...
│   └── another-video/
│       └── ...
├── api/                          # Azure Functions backend
│   ├── src/functions/chat.js     # Secure API proxy to Azure OpenAI
│   ├── host.json
│   ├── local.settings.json       # Local dev credentials (git-ignored)
│   └── package.json
└── staticwebapp.config.json      # Azure Static Web App routing
```

## Manifest Schema

Each video's `manifest.json` includes:

```json
{
  "id": "my-video",
  "title": "My Video Title",
  "description": "Optional description",
  "suggestions": ["Suggested question 1", "Suggested question 2"],
  "keywords": ["important", "terms"],
  "created": "2026-02-07T05:59:40.263853",
  "total_chunks": 10,
  "chunks": [{ "index": 0, "file": "chunk_000.mp4", "size_mb": 4.2, ... }],
  "segments": [{ "original_start": 0.0, "speaker": "Jane", "text": "Hello...", ... }],
  "total_segments": 500
}
```

## Local Development

```bash
# Install function dependencies
cd api && npm install && cd ..

# Configure Azure OpenAI credentials in api/local.settings.json

# Start dev server
node dev-server.js
# → http://localhost:4280/?video=copilot-day
```

## Deployment (Azure Static Web Apps)

```bash
npm install -g @azure/static-web-apps-cli
az login
swa init
swa deploy --env production
```

Set these environment variables in Azure Portal → Static Web App → Settings:

| Variable | Value |
|----------|-------|
| `AZURE_OPENAI_ENDPOINT` | `https://YOUR-RESOURCE.openai.azure.com` |
| `AZURE_OPENAI_KEY` | Your API key |
| `AZURE_OPENAI_DEPLOYMENT` | Deployment name (e.g. `gpt-5.2-chat`) |

## Processing Options

```
python process_video.py --help

Options:
  --video        Source video file (required)
  --vtt          VTT transcript file (required)
  --id           URL slug (required, e.g. "team-meeting")
  --title        Display title (defaults to --id)
  --description  Short description
  --output       Output dir (defaults to videos/<id>)
  --keywords     Comma-separated keywords for RAG scoring
  --suggestions  Comma-separated suggested questions
  --max-size     Max chunk size in MB (default: 90)
```

## License

MIT
