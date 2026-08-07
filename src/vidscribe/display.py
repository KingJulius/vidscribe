"""Terminal rendering of video details and transcript."""

from rich.console import Console
from rich.panel import Panel


def display_video(
    console: Console,
    title: str,
    channel: str,
    url: str,
    transcript: str,
    panel_title: str = "YouTube Transcript",
) -> None:
    header = f"[bold]{title}[/bold]\n[dim]{channel}[/dim]\n[dim]{url}[/dim]"
    console.print(Panel(header, title=panel_title, expand=False))
    console.print()
    console.print(transcript)
    console.print()
