#!/usr/bin/env python3
"""
ClipChat — Video Processor

Processes any video + VTT transcript into chunked segments for ClipChat.

This script:
1. Parses the VTT transcript to identify valuable vs filler content
2. Chunks the video into GitHub-compatible sizes (<95MB)
3. Creates a manifest.json with metadata, chunks, and transcript segments

Requirements:
    pip install webvtt-py
    pip install faster-whisper   (only needed if no VTT provided)

Usage:
    # With a VTT transcript:
    python process_video.py --video "My Video.mp4" --vtt "My Video.vtt" --id my-video --title "My Video Title"

    # Without a VTT — auto-transcribes using faster-whisper:
    python process_video.py --video "My Video.mp4" --id my-video --title "My Video Title"

    Options:
      --video       Path to the source video file (required)
      --vtt         Path to the VTT transcript file (optional — auto-transcribes if omitted)
      --id          URL-friendly slug for the video (required)
      --title       Human-readable title (defaults to --id)
      --description Short description of the video (optional)
      --output      Output directory (defaults to videos/<id>)
      --keywords    Comma-separated important keywords for RAG scoring (optional)
      --suggestions Comma-separated suggested questions for the chat UI (optional)
      --max-size    Max chunk size in MB (default: 90)
      --whisper-model  Whisper model size (default: medium) — tiny/base/small/medium/large-v3
"""

import argparse
import json
import subprocess
import re
from pathlib import Path
from datetime import datetime
import shutil

MIN_SEGMENT_DURATION = 3  # Minimum seconds for a segment to be considered


