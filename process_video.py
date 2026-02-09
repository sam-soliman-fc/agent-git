#!/usr/bin/env python3
"""
Video Processing Script for Training Video Chat Assistant

This script:
1. Parses the VTT transcript to identify valuable vs filler content
2. Extracts important segments from the video
3. Chunks the video into GitHub-compatible sizes (<95MB)
4. Creates a manifest.json mapping chunks to original timestamps

Requirements:
    pip install webvtt-py

Usage:
    python process_video.py
"""

import json
import subprocess
import re
from pathlib import Path
from datetime import datetime
import shutil

# === CONFIGURATION ===
VIDEO_FILE = "GitHub Copilot Excitement Day Kickoff-20260206_131137-Meeting Recording.mp4"
VTT_FILE = "GitHub Copilot Excitement Day Kickoff.vtt"
OUTPUT_DIR = Path("video_chunks")
MAX_CHUNK_SIZE_MB = 90  # Stay under GitHub's 100MB limit
MIN_SEGMENT_DURATION = 3  # Minimum seconds for a segment to be considered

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

# Important keywords that indicate valuable content
IMPORTANT_KEYWORDS = [
    "copilot", "github", "agent", "ai", "automation",
    "code", "development", "engineering", "architecture",
    "demo", "example", "feature", "capability",
    "training", "learn", "understand", "explain",
    "microsoft", "avinard", "avanade",
    "cupcake",  # You mentioned this was part of the agenda!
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
    
    # Very short utterances are often filler
    if len(text_lower) < 10:
        for pattern in FILLER_PATTERNS:
            if re.search(pattern, text_lower, re.IGNORECASE):
                return True
    
    return False


def is_important(text: str) -> bool:
    """Check if text contains important keywords."""
    text_lower = text.lower()
    return any(kw in text_lower for kw in IMPORTANT_KEYWORDS)


def score_segment(segment: dict) -> float:
    """Score a segment's importance (higher = more important)."""
    text = segment['text']
    duration = segment['end'] - segment['start']
    
    score = 0.0
    
    # Penalize very short segments
    if duration < 2:
        score -= 1
    
    # Penalize filler
    if is_filler(text):
        score -= 5
    
    # Reward important content
    if is_important(text):
        score += 3
    
    # Reward longer substantive content
    word_count = len(text.split())
    if word_count > 20:
        score += 1
    if word_count > 50:
        score += 1
    
    # Reward questions (often discussion points)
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
            # Extend current range
            current['end'] = seg['end']
            current['segments'].append(seg)
        else:
            # Start new range
            merged.append(current)
            current = {
                'start': seg['start'],
                'end': seg['end'],
                'segments': [seg]
            }
    
    merged.append(current)
    return merged


def analyze_transcript(segments: list[dict]) -> tuple[list[dict], list[dict]]:
    """Analyze transcript and separate valuable from filler content."""
    valuable = []
    filler = []
    
    for seg in segments:
        score = score_segment(seg)
        seg['score'] = score
        
        if score >= 0:
            valuable.append(seg)
        else:
            filler.append(seg)
    
    print(f"\n📊 Transcript Analysis:")
    print(f"   Total segments: {len(segments)}")
    print(f"   Valuable segments: {len(valuable)}")
    print(f"   Filler segments: {len(filler)}")
    
    # Calculate time savings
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


def extract_segments(video_path: Path, ranges: list[dict], output_dir: Path) -> list[dict]:
    """Extract video segments and create chunks."""
    output_dir.mkdir(exist_ok=True)
    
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
        
        # Estimate size (rough: 1.5MB per second for compressed video)
        estimated_size = duration * 1.5
        
        # Check if we need to start a new chunk
        if current_chunk['duration'] + duration > (MAX_CHUNK_SIZE_MB / 1.5):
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
    
    # Don't forget the last chunk
    if current_chunk['ranges']:
        chunks.append(current_chunk)
    
    print(f"   Will create {len(chunks)} chunks")
    
    # Extract each chunk
    for chunk in chunks:
        chunk_file = output_dir / f"chunk_{chunk['index']:03d}.mp4"
        
        # Build filter complex for concatenating ranges
        if len(chunk['ranges']) == 1:
            # Single range - simple extraction
            r = chunk['ranges'][0]
            cmd = [
                'ffmpeg', '-y',
                '-ss', str(r['start']),
                '-i', str(video_path),
                '-t', str(r['end'] - r['start']),
                '-c:v', 'libx264',
                '-preset', 'fast',
                '-crf', '28',  # Good compression
                '-c:a', 'aac',
                '-b:a', '128k',
                '-movflags', '+faststart',
                str(chunk_file)
            ]
        else:
            # Multiple ranges - need concat
            # Create temp files for each range
            temp_files = []
            for i, r in enumerate(chunk['ranges']):
                temp_file = output_dir / f"temp_{chunk['index']}_{i}.mp4"
                temp_files.append(temp_file)
                
                subprocess.run([
                    'ffmpeg', '-y',
                    '-ss', str(r['start']),
                    '-i', str(video_path),
                    '-t', str(r['end'] - r['start']),
                    '-c:v', 'libx264',
                    '-preset', 'fast',
                    '-crf', '28',
                    '-c:a', 'aac',
                    '-b:a', '128k',
                    str(temp_file)
                ], capture_output=True)
            
            # Create concat file
            concat_file = output_dir / f"concat_{chunk['index']}.txt"
            with open(concat_file, 'w') as f:
                for temp_file in temp_files:
                    f.write(f"file '{temp_file.name}'\n")
            
            # Concatenate
            cmd = [
                'ffmpeg', '-y',
                '-f', 'concat',
                '-safe', '0',
                '-i', str(concat_file),
                '-c', 'copy',
                '-movflags', '+faststart',
                str(chunk_file)
            ]
        
        print(f"   Extracting chunk {chunk['index']} ({format_timestamp(chunk['duration'])})")
        subprocess.run(cmd, capture_output=True)
        
        # Get actual file size
        if chunk_file.exists():
            size_mb = chunk_file.stat().st_size / (1024 * 1024)
            chunk['file'] = chunk_file.name
            chunk['size_mb'] = round(size_mb, 2)
            print(f"      ✅ {chunk_file.name} ({size_mb:.1f} MB)")
        
        # Cleanup temp files
        for f in output_dir.glob(f"temp_{chunk['index']}_*.mp4"):
            f.unlink()
        for f in output_dir.glob(f"concat_{chunk['index']}.txt"):
            f.unlink()
    
    return chunks


def create_manifest(chunks: list[dict], segments: list[dict], output_dir: Path):
    """Create manifest.json with chunk info and timestamp mappings."""
    
    # Build timestamp index for quick lookups
    timestamp_index = []
    
    chunk_offset = 0
    for chunk in chunks:
        for range_info in chunk['ranges']:
            for seg in range_info['segments']:
                # Calculate position within the chunked video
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
        'created': datetime.now().isoformat(),
        'total_chunks': len(chunks),
        'chunks': [{
            'index': c['index'],
            'file': c.get('file'),
            'size_mb': c.get('size_mb'),
            'original_start': c['original_start'],
            'original_end': c['original_end'],
            'duration': c['duration'],
        } for c in chunks],
        'segments': timestamp_index,
        'total_segments': len(timestamp_index),
    }
    
    manifest_file = output_dir / 'manifest.json'
    with open(manifest_file, 'w') as f:
        json.dump(manifest, f, indent=2)
    
    print(f"\n📄 Created manifest.json with {len(timestamp_index)} indexed segments")
    return manifest


