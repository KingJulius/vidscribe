"""Fetch video title and channel name via YouTube's public oEmbed endpoint."""

import requests

OEMBED_URL = "https://www.youtube.com/oembed"


class MetadataFetchError(Exception):
    """Raised when video metadata cannot be retrieved via oEmbed."""


def fetch_metadata(video_url: str) -> dict:
    """Return {'title': ..., 'author_name': ...} for the given video URL."""
    try:
        response = requests.get(
            OEMBED_URL, params={"url": video_url, "format": "json"}, timeout=10
        )
    except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
        raise MetadataFetchError("Network error while fetching video metadata.") from e

    # oEmbed answers 400 for malformed/nonexistent IDs and 404 for missing videos.
    if response.status_code in (400, 404):
        raise MetadataFetchError(
            "Video not found (it may be private, deleted, or the URL is incorrect)."
        )
    if response.status_code != 200:
        raise MetadataFetchError(
            f"YouTube metadata request failed (status {response.status_code})."
        )

    data = response.json()
    return {
        "title": data.get("title", "Unknown"),
        "author_name": data.get("author_name", "Unknown"),
    }
