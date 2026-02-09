# Training Video Chat Assistant 🎬

An AI-powered interactive application that lets users chat with training video transcripts using Azure OpenAI GPT-4, with clickable timestamps that jump to the relevant video sections.

## Features

- 🤖 **GPT-4 Powered Chat** - Ask natural language questions about the video content
- 📹 **Chunked Video Playback** - 835MB video split into small chunks for hosting
- ⏱️ **Clickable Timestamps** - AI responses include timestamps you can click to jump to that section
- 📝 **Full Transcript** - Searchable transcript synced with video playback
- 👥 **Speaker Identification** - See who said what and when
- 🔍 **Smart Search** - Relevant segments highlighted as you chat
- 🔒 **Secure API** - API keys stored securely on backend, never exposed to users

## Quick Start

### For Users

1. Open the Azure Static Web App URL shared with you
2. Start asking questions about the training!

**Example questions:**
- "What did they discuss about GitHub Copilot?"
- "Summarize the section about agents"
- "What were the key takeaways?"
- "Who spoke about automation?"

### For Admins (Deployment)

#### 1. Prerequisites
- Azure subscription
- Azure OpenAI resource with a GPT-4 deployment
- Azure CLI installed

#### 2. Deploy to Azure Static Web App

```bash
# Install Azure Static Web Apps CLI
npm install -g @azure/static-web-apps-cli

# Login to Azure
az login

# Create a Static Web App (from the 'agent git' folder)
swa init
swa deploy --env production
```

#### 3. Configure Environment Variables

In the Azure Portal:
1. Go to your Static Web App resource
2. Navigate to **Settings → Environment variables**
3. Add these Application settings:

| Name | Value |
|------|-------|
| `AZURE_OPENAI_ENDPOINT` | `https://YOUR-RESOURCE.openai.azure.com` |
| `AZURE_OPENAI_KEY` | Your Azure OpenAI API key |
| `AZURE_OPENAI_DEPLOYMENT` | Your GPT-4 deployment name (e.g., `gpt-4`) |

4. Save and restart the app

#### 4. Share with Users
- Share the Static Web App URL (e.g., `https://your-app.azurestaticapps.net`)
- No API key needed - it's handled securely by the backend!

## Architecture

```
┌─────────────────┐     ┌─────────────────────────────────────┐
│                 │     │      Azure Static Web App           │
│   User Browser  │────▶│  ┌─────────────┐  ┌─────────────┐  │
│                 │     │  │  index.html │  │ /api/chat   │  │
└─────────────────┘     │  │  (frontend) │  │ (function)  │  │
                        │  └─────────────┘  └──────┬──────┘  │
                        └──────────────────────────│─────────┘
                                                   │
                                                   ▼
                                    ┌─────────────────────────┐
                                    │    Azure OpenAI API     │
                                    │   (credentials secure)  │
                                    └─────────────────────────┘
```

## File Structure

```
agent git/
├── index.html                              # Main frontend application
├── api/                                    # Azure Functions backend
│   ├── src/functions/chat.js               # Secure API proxy to Azure OpenAI
│   ├── host.json                           # Function host configuration
│   ├── local.settings.json                 # Local development settings (not deployed)
│   └── package.json                        # Function dependencies
├── staticwebapp.config.json                # Azure Static Web App routing
├── video_chunks/                           # Chunked video files
│   ├── manifest.json                       # Video/transcript mapping
│   ├── chunk_000.mp4                       # 60-second video chunks
│   ├── chunk_001.mp4
│   └── ... (161 total chunks)
├── GitHub Copilot Excitement Day Kickoff.vtt  # Original transcript
├── process_video.py                        # Script used to chunk video
└── README.md
```

## How It Works

1. **Video Chunking**: The 835MB video was split into 161 chunks (~60 seconds each) to stay under file size limits
2. **Manifest**: `manifest.json` maps transcript segments to video chunks with precise timestamps
3. **Seamless Playback**: Chunks auto-load as you watch or seek
4. **Secure AI Chat**: Your questions + relevant transcript context are sent to the Azure Function, which forwards to Azure OpenAI
5. **Timestamp Links**: GPT-4 includes timestamps in responses, which become clickable links

## Local Development

```bash
# Install Azure Static Web Apps CLI
npm install -g @azure/static-web-apps-cli

# Install function dependencies
cd api && npm install && cd ..

# Edit api/local.settings.json with your Azure OpenAI credentials

# Start local development server
swa start --api-location api
```

The app will be available at `http://localhost:4280`

## Reprocessing the Video

If you need to reprocess the video (e.g., with different settings):

```bash
# Install dependencies
pip install webvtt-py

# Run the processing script
python process_video.py

# Choose option 1 (simple chunking) or 2 (smart chunking to remove filler)
```

## Cost Considerations

- **Azure OpenAI costs**: ~$0.01-0.03 per question depending on transcript context
- **Azure Static Web Apps**: Free tier available (1GB bandwidth/month)
- **Storage**: 367MB of video chunks

## Privacy & Security

- ✅ API keys stored securely in Azure environment variables
- ✅ Keys never exposed to client-side JavaScript
- ✅ Azure Function acts as secure proxy
- ✅ Video and transcript hosted on Azure (your control)

## Browser Support

- ✅ Chrome
- ✅ Firefox  
- ✅ Safari
- ✅ Edge

## Troubleshooting

**Video not loading?**
- Check that `video_chunks/` folder was deployed
- Verify `manifest.json` exists

**Chat not working?**
- Check Azure Portal for function logs
- Verify environment variables are set correctly
- Check browser console for errors

**Timestamps not clickable?**
- GPT-4 should format timestamps as `[0:05:30]`
- If not, try rephrasing your question

**Local development issues?**
- Make sure `api/local.settings.json` has your Azure OpenAI credentials
- Run `npm install` in the `api/` folder

## License

MIT License - Feel free to modify and share!
