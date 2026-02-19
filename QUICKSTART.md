# Transcripter Quick Start Guide

## First Run (Setup)

```bash
# Install package (one-time)
pip install -e .

# Run initial setup (one-time)
python -m transcripter setup
```

This will:
1. Show privacy consent dialog (read and accept)
2. Download Whisper model (base.en, ~1.4GB) — takes a few minutes
3. Detect audio devices (should find "Stereo Mix" or similar loopback)
4. Create config in `%APPDATA%\Transcripter\`

## Check Audio Setup

```bash
python -m transcripter devices
```

Look for a device with "Stereo Mix" or "loopback" or "What U Hear" in the name. If you don't see one:

**Windows Settings** → Sound → Advanced → App volume and device preferences → find "Stereo Mix" and enable it

OR install VB-Audio Virtual Cable from https://vb-audio.com/Cable/

## Record & Transcribe

### Option 1: Record for fixed duration

```bash
python -m transcripter record --duration 30
```

This will:
1. Start recording system audio
2. Record for 30 seconds
3. Save audio to session folder
4. Transcribe with Whisper
5. Write output files (TXT, SRT, JSON)

### Option 2: Record until user stops

```bash
python -m transcripter record
```

Recording starts. Press **Enter** to stop and transcribe.

## Check Results

```bash
# List all sessions
python -m transcripter list
```

You'll see all recorded sessions with their state and duration.

```bash
# Open a session folder in Windows Explorer
python -m transcripter open <session_id>
```

The session folder will contain:
- `audio.wav` — Captured system audio (16kHz mono)
- `transcript.txt` — Full transcription
- `transcript.srt` — SRT subtitle file (can use in video editors)
- `transcript.json` — Segments with timestamps
- `manifest.json` — Session metadata

## Transcribe Existing Audio

If you have a WAV file (16kHz or any rate):

```bash
python -m transcripter transcribe <session_id>
```

## Configure Model Size

Change the Whisper model for speed vs. accuracy tradeoff:

```bash
python -m transcripter config --model tiny.en    # Fastest
python -m transcripter config --model base.en    # Balanced (default)
python -m transcripter config --model small.en   # Higher accuracy
python -m transcripter config --model medium.en  # Best accuracy
```

## Troubleshooting

### Issue: "No WASAPI loopback found"

**Solution 1 (Recommended)**: Enable Stereo Mix
- Search "Sound settings" in Windows
- Go to "Advanced" section
- Enable "Stereo Mix" (also called "What U Hear")
- Restart Transcripter

**Solution 2**: Install virtual cable
- Download VB-Audio Virtual Cable
- Run installer
- Select the cable as loopback device

### Issue: Recording produces silent audio

- Ensure you have audio playing during the recording
- Check system volume
- Verify Stereo Mix is enabled and set as default recording device

### Issue: Model download fails

- Check internet connection
- Ensure 2GB free disk space
- Models go to: `%APPDATA%\Transcripter\models\`
- Manually delete and retry if corrupted

### Issue: Slow transcription

This is normal for CPU-only inference:
- `tiny.en`: ~10 min per 1 hour audio
- `base.en`: ~15 min per 1 hour audio (default)
- `small.en`: ~25 min per 1 hour audio
- `medium.en`: ~45 min per 1 hour audio

## Example Workflow

```bash
# 1. First time setup
python -m transcripter setup

# 2. Verify audio devices
python -m transcripter devices

# 3. Record a Teams call or podcast
#    (play audio from browser/app)
python -m transcripter record --duration 60

# 4. Wait for transcription to complete

# 5. List sessions
python -m transcripter list

# 6. Open session folder
python -m transcripter open <session_id>

# 7. Check files: transcript.txt, transcript.srt, etc.
```

## Configuration File

Edit `%APPDATA%\Transcripter\config.toml` to customize:

```toml
# Model size: tiny.en, base.en, small.en, medium.en
model_size = "base.en"

# Compute type: int8 (fast), float32 (accurate)
compute_type = "int8"

# Output formats: txt, srt, json, docx
output_formats = ["txt", "srt"]

# Auto-delete audio.wav after transcription?
auto_delete_audio = false
```

## Privacy

✅ Your data stays on your machine:
- Audio recordings: `%APPDATA%\Transcripter\sessions\`
- Models: `%APPDATA%\Transcripter\models\`
- Config: `%APPDATA%\Transcripter\config.toml`

Network traffic:
- Model download (first run only, from Hugging Face)
- No telemetry or analytics ever

## Advanced: Transcribe Existing Audio File

If you have an audio file (any format, any sample rate):

```bash
# Create a new session with your audio file
python -m transcripter transcribe <session_id>
```

## Getting Help

```bash
# Show all commands
python -m transcripter --help

# Help for specific command
python -m transcripter record --help
python -m transcripter setup --help
```

---

**Need more info?** See `README.md` for detailed documentation.
