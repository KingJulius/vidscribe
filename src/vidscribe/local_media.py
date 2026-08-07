"""Transcribe local video/audio files with openai-whisper."""

import shutil
import subprocess
from pathlib import Path

DEFAULT_MODEL = "base"


class LocalTranscriptionError(Exception):
    """Raised when a local media file cannot be transcribed."""


def local_metadata(path: Path) -> dict:
    """Return {'title', 'author_name', 'url'} synthesized from the file path."""
    resolved = path.resolve()
    return {"title": resolved.stem, "author_name": "Local file", "url": str(resolved)}


def ensure_ffmpeg() -> None:
    """Raise LocalTranscriptionError if the ffmpeg binary is not on PATH."""
    if shutil.which("ffmpeg") is None:
        raise LocalTranscriptionError(
            "ffmpeg is required to read local media files but was not found. "
            "Install it with: brew install ffmpeg"
        )


def media_duration(path: Path) -> "float | None":
    """Total duration of the media file in seconds via ffprobe, or None."""
    ffprobe = shutil.which("ffprobe")
    if ffprobe is None:
        return None
    try:
        result = subprocess.run(
            [
                ffprobe,
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(path),
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        return float(result.stdout.strip())
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def load_whisper_model(model_name: str = DEFAULT_MODEL):
    """Lazy-import whisper and load the named model (downloads on first use)."""
    try:
        import whisper  # heavy: pulls in torch; only pay this cost in local mode
    except ImportError as e:
        raise LocalTranscriptionError(
            f"Could not import whisper ({e}). On Python 3.13 this may be a numba "
            "incompatibility; recreating the venv with Python 3.12 is the fallback."
        ) from e
    try:
        return whisper.load_model(model_name)
    except RuntimeError as e:
        # whisper raises RuntimeError for unknown model names, listing valid ones
        raise LocalTranscriptionError(str(e)) from e
    except Exception as e:  # noqa: BLE001 - includes download/network failures
        raise LocalTranscriptionError(
            f"Could not load Whisper model '{model_name}': {e}. First use downloads "
            "the model to ~/.cache/whisper and needs a network connection."
        ) from e


def transcribe_file(model, path: Path) -> "list[dict]":
    """Run whisper on the file; return segments in the shared segment dict shape."""
    try:
        result = model.transcribe(str(path), fp16=False)
    except RuntimeError as e:
        raise LocalTranscriptionError(
            f"Could not decode audio from '{path.name}'. "
            "Make sure it is a valid video or audio file with an audio track."
        ) from e
    except Exception as e:  # noqa: BLE001 - single error type for cli.py to handle
        raise LocalTranscriptionError(f"Transcription failed: {e}") from e
    return adapt_whisper_segments(result.get("segments", []))


def adapt_whisper_segments(whisper_segments: "list[dict]") -> "list[dict]":
    """Convert whisper's {'text','start','end'} segments to {'text','start','duration'}."""
    return [
        {"text": s["text"], "start": s["start"], "duration": s["end"] - s["start"]}
        for s in whisper_segments
    ]
