"""CLI entry point: parse args, orchestrate fetch/clean/display/save."""

import argparse
import sys
from pathlib import Path

from rich.console import Console

from vidscribe.display import display_video
from vidscribe.local_media import (
    DEFAULT_MODEL,
    LocalTranscriptionError,
    ensure_ffmpeg,
    load_whisper_model,
    local_metadata,
    media_duration,
    transcribe_file,
)
from vidscribe.metadata import MetadataFetchError, fetch_metadata
from vidscribe.save import prompt_save, write_markdown
from vidscribe.transcript import (
    TranscriptUnavailableError,
    clean_transcript,
    coverage_percent,
    fetch_raw_transcript,
)
from vidscribe.url_parser import InvalidYouTubeURLError, extract_video_id

PROMPT = "Enter a YouTube URL or file path (or 'exit' to quit): "
EXIT_WORDS = ("exit", "quit")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="vidscribe",
        description="Fetch, clean, and display the transcript of a YouTube video "
        "or a local video/audio file.",
    )
    parser.add_argument(
        "source",
        nargs="?",
        default=None,
        help="YouTube video URL or path to a local video/audio file",
    )
    parser.add_argument(
        "-i",
        "--interactive",
        action="store_true",
        help="start an interactive session that prompts for URLs or file paths repeatedly",
    )
    parser.add_argument(
        "--model",
        default=None,
        metavar="NAME",
        help="Whisper model for local files: tiny, base, small, medium, large, turbo "
        f"(default: {DEFAULT_MODEL})",
    )
    parser.add_argument(
        "--input-dir",
        default=None,
        metavar="DIR",
        help="base directory for resolving local file names (lets you type just "
        "'clip.mp4' as the source or at the interactive prompt)",
    )
    parser.add_argument(
        "--output-dir",
        default=None,
        metavar="DIR",
        help="directory to save markdown transcripts into (default: ./transcripts, "
        "created on first save)",
    )
    return parser


def _youtube_pipeline(
    source: str, console: Console
) -> "tuple[str, str, str, list[dict], float | None]":
    try:
        video_id = extract_video_id(source)
    except InvalidYouTubeURLError:
        raise InvalidYouTubeURLError(
            f"'{source}' is not a valid YouTube URL or a path to an existing file."
        ) from None
    canonical_url = f"https://www.youtube.com/watch?v={video_id}"
    with console.status("Fetching video details..."):
        meta = fetch_metadata(canonical_url)
    with console.status("Fetching transcript..."):
        segments = fetch_raw_transcript(video_id)
    # oEmbed doesn't expose duration; coverage falls back to the last caption's end.
    return meta["title"], meta["author_name"], canonical_url, segments, None


def _local_pipeline(
    path: Path, model_flag: "str | None", console: Console
) -> "tuple[str, str, str, list[dict], float | None]":
    model_name = model_flag or DEFAULT_MODEL
    ensure_ffmpeg()
    meta = local_metadata(path)
    with console.status(
        f"Loading Whisper '{model_name}' model (first use downloads it to ~/.cache/whisper)..."
    ):
        model = load_whisper_model(model_name)
    with console.status(f"Transcribing '{path.name}' — this can take a while..."):
        segments = transcribe_file(model, path)
    return meta["title"], meta["author_name"], meta["url"], segments, media_duration(path)


def _process_source(
    source: str,
    model_flag: "str | None",
    console: Console,
    err_console: Console,
    *,
    warn_model_with_url: bool = True,
    input_dir: "Path | None" = None,
    output_dir: "Path | None" = None,
) -> int:
    """Run the full fetch/clean/display/save pipeline for one source.

    Prints its own errors and returns an exit code. KeyboardInterrupt
    propagates so single-shot and interactive mode can treat it differently.
    """
    try:
        source_path = Path(source).expanduser()
        if not source_path.is_file() and input_dir is not None:
            candidate = input_dir / source
            if candidate.is_file():
                source_path = candidate
        is_local = source_path.is_file()
        if is_local:
            title, channel, url, segments, total_duration = _local_pipeline(
                source_path, model_flag, console
            )
        else:
            if model_flag is not None and warn_model_with_url:
                err_console.print(
                    "[yellow]Warning:[/yellow] --model only applies to local files; ignoring."
                )
            title, channel, url, segments, total_duration = _youtube_pipeline(source, console)

        transcript = clean_transcript(segments)
        if not transcript:
            err_console.print("[bold red]Error:[/bold red] The transcript is empty.")
            return 1

        coverage = coverage_percent(segments, total_duration)
        panel_title = "Local Transcript" if is_local else "YouTube Transcript"
        display_video(console, title, channel, url, transcript, panel_title=panel_title)
        console.print(f"[dim]Transcript covers {coverage:.1f}% of the video.[/dim]")

        if prompt_save():
            try:
                path = write_markdown(
                    title, channel, url, transcript, coverage, output_dir=output_dir
                )
            except OSError as e:
                err_console.print(f"[bold red]Error:[/bold red] Could not save file: {e}")
                return 1
            console.print(f"[green]Saved:[/green] {path}")

        return 0

    except (
        InvalidYouTubeURLError,
        MetadataFetchError,
        TranscriptUnavailableError,
        LocalTranscriptionError,
    ) as e:
        err_console.print(f"[bold red]Error:[/bold red] {e}")
        return 1
    except KeyboardInterrupt:
        raise
    except Exception as e:  # noqa: BLE001 - never show a raw traceback to the user
        err_console.print(f"[bold red]An unexpected error occurred:[/bold red] {e}")
        return 1


def _prompt_source() -> str:
    """Read one line from the user (separate function so tests can monkeypatch it)."""
    return input(PROMPT)


def run_interactive(
    model_flag: "str | None",
    console: Console,
    err_console: Console,
    input_dir: "Path | None" = None,
    output_dir: "Path | None" = None,
) -> int:
    console.print("[bold]Interactive mode[/bold] — type 'exit' or press Ctrl-D to quit.")
    while True:
        try:
            line = _prompt_source()
        except EOFError:
            console.print()
            return 0
        line = line.strip()
        if not line:
            continue
        if line.lower() in EXIT_WORDS:
            return 0
        _process_source(
            line,
            model_flag,
            console,
            err_console,
            warn_model_with_url=False,
            input_dir=input_dir,
            output_dir=output_dir,
        )


def main(argv: "list[str] | None" = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.interactive and args.source is not None:
        parser.error("argument -i/--interactive: not allowed with a source argument")
    if not args.interactive and args.source is None:
        parser.error("the following arguments are required: source")

    input_dir = Path(args.input_dir).expanduser() if args.input_dir else None
    if input_dir is not None and not input_dir.is_dir():
        parser.error(f"--input-dir: '{args.input_dir}' is not an existing directory")
    output_dir = Path(args.output_dir).expanduser() if args.output_dir else None

    console = Console()
    err_console = Console(stderr=True)

    if args.interactive:
        try:
            return run_interactive(args.model, console, err_console, input_dir, output_dir)
        except KeyboardInterrupt:
            console.print()
            return 0

    try:
        return _process_source(
            args.source,
            args.model,
            console,
            err_console,
            input_dir=input_dir,
            output_dir=output_dir,
        )
    except KeyboardInterrupt:
        err_console.print("\nCancelled.")
        return 130


if __name__ == "__main__":
    sys.exit(main())