def transcribe_video(video_path: Path, output_vtt: Path, model_size: str = "medium") -> Path:
    """
    Transcribe a video file to VTT using faster-whisper.
    Extracts audio via ffmpeg, then runs whisper, writes a .vtt file.
    Returns the path to the generated VTT.
    """
    print(f"\n🎙️  Transcribing video (no VTT provided)")
    print(f"   Model: {model_size}")

    # Step 1: Extract audio to WAV
    wav_path = output_vtt.with_suffix('.wav')
    print(f"   Extracting audio → {wav_path.name}")
    result = subprocess.run([
        'ffmpeg', '-y',
        '-i', str(video_path),
        '-vn',              # no video
        '-ac', '1',         # mono
        '-ar', '16000',     # 16kHz sample rate
        '-c:a', 'pcm_s16le',
        str(wav_path),
    ], capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg audio extraction failed: {result.stderr}")

    # Step 2: Transcribe with faster-whisper
    print(f"   Loading whisper model ({model_size})…")
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        raise RuntimeError(
            "faster-whisper is not installed. Install it with:\n"
            "  pip install faster-whisper\n"
            "Or provide a --vtt file instead."
        )

    model = WhisperModel(model_size, device="cpu", compute_type="int8")
    print(f"   Transcribing audio…")
    whisper_segments, info = model.transcribe(
        str(wav_path),
        beam_size=5,
        word_timestamps=False,
        vad_filter=True,
    )

    print(f"   Detected language: {info.language} (probability {info.language_probability:.2f})")

    # Step 3: Write VTT
    vtt_lines = ["WEBVTT\n"]
    seg_count = 0
    for seg in whisper_segments:
        seg_count += 1
        start_ts = format_timestamp(seg.start)
        end_ts = format_timestamp(seg.end)
        text = seg.text.strip()
        if text:
            vtt_lines.append(f"\n{start_ts} --> {end_ts}")
            vtt_lines.append(text)

    output_vtt.write_text('\n'.join(vtt_lines), encoding='utf-8')

    # Clean up wav
    try:
        wav_path.unlink()
    except OSError:
        pass

    print(f"   ✅ Generated VTT with {seg_count} segments → {output_vtt.name}")
    return output_vtt

# Filler phrases that indicate non-essential content
FILLER_PATTERNS = [
    r"^(um+|uh+|ah+|oh+|hmm+)\.?$",
    r"^(ok|okay|yeah|yes|no|right|sure)\.?$",
    r"^(let me|give me|one sec|hold on)",
    r"can you hear",
    r"can you see",
    r"technical (difficulties|issues|problems)",
    r"^there'?s there'?s",
    r"^(hey|hi) (cortana|siri|alexa)",
    r"screen share",
    r"let me share",
    r"^that'?s not going",
]

# Default suggestions if none provided
DEFAULT_SUGGESTIONS = [
    "What were the main topics?",
    "Summarise the key takeaways",
    "Who were the speakers?",
    "What was discussed at the beginning?",
]


def parse_vtt(vtt_path: Path) -> list[dict]:
    """Parse VTT file into segments with timestamps and text."""
    segments = []
    content = vtt_path.read_text()
    
    # Split by double newlines to get cue blocks
    blocks = content.split('\n\n')
    
    for block in blocks:
        lines = block.strip().split('\n')
        if len(lines) < 2:
            continue
            
        # Find timestamp line
        for i, line in enumerate(lines):
            timestamp_match = re.match(
                r'(\d{2}:\d{2}:\d{2}\.\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2}\.\d{3})',
                line
            )
            if timestamp_match:
                start_str, end_str = timestamp_match.groups()
                start = parse_timestamp(start_str)
                end = parse_timestamp(end_str)
                
                # Get text lines after timestamp
                text_lines = lines[i+1:]
                text = ' '.join(text_lines)
                
                # Extract speaker
                speaker_match = re.search(r'<v ([^>]+)>', text)
                speaker = speaker_match.group(1) if speaker_match else "Unknown"
                speaker = re.sub(r'\s*\([^)]+\)', '', speaker).strip()
                
                # Clean text
                text = re.sub(r'<[^>]+>', '', text).strip()
                
                if text:
                    segments.append({
                        'start': start,
                        'end': end,
                        'start_str': start_str,
                        'end_str': end_str,
                        'speaker': speaker,
                        'text': text,
                    })
                break
    
    return segments


def parse_timestamp(ts: str) -> float:
    """Convert HH:MM:SS.mmm to seconds."""
    parts = ts.split(':')
    hours = int(parts[0])
    minutes = int(parts[1])
    seconds = float(parts[2])
    return hours * 3600 + minutes * 60 + seconds


def format_timestamp(seconds: float) -> str:
    """Convert seconds to HH:MM:SS.mmm format."""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = seconds % 60
    return f"{hours:02d}:{minutes:02d}:{secs:06.3f}"


def is_filler(text: str) -> bool:
    """Check if text is filler/non-essential content."""
    text_lower = text.lower().strip()
    if len(text_lower) < 10:
        for pattern in FILLER_PATTERNS:
            if re.search(pattern, text_lower, re.IGNORECASE):
                return True
    return False


def is_important(text: str, keywords: list[str]) -> bool:
    """Check if text contains important keywords."""
    text_lower = text.lower()
    return any(kw.lower() in text_lower for kw in keywords)


def score_segment(segment: dict, keywords: list[str]) -> float:
    """Score a segment's importance (higher = more important)."""
    text = segment['text']
    duration = segment['end'] - segment['start']
    
    score = 0.0
    if duration < 2:
        score -= 1
    if is_filler(text):
        score -= 5
    if keywords and is_important(text, keywords):
        score += 3
    
    word_count = len(text.split())
    if word_count > 20:
        score += 1
    if word_count > 50:
        score += 1
    if '?' in text:
        score += 0.5
    
    return score


def merge_adjacent_segments(segments: list[dict], gap_threshold: float = 2.0) -> list[dict]:
    """Merge segments that are close together into continuous ranges."""
    if not segments:
        return []
    
    merged = []
    current = {
        'start': segments[0]['start'],
        'end': segments[0]['end'],
        'segments': [segments[0]]
    }
    
    for seg in segments[1:]:
        gap = seg['start'] - current['end']
        if gap <= gap_threshold:
            current['end'] = seg['end']
            current['segments'].append(seg)
        else:
            merged.append(current)
            current = {
                'start': seg['start'],
                'end': seg['end'],
                'segments': [seg]
            }
    
    merged.append(current)
    return merged


def analyze_transcript(segments: list[dict], keywords: list[str]) -> tuple[list[dict], list[dict]]:
    """Analyze transcript and separate valuable from filler content."""
    valuable = []
    filler = []
    
    for seg in segments:
        score = score_segment(seg, keywords)
        seg['score'] = score
        if score >= 0:
            valuable.append(seg)
        else:
            filler.append(seg)
    
    print(f"\n📊 Transcript Analysis:")
    print(f"   Total segments: {len(segments)}")
    print(f"   Valuable segments: {len(valuable)}")
    print(f"   Filler segments: {len(filler)}")
    
    total_duration = segments[-1]['end'] - segments[0]['start'] if segments else 0
    valuable_duration = sum(s['end'] - s['start'] for s in valuable)
    
    print(f"\n⏱️  Duration Analysis:")
    print(f"   Original duration: {format_timestamp(total_duration)}")
    print(f"   Valuable content: {format_timestamp(valuable_duration)}")
    print(f"   Potential savings: {format_timestamp(total_duration - valuable_duration)}")
    
    return valuable, filler


def get_video_duration(video_path: Path) -> float:
    """Get video duration using ffprobe."""
    result = subprocess.run([
        'ffprobe', '-v', 'quiet',
        '-show_entries', 'format=duration',
        '-of', 'csv=p=0',
        str(video_path)
    ], capture_output=True, text=True)
    return float(result.stdout.strip())


def extract_segments(video_path: Path, ranges: list[dict], output_dir: Path, max_chunk_size_mb: int) -> list[dict]:
    """Extract video segments and create chunks."""
    output_dir.mkdir(parents=True, exist_ok=True)
    
    chunks = []
    current_chunk = {
        'index': 0,
        'ranges': [],
        'original_start': None,
        'original_end': None,
        'duration': 0,
    }
    
    print(f"\n🎬 Creating video chunks...")
    
    for range_info in ranges:
        start = range_info['start']
        end = range_info['end']
        duration = end - start
        
        if current_chunk['duration'] + duration > (max_chunk_size_mb / 1.5):
            if current_chunk['ranges']:
                chunks.append(current_chunk)
            current_chunk = {
                'index': len(chunks),
                'ranges': [],
                'original_start': start,
                'original_end': None,
                'duration': 0,
            }
        
        if current_chunk['original_start'] is None:
            current_chunk['original_start'] = start
        
        current_chunk['ranges'].append(range_info)
        current_chunk['original_end'] = end
        current_chunk['duration'] += duration
    
    if current_chunk['ranges']:
        chunks.append(current_chunk)
    
    print(f"   Will create {len(chunks)} chunks")
    
    for chunk in chunks:
        chunk_file = output_dir / f"chunk_{chunk['index']:03d}.mp4"
        
        if len(chunk['ranges']) == 1:
            r = chunk['ranges'][0]
            cmd = [
                'ffmpeg', '-y',
                '-ss', str(r['start']),
                '-i', str(video_path),
                '-t', str(r['end'] - r['start']),
                '-c:v', 'libx264', '-preset', 'fast', '-crf', '28',
                '-c:a', 'aac', '-b:a', '128k',
                '-movflags', '+faststart',
                str(chunk_file)
            ]
        else:
            temp_files = []
            for i, r in enumerate(chunk['ranges']):
                temp_file = output_dir / f"temp_{chunk['index']}_{i}.mp4"
                temp_files.append(temp_file)
                subprocess.run([
                    'ffmpeg', '-y',
                    '-ss', str(r['start']),
                    '-i', str(video_path),
                    '-t', str(r['end'] - r['start']),
                    '-c:v', 'libx264', '-preset', 'fast', '-crf', '28',
                    '-c:a', 'aac', '-b:a', '128k',
                    str(temp_file)
                ], capture_output=True)
            
            concat_file = output_dir / f"concat_{chunk['index']}.txt"
            with open(concat_file, 'w') as f:
                for temp_file in temp_files:
                    f.write(f"file '{temp_file.name}'\n")
            
            cmd = [
                'ffmpeg', '-y',
                '-f', 'concat', '-safe', '0',
                '-i', str(concat_file),
                '-c', 'copy', '-movflags', '+faststart',
                str(chunk_file)
            ]
        
        print(f"   Extracting chunk {chunk['index']} ({format_timestamp(chunk['duration'])})")
        subprocess.run(cmd, capture_output=True)
        
        if chunk_file.exists():
            size_mb = chunk_file.stat().st_size / (1024 * 1024)
            chunk['file'] = chunk_file.name
            chunk['size_mb'] = round(size_mb, 2)
            print(f"      ✅ {chunk_file.name} ({size_mb:.1f} MB)")
        
        for f in output_dir.glob(f"temp_{chunk['index']}_*.mp4"):
            f.unlink()
        for f in output_dir.glob(f"concat_{chunk['index']}.txt"):
            f.unlink()
    
    return chunks


def create_simple_chunks(video_path: Path, output_dir: Path, segments: list[dict],
                         metadata: dict, max_chunk_size_mb: int) -> list[dict]:
    """Simple chunking: Split video into time-based chunks without removing content."""
    output_dir.mkdir(parents=True, exist_ok=True)
    
    duration = get_video_duration(video_path)
    target_size_mb = max_chunk_size_mb
    chunk_duration = min(target_size_mb / 1.5, 300)
    num_chunks = int(duration / chunk_duration) + 1
    
    print(f"\n🎬 Creating {num_chunks} video chunks (~{chunk_duration:.0f}s each)...")
    
    chunks = []
    for i in range(num_chunks):
        start = i * chunk_duration
        end = min((i + 1) * chunk_duration, duration)
        
        if start >= duration:
            break
        
        chunk_file = output_dir / f"chunk_{i:03d}.mp4"
        print(f"   Chunk {i}: {format_timestamp(start)} - {format_timestamp(end)}")
        
        subprocess.run([
            'ffmpeg', '-y',
            '-ss', str(start),
            '-i', str(video_path),
            '-t', str(end - start),
            '-c:v', 'libx264', '-preset', 'fast', '-crf', '26',
            '-c:a', 'aac', '-b:a', '128k',
            '-movflags', '+faststart',
            str(chunk_file)
        ], capture_output=True)
        
        if chunk_file.exists():
            size_mb = chunk_file.stat().st_size / (1024 * 1024)
            chunks.append({
                'index': i,
                'file': chunk_file.name,
                'size_mb': round(size_mb, 2),
                'original_start': start,
                'original_end': end,
                'duration': end - start,
            })
            print(f"      ✅ {chunk_file.name} ({size_mb:.1f} MB)")
    
    # Map transcript segments to chunks
    timestamp_index = []
    for seg in segments:
        for chunk in chunks:
            if chunk['original_start'] <= seg['start'] < chunk['original_end']:
                chunk_position = seg['start'] - chunk['original_start']
                timestamp_index.append({
                    'original_start': seg['start'],
                    'original_end': seg['end'],
                    'chunk_index': chunk['index'],
                    'chunk_file': chunk['file'],
                    'chunk_position': chunk_position,
                    'speaker': seg['speaker'],
                    'text': seg['text'],
                })
                break
    
    # Build manifest with metadata
    manifest = {
        'id': metadata['id'],
        'title': metadata['title'],
        'description': metadata.get('description', ''),
        'suggestions': metadata.get('suggestions', DEFAULT_SUGGESTIONS),
        'keywords': metadata.get('keywords', []),
        'created': datetime.now().isoformat(),
        'original_video': video_path.name,
        'total_chunks': len(chunks),
        'chunks': chunks,
        'segments': timestamp_index,
        'total_segments': len(timestamp_index),
    }
    
    manifest_file = output_dir / 'manifest.json'
    with open(manifest_file, 'w') as f:
        json.dump(manifest, f, indent=2)
    
    print(f"\n📄 Created manifest.json with {len(timestamp_index)} indexed segments")
    return chunks


def update_video_index(videos_dir: Path, metadata: dict, segment_count: int, chunk_count: int):
    """Update or create videos/index.json with the new video entry."""
    index_file = videos_dir / 'index.json'
    
    if index_file.exists():
        with open(index_file) as f:
            index = json.load(f)
    else:
        index = {'videos': []}
    
    # Remove existing entry with same ID
    index['videos'] = [v for v in index['videos'] if v['id'] != metadata['id']]
    
    # Add new entry
    index['videos'].append({
        'id': metadata['id'],
        'title': metadata['title'],
        'description': metadata.get('description', ''),
        'segments': segment_count,
        'chunks': chunk_count,
    })
    
    with open(index_file, 'w') as f:
        json.dump(index, f, indent=2)
    
    print(f"📇 Updated {index_file} ({len(index['videos'])} videos)")


def main():
    parser = argparse.ArgumentParser(
        description='ClipChat — Video Processor',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python process_video.py --video "meeting.mp4" --vtt "meeting.vtt" --id team-meeting --title "Team Meeting Q1"
  python process_video.py --video "talk.mp4" --vtt "talk.vtt" --id keynote --title "Keynote" --keywords "ai,cloud,strategy"
        """
    )
    parser.add_argument('--video', required=True, help='Path to the source video file')
    parser.add_argument('--vtt', default=None, help='Path to the VTT transcript file (auto-transcribes if omitted)')
    parser.add_argument('--id', required=True, help='URL-friendly slug (e.g. "team-meeting")')
    parser.add_argument('--whisper-model', default='medium', help='Whisper model size (default: medium)')
    parser.add_argument('--title', help='Human-readable title (defaults to --id)')
    parser.add_argument('--description', default='', help='Short description of the video')
    parser.add_argument('--output', help='Output directory (defaults to videos/<id>)')
    parser.add_argument('--keywords', default='', help='Comma-separated important keywords for RAG scoring')
    parser.add_argument('--suggestions', default='', help='Comma-separated suggested questions for the chat UI')
    parser.add_argument('--max-size', type=int, default=90, help='Max chunk size in MB (default: 90)')
    
    args = parser.parse_args()
    
    video_path = Path(args.video)
    vtt_path = Path(args.vtt) if args.vtt else None
    video_id = args.id
    title = args.title or video_id
    output_dir = Path(args.output) if args.output else Path('videos') / video_id
    keywords = [k.strip() for k in args.keywords.split(',') if k.strip()] if args.keywords else []
    suggestions = [s.strip() for s in args.suggestions.split(',') if s.strip()] if args.suggestions else DEFAULT_SUGGESTIONS
    
    metadata = {
        'id': video_id,
        'title': title,
        'description': args.description,
        'keywords': keywords,
        'suggestions': suggestions,
    }
    
    print("🎬 ClipChat — Video Processor")
    print("=" * 50)
    
    if not video_path.exists():
        print(f"❌ Video file not found: {video_path}")
        return
    
    if not shutil.which('ffmpeg'):
        print("❌ ffmpeg not found. Please install it: brew install ffmpeg")
        return
    
    print(f"\n📁 Video: {video_path.name}")
    print(f"   Size: {video_path.stat().st_size / (1024*1024):.1f} MB")
    print(f"   ID: {video_id}")
    print(f"   Title: {title}")
    print(f"   Output: {output_dir}")
    
    # Auto-transcribe if no VTT provided
    if vtt_path is None or not vtt_path.exists():
        if vtt_path and not vtt_path.exists():
            print(f"⚠️  VTT file not found: {vtt_path} — will auto-transcribe")
        output_dir.mkdir(parents=True, exist_ok=True)
        vtt_path = output_dir / f"{video_id}.vtt"
        transcribe_video(video_path, vtt_path, model_size=args.whisper_model)
    
    # Parse transcript
    print(f"\n📝 Parsing transcript: {vtt_path.name}")
    segments = parse_vtt(vtt_path)
    print(f"   Found {len(segments)} segments")
    
    # Analyze transcript
    valuable, filler = analyze_transcript(segments, keywords)
    
    # Ask user preference
    print("\n" + "=" * 50)
    print("Choose processing mode:")
    print("  1. Simple chunking (keep all content, just split into parts)")
    print("  2. Smart chunking (remove filler, keep valuable content)")
    print("")
    
    choice = input("Enter choice (1 or 2) [default: 1]: ").strip() or "1"
    
    if choice == "2":
        ranges = merge_adjacent_segments(valuable, gap_threshold=3.0)
        print(f"\n📦 Merged into {len(ranges)} continuous ranges")
        chunks = extract_segments(video_path, ranges, output_dir, args.max_size)
        # Build manifest for smart chunking
        timestamp_index = []
        chunk_offset = 0
        for chunk in chunks:
            for range_info in chunk['ranges']:
                for seg in range_info['segments']:
                    chunk_position = chunk_offset + (seg['start'] - range_info['start'])
                    timestamp_index.append({
                        'original_start': seg['start'],
                        'original_end': seg['end'],
                        'chunk_index': chunk['index'],
                        'chunk_file': chunk.get('file', f"chunk_{chunk['index']:03d}.mp4"),
                        'chunk_position': chunk_position,
                        'speaker': seg['speaker'],
                        'text': seg['text'],
                    })
                chunk_offset += range_info['end'] - range_info['start']
        
        manifest = {
            'id': metadata['id'],
            'title': metadata['title'],
            'description': metadata.get('description', ''),
            'suggestions': metadata.get('suggestions', DEFAULT_SUGGESTIONS),
            'keywords': metadata.get('keywords', []),
            'created': datetime.now().isoformat(),
            'original_video': video_path.name,
            'total_chunks': len(chunks),
            'chunks': [{'index': c['index'], 'file': c.get('file'), 'size_mb': c.get('size_mb'),
                        'original_start': c['original_start'], 'original_end': c['original_end'],
                        'duration': c['duration']} for c in chunks],
            'segments': timestamp_index,
            'total_segments': len(timestamp_index),
        }
        manifest_file = output_dir / 'manifest.json'
        with open(manifest_file, 'w') as f:
            json.dump(manifest, f, indent=2)
        print(f"\n📄 Created manifest.json with {len(timestamp_index)} indexed segments")
        segment_count = len(timestamp_index)
    else:
        chunks = create_simple_chunks(video_path, output_dir, segments, metadata, args.max_size)
        segment_count = len(segments)
    
    # Update the video index
    videos_dir = output_dir.parent
    update_video_index(videos_dir, metadata, segment_count, len(chunks))
    
    print("\n" + "=" * 50)
    print("✅ Processing complete!")
    print(f"📁 Output directory: {output_dir}/")
    print(f"📦 Created {len(chunks)} chunks")
    
    total_size = sum(c.get('size_mb', 0) for c in chunks)
    print(f"💾 Total size: {total_size:.1f} MB")
    
    print(f"\n🚀 Open in ClipChat:")
    print(f"   http://localhost:4280/?video={video_id}")


if __name__ == "__main__":
    main()
