# Training Video Chat Assistant 🎬

An AI-powered interactive application that lets users chat with training video transcripts using GPT-4, with clickable timestamps that jump to the relevant video sections.

## Features

- 🤖 **GPT-4 Powered Chat** - Ask natural language questions about the video content
- 📹 **Chunked Video Playback** - 835MB video split into small chunks for GitHub hosting
- ⏱️ **Clickable Timestamps** - AI responses include timestamps you can click to jump to that section
- 📝 **Full Transcript** - Searchable transcript synced with video playback
- 👥 **Speaker Identification** - See who said what and when
- 🔍 **Smart Search** - Relevant segments highlighted as you chat

## Quick Start

### For Users (Viewing the Training)

1. Open the GitHub Pages URL shared with you
2. Enter the OpenAI API key provided by your admin
3. Start asking questions about the training!

**Example questions:**
- "What did they discuss about GitHub Copilot?"
- "Summarize the section about agents"
- "What were the key takeaways?"
- "Who spoke about automation?"

### For Admins (Setting Up)

#### 1. Clone and Deploy

```bash
# The video has already been chunked into 161 small files (~367MB total)
cd "agent git"
git add .
git commit -m "Training video chat assistant"
git push origin main
```

#### 2. Enable GitHub Pages
- Go to your repository Settings → Pages
- Select "main" branch → Save
- Your site will be at: `https://YOUR_USERNAME.github.io/REPO_NAME/`

#### 3. Share with Users
- Share the GitHub Pages URL
- Provide the OpenAI API key (or let users use their own)

## LLM Configuration

The app supports two LLM providers:

### OpenAI (Default)
- Enter your API key starting with `sk-...`
- Uses `gpt-4-turbo-preview` model

### Azure OpenAI
- Select "Azure OpenAI" from dropdown
- Enter your Azure API key
- Enter your Azure endpoint URL

**Note:** API keys are stored in browser localStorage for convenience. Clear browser data to remove.

## File Structure

```
agent git/
├── index.html                              # Main application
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

1. **Video Chunking**: The 835MB video was split into 161 chunks (~60 seconds each) to fit GitHub's 100MB limit
2. **Manifest**: `manifest.json` maps transcript segments to video chunks with precise timestamps
3. **Seamless Playback**: Chunks auto-load as you watch or seek
4. **AI Chat**: Your questions + relevant transcript context are sent to GPT-4
5. **Timestamp Links**: GPT-4 includes timestamps in responses, which become clickable links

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

- **GPT-4 API costs**: ~$0.01-0.03 per question depending on transcript context
- **GitHub Pages**: Free for public repos
- **Storage**: 367MB of video chunks within GitHub's limits

## Privacy & Security

- Video and transcript hosted on GitHub (your control)
- API calls go directly from browser to OpenAI/Azure
- No intermediate server - fully client-side
- API keys stored in browser localStorage only

## Browser Support

- ✅ Chrome
- ✅ Firefox  
- ✅ Safari
- ✅ Edge

## Troubleshooting

**Video not loading?**
- Check that `video_chunks/` folder was pushed to GitHub
- Verify `manifest.json` exists

**Chat not working?**
- Verify API key is correct
- Check browser console for errors
- For Azure, ensure endpoint URL is correct

**Timestamps not clickable?**
- GPT-4 should format timestamps as `[0:05:30]`
- If not, try rephrasing your question

## License

MIT License - Feel free to modify and share!
