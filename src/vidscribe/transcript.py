"""Fetch a video's transcript and clean it into readable prose."""

import html
import re

import requests
from youtube_transcript_api import CouldNotRetrieveTranscript, YouTubeTranscriptApi

# A gap this long between caption segments is treated as a paragraph break.
PAUSE_THRESHOLD = 2.0
# Paragraphs longer than this are split at the next sentence boundary.
MAX_PARAGRAPH_CHARS = 500


class TranscriptUnavailableError(Exception):
    """Raised when no transcript could be fetched for the video."""


def fetch_raw_transcript(video_id: str) -> "list[dict]":
    """Fetch the transcript as a list of {'text', 'start', 'duration'} dicts."""
    try:
        fetched = YouTubeTranscriptApi().fetch(video_id)
        return fetched.to_raw_data()
    except CouldNotRetrieveTranscript as e:
        raise TranscriptUnavailableError(_summarize_library_error(e)) from e
    except requests.exceptions.RequestException as e:
        raise TranscriptUnavailableError(
            "Network error while fetching transcript. Check your internet connection."
        ) from e
    except Exception as e:  # noqa: BLE001 - single error type for cli.py to handle
        raise TranscriptUnavailableError(f"Could not fetch transcript: {e}") from e


def _summarize_library_error(e: Exception) -> str:
    # The library's messages are descriptive but include a long "cause" essay;
    # keep only the first line for a clean terminal error.
    first_line = str(e).strip().splitlines()[0] if str(e).strip() else ""
    return first_line or "The transcript could not be retrieved for this video."


def clean_transcript(segments: "list[dict]") -> str:
    """Convert raw timed caption segments into paragraphs of readable prose."""
    paragraphs: "list[str]" = []
    buffer: "list[str]" = []
    buffer_len = 0
    previous_end = None

    for seg in segments:
        text = html.unescape(seg["text"]).replace("\n", " ").strip()
        if not text:
            continue

        start = seg.get("start", 0.0)
        long_pause = (
            previous_end is not None
            and start - previous_end > PAUSE_THRESHOLD
            and buffer_len > 20
        )
        over_length = buffer_len > MAX_PARAGRAPH_CHARS and _ends_sentence(buffer)

        if long_pause or over_length:
            paragraphs.append(_normalize(" ".join(buffer)))
            buffer = []
            buffer_len = 0

        buffer.append(text)
        buffer_len += len(text) + 1
        previous_end = start + seg.get("duration", 0.0)

    if buffer:
        paragraphs.append(_normalize(" ".join(buffer)))

    return "\n\n".join(p for p in paragraphs if p)


def coverage_percent(segments: "list[dict]", total_duration: "float | None" = None) -> float:
    """Percentage of the video's duration covered by transcript segments.

    Falls back to the end of the last segment as the total when the real
    media duration is unknown (e.g. YouTube captions).
    """
    covered = sum(s.get("duration", 0.0) for s in segments)
    if total_duration is None or total_duration <= 0:
        total_duration = max(
            (s.get("start", 0.0) + s.get("duration", 0.0) for s in segments), default=0.0
        )
    if total_duration <= 0:
        return 0.0
    return min(100.0, covered / total_duration * 100.0)


def _ends_sentence(buffer: "list[str]") -> bool:
    return bool(buffer) and buffer[-1].rstrip().endswith((".", "!", "?"))


def _normalize(text: str) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"\s+([,.!?;:])", r"\1", text)
    text = re.sub(r"([.!?])([A-Za-z])", r"\1 \2", text)
    return text
