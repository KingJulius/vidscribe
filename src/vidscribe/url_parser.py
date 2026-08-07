"""Extract a YouTube video ID from a user-supplied URL."""

import re
from urllib.parse import parse_qs, urlparse

VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")

YOUTUBE_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"}
SHORT_HOSTS = {"youtu.be", "www.youtu.be"}


class InvalidYouTubeURLError(ValueError):
    """Raised when a video ID cannot be extracted from the given URL."""


def extract_video_id(url: str) -> str:
    """Return the 11-character video ID from a YouTube URL.

    Supports watch, youtu.be, embed, /v/, and /shorts/ URL forms, with or
    without extra query parameters.
    """
    candidate = _find_candidate(url.strip())
    if candidate is None or not VIDEO_ID_RE.match(candidate):
        raise InvalidYouTubeURLError(f"'{url}' is not a valid YouTube URL.")
    return candidate


def _find_candidate(url: str) -> "str | None":
    parsed = urlparse(url)
    if not parsed.netloc and "//" not in url:
        # Tolerate scheme-less input like "youtu.be/ID" or "www.youtube.com/watch?v=ID"
        parsed = urlparse("https://" + url)

    host = parsed.netloc.lower()
    path_segments = [seg for seg in parsed.path.split("/") if seg]

    if host in SHORT_HOSTS:
        return path_segments[0] if path_segments else None

    if host in YOUTUBE_HOSTS:
        if parsed.path == "/watch":
            values = parse_qs(parsed.query).get("v")
            return values[0] if values else None
        if len(path_segments) >= 2 and path_segments[0] in ("embed", "v", "shorts", "live"):
            return path_segments[1]

    return None
