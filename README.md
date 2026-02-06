# Training Video Chat Assistant 🎬

An interactive HTML application that lets users chat with video transcripts and navigate to specific video segments.

## Features

- 📝 **VTT Transcript Support** - Load WebVTT transcript files with speaker identification
- 💬 **Chat Interface** - Ask questions about the transcript content
- ⏱️ **Timestamp Navigation** - Click timestamps to jump to that part of the video
- 👥 **Speaker Statistics** - See who spoke and for how long
- 📊 **Topic Analysis** - Get an overview of topics discussed
- 🔍 **Smart Search** - Find relevant segments based on your questions

## Quick Start

### Option 1: Open Locally
Simply open `index.html` in your browser, then:
1. Click "Choose Video File" to load your video (or drag & drop)
2. Click "Load VTT Transcript" to load your transcript file
3. Start chatting!

### Option 2: Host on GitHub Pages (Recommended for Sharing)

1. **Create a GitHub Repository**
   ```bash
   cd "agent git"
   git init
   git add .
   git commit -m "Initial commit - Training Video Chat Assistant"
   ```

2. **Push to GitHub**
   - Go to [github.com](https://github.com) and create a new repository
   - Follow the instructions to push your local repository:
   ```bash
   git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPO_NAME.git
   git branch -M main
   git push -u origin main
   ```

3. **Enable GitHub Pages**
   - Go to your repository on GitHub
   - Click **Settings** → **Pages**
   - Under "Source", select **main** branch
   - Click **Save**
   - Your site will be live at: `https://YOUR_USERNAME.github.io/YOUR_REPO_NAME/`

4. **Share with Others**
   - Share the GitHub Pages URL with your team
   - They can load their own video file and the transcript will auto-load

## Handling Large Video Files (800MB+)

Since GitHub has a 100MB file limit, here are options for your video:

### Option A: External Video Hosting (Recommended)
1. Upload your video to:
   - **Microsoft Stream** (if using corporate account)
   - **OneDrive/SharePoint** (with share link)
   - **YouTube** (unlisted)
   - **Vimeo**
   
2. Users load the video locally while transcript is hosted on GitHub

### Option B: Git LFS (Large File Storage)
```bash
# Install Git LFS
brew install git-lfs

# Initialize LFS in your repo
git lfs install
git lfs track "*.mp4"
git add .gitattributes
git add your-video.mp4
git commit -m "Add video with LFS"
git push
```

### Option C: Separate Video Distribution
- Host the HTML/VTT on GitHub Pages
- Share the video file via OneDrive/Google Drive
- Users download video and load it in the browser

## File Structure

```
agent git/
├── index.html                                    # Main application
├── GitHub Copilot Excitement Day Kickoff.vtt    # Your transcript
├── README.md                                     # This file
└── (optional) your-video.mp4                    # Video file
```

## How It Works

### Chat Commands

| Query Type | Example |
|------------|---------|
| Topic Search | "What did they say about Copilot?" |
| Person Search | "Find when Sam was speaking" |
| Overview | "What topics were discussed?" |
| Speaker Stats | "Who spoke the most?" |

### Transcript Format

The app supports standard WebVTT format with speaker tags:
```vtt
WEBVTT

00:01:30.000 --> 00:01:35.000
<v Speaker Name>Hello, welcome to the training...</v>
```

## Customization

Edit `index.html` to:
- Change colors (CSS variables at the top)
- Modify the search algorithm
- Add more chat commands
- Embed a fixed video URL

## Browser Support

Works in all modern browsers:
- Chrome ✅
- Firefox ✅
- Safari ✅
- Edge ✅

## Privacy

- All processing happens in your browser
- No data is sent to any server
- Video and transcript files stay on your device

## License

MIT License - Feel free to modify and share!