def create_simple_chunks(video_path: Path, output_dir: Path, segments: list[dict]) -> list[dict]:
    """
    Simple chunking: Split video into time-based chunks without removing content.
    This preserves all content while keeping files under GitHub's limit.
    """
    output_dir.mkdir(exist_ok=True)
    
    duration = get_video_duration(video_path)
    
    # Calculate chunk duration to stay under size limit
    # Estimate ~1.5 MB per second after compression
    target_size_mb = MAX_CHUNK_SIZE_MB
    chunk_duration = target_size_mb / 1.5  # ~60 seconds per chunk
    
    # Adjust to nice round numbers
    chunk_duration = min(chunk_duration, 300)  # Max 5 minutes per chunk
    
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
            '-c:v', 'libx264',
            '-preset', 'fast',
            '-crf', '26',
            '-c:a', 'aac',
            '-b:a', '128k',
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
    
    # Create manifest
    timestamp_index = []
    for seg in segments:
        # Find which chunk this segment belongs to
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
    
    manifest = {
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


def main():
    print("🎬 Training Video Processor")
    print("=" * 50)
    
    video_path = Path(VIDEO_FILE)
    vtt_path = Path(VTT_FILE)
    
    if not video_path.exists():
        print(f"❌ Video file not found: {video_path}")
        return
    
    if not vtt_path.exists():
        print(f"❌ VTT file not found: {vtt_path}")
        return
    
    # Check for ffmpeg
    if not shutil.which('ffmpeg'):
        print("❌ ffmpeg not found. Please install it: brew install ffmpeg")
        return
    
    print(f"\n📁 Video: {video_path.name}")
    print(f"   Size: {video_path.stat().st_size / (1024*1024):.1f} MB")
    
    # Parse transcript
    print(f"\n📝 Parsing transcript: {vtt_path.name}")
    segments = parse_vtt(vtt_path)
    print(f"   Found {len(segments)} segments")
    
    # Analyze transcript
    valuable, filler = analyze_transcript(segments)
    
    # Ask user preference
    print("\n" + "=" * 50)
    print("Choose processing mode:")
    print("  1. Simple chunking (keep all content, just split into parts)")
    print("  2. Smart chunking (remove filler, keep valuable content)")
    print("")
    
    choice = input("Enter choice (1 or 2) [default: 1]: ").strip() or "1"
    
    if choice == "2":
        # Smart chunking - merge valuable segments and extract
        ranges = merge_adjacent_segments(valuable, gap_threshold=3.0)
        print(f"\n📦 Merged into {len(ranges)} continuous ranges")
        chunks = extract_segments(video_path, ranges, OUTPUT_DIR)
        create_manifest(chunks, valuable, OUTPUT_DIR)
    else:
        # Simple chunking - just split by time
        chunks = create_simple_chunks(video_path, OUTPUT_DIR, segments)
    
    print("\n" + "=" * 50)
    print("✅ Processing complete!")
    print(f"📁 Output directory: {OUTPUT_DIR}/")
    print(f"📦 Created {len(chunks)} chunks")
    
    total_size = sum(c.get('size_mb', 0) for c in chunks)
    print(f"💾 Total size: {total_size:.1f} MB")
    
    print("\nNext steps:")
    print("  1. Copy video_chunks/ to your repo")
    print("  2. Commit and push to GitHub")
    print("  3. Enable GitHub Pages")
    print("  4. Share the URL!")


if __name__ == "__main__":
    main()
