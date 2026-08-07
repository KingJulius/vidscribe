# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
# Setup (one-time)
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"

# Run all tests
.venv/bin/pytest

# Run a single test file / test
.venv/bin/pytest tests/test_url_parser.py
.venv/bin/pytest tests/test_transcript.py::test_long_pause_creates_paragraph_break

# Run the app
.venv/bin/vidscribe "https://www.youtube.com/watch?v=VIDEO_ID"
.venv/bin/vidscribe --model tiny path/to/video.mp4   # local file mode
.venv/bin/vidscribe -i                               # interactive loop
```

Drive interactive mode non-interactively by piping lines: `printf 'URL\nn\nexit\n' | vidscribe -i`.

Unit tests are network-free and never import torch/whisper (fakes injected via `sys.modules`); end-to-end verification requires hitting real YouTube (a reliable test video: `jNQXAC9IVRw`, "Me at the zoo") or, for local mode, generating a test clip with `say` + `ffmpeg` (see README of plan; TTS speech transcribes near-deterministically). The save prompt reads stdin, so pipe `echo n |` or `echo y |` when running non-interactively.

## Architecture

Single-shot CLI (positional `source`) or interactive loop (`-i`, mutually exclusive with the positional): both run the same `_process_source()` pipeline. The source is auto-detected — an existing file path routes to local Whisper transcription (`_local_pipeline`), anything else is treated as a YouTube URL (`_youtube_pipeline`). Both pipelines return the same `(title, channel, url, segments)` shape and share the clean → display → save tail. `--input-dir` (validated to exist at parse time) is the fallback base for resolving non-absolute file names in `_process_source`; `--output-dir` is threaded through to `write_markdown`'s `output_dir` param. The interactive loop always exits 0 (exit/quit/EOF/Ctrl-C) and re-prompts after per-source errors; KeyboardInterrupt propagates out of `_process_source` so single-shot mode can return 130 while interactive returns 0. `src/` layout package (`src/vidscribe/`), one module per pipeline stage, orchestrated by `cli.py:main()`:

1. `url_parser.extract_video_id` — the single validation gate; everything downstream assumes a clean 11-char video ID. All later stages use the canonical `https://www.youtube.com/watch?v=<id>` URL built in `cli.py`, never the raw user URL.
2. `metadata.fetch_metadata` — title/channel via YouTube's keyless oEmbed endpoint. Called **before** the transcript fetch because its 400/404 is the fastest "video doesn't exist" signal.
3. `transcript.fetch_raw_transcript` — uses `youtube-transcript-api` **v1.x instance API**: `YouTubeTranscriptApi().fetch(video_id).to_raw_data()`. The pre-1.0 `get_transcript()` static method no longer exists — do not reintroduce it. Catches `CouldNotRetrieveTranscript` (base class of all the library's per-cause exceptions) rather than enumerating subtypes.
4. `transcript.clean_transcript` — deterministic paragraph grouping: break on inter-segment silence > `PAUSE_THRESHOLD` (2.0s) or length > `MAX_PARAGRAPH_CHARS` (500) at a sentence boundary; HTML-unescapes caption text. Auto-generated captions lack punctuation, so their output relies on pause breaks alone.
5. `local_media` (local mode) — `ensure_ffmpeg()` gate first (whisper shells out to the ffmpeg binary; brew hint on missing), then **lazy** `import whisper` inside `load_whisper_model()` so YouTube runs never pay the multi-second torch import (URL-mode startup is ~0.1s — keep it that way; never import whisper at module top level). `adapt_whisper_segments` converts whisper's `{'text','start','end'}` to the shared `{'text','start','duration'}` shape. Default model `base`, overridden by `--model` (free-form, no `choices=` — unknown names surface whisper's own error listing valid models; the flag is ignored with a warning in single-shot URL mode; in interactive mode it silently applies to any file paths entered during the session). Local metadata: title = filename stem, channel = "Local file", url = absolute path.
6. `display.display_video` (rich panel + body; `panel_title` param switches "YouTube Transcript"/"Local Transcript") and `save.write_markdown` (sanitized-title filename, ` (2)` suffix on collision — never overwrites; optional `coverage` param adds a **Coverage:** header line). `transcript.coverage_percent` computes percent of video covered by segments — exact total via `local_media.media_duration` (ffprobe) for local files, last-caption-end fallback for YouTube; printed after every transcript.

Error contract: each fetch module wraps its failures into one typed exception (`InvalidYouTubeURLError`, `MetadataFetchError`, `TranscriptUnavailableError`); `cli.py` is the only place that catches, prints to stderr via rich, and returns exit code 1. No raw tracebacks should ever reach the user — there is a broad `except Exception` safety net in `main()`.
