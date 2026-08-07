# vidscribe

Terminal app that fetches the transcript of a YouTube video **or a local
video/audio file**, cleans it into readable paragraphs, displays it, and can
optionally save it as a markdown file.

No YouTube API key required — YouTube transcripts come via
`youtube-transcript-api` and metadata via YouTube's public oEmbed endpoint.
Local files are transcribed on-device with OpenAI Whisper.

## Setup

```bash
brew install ffmpeg          # required for local file transcription
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

Note: installing pulls in PyTorch (~2GB) for Whisper. If `import whisper`
ever fails on Python 3.13, recreate the venv with Python 3.12
(`brew install python@3.12`).

## Usage

```bash
# YouTube video
vidscribe "https://www.youtube.com/watch?v=VIDEO_ID"

# Local video or audio file (transcribed with Whisper, default model: base)
vidscribe path/to/video.mp4
vidscribe --model small path/to/interview.mp4

# Interactive session: prompts for URLs or file paths until you type 'exit'
vidscribe -i

# Resolve bare file names against a base directory; save transcripts elsewhere
vidscribe --input-dir ~/Movies --output-dir ~/Documents/notes -i
```

In interactive mode you're prompted for a URL or file path after each
transcript — including after errors — and leave with `exit`, `quit`, Ctrl-D,
or Ctrl-C. `--model` given at launch applies to any local files entered
during the session.

Supported URL forms: `watch?v=`, `youtu.be/`, `/embed/`, `/shorts/`, `/live/`,
with or without extra query parameters. Local mode auto-detects: if the
argument is an existing file, it's transcribed locally; the first run
downloads the Whisper model to `~/.cache/whisper`.

The transcript is printed to the terminal, then you're asked whether to save it
as a markdown file (named after the video title) in a `transcripts/`
subdirectory of the current directory (override with `--output-dir`; created
on first save). That directory is gitignored. With `--input-dir DIR`, a bare
file name like `clip.mp4` — as the argument or at the interactive prompt —
resolves against DIR; explicit/absolute paths always take precedence.
After every transcript the app reports the percentage of the video's
duration that the transcript covers; the same figure is embedded in the
saved markdown header (exact media duration via ffprobe for local files,
measured against the last caption's end for YouTube).

## Tests

```bash
pytest
```
