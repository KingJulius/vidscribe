"""Save-prompt interaction and markdown file writing."""

import re
from pathlib import Path

ILLEGAL_CHARS = re.compile(r'[\\/:*?"<>|]')
MAX_FILENAME_LEN = 150


def prompt_save() -> bool:
    """Ask whether to save the transcript; default is No."""
    try:
        answer = input("Save transcript as markdown file? [y/N]: ")
    except (EOFError, KeyboardInterrupt):
        print()
        return False
    return answer.strip().lower() in ("y", "yes")


def sanitize_filename(title: str) -> str:
    stem = ILLEGAL_CHARS.sub("", title)
    stem = re.sub(r"\s+", " ", stem).strip().strip(".")
    stem = stem[:MAX_FILENAME_LEN].rstrip(" .")
    return stem or "transcript"


def write_markdown(
    title: str,
    channel: str,
    url: str,
    transcript: str,
    coverage: "float | None" = None,
    output_dir: "Path | None" = None,
) -> Path:
    """Write the transcript as a markdown file; returns the path written.

    Defaults to a 'transcripts' subdirectory of the current directory,
    created on first use.
    """
    output_dir = output_dir or (Path.cwd() / "transcripts")
    output_dir.mkdir(parents=True, exist_ok=True)
    stem = sanitize_filename(title)
    path = output_dir / f"{stem}.md"
    counter = 2
    while path.exists():
        path = output_dir / f"{stem} ({counter}).md"
        counter += 1

    coverage_line = (
        f"**Coverage:** {coverage:.1f}% of the video\n" if coverage is not None else ""
    )
    content = (
        f"# {title}\n\n"
        f"**Channel:** {channel}\n"
        f"**URL:** {url}\n"
        f"{coverage_line}\n"
        f"---\n\n"
        f"{transcript}\n"
    )
    path.write_text(content, encoding="utf-8")
    return path
