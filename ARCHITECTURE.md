# Architecture

`vidscribe` is a pipeline in a `src/` layout package
(`src/vidscribe/`), one module per stage, orchestrated by `cli.py`.
There are two input sources — YouTube URLs and local media files — that
converge on a shared cleaning/display/save tail.

## Pipeline

```mermaid
flowchart TD
    A[CLI argument] --> R{"_process_source\nPath(source).is_file()?"}
    B["Interactive loop (-i)"] -->|one entry per iteration| R
    R -->|no: YouTube URL| C[url_parser.extract_video_id]
    C -->|11-char video ID| D[metadata.fetch_metadata\noEmbed: title + channel]
    D --> E[transcript.fetch_raw_transcript\nyoutube-transcript-api]
    R -->|yes: local file| L1[local_media.ensure_ffmpeg\nfail fast + brew hint]
    L1 --> L2["local_media.load_whisper_model\nlazy import whisper/torch"]
    L2 --> L3[local_media.transcribe_file\nWhisper on-device]
    L3 --> L4["adapt_whisper_segments\n{text,start,end} → {text,start,duration}"]
    E -->|timed caption segments| F[transcript.clean_transcript\nparagraph grouping]
    L4 --> F
    F --> G[display.display_video\nrich panel + body]
    G --> H{Save prompt y/N}
    H -->|y| I[save.write_markdown\ntranscripts/Title.md]
    H -->|n| J([done])
    I --> J
    B -.->|re-prompt after each entry or error| B
```

## YouTube branch

1. **`url_parser.extract_video_id`** — the single validation gate. Parses all
   common YouTube URL forms (`watch?v=`, `youtu.be/`, `/embed/`, `/shorts/`,
   `/live/`) with `urllib` and validates the 11-character video ID against
   `^[A-Za-z0-9_-]{11}$`. Everything downstream uses a canonical
   `https://www.youtube.com/watch?v=<id>` URL rebuilt from that ID.

2. **`metadata.fetch_metadata`** — title and channel name via YouTube's keyless
   oEmbed endpoint. Called *before* the transcript fetch because its 400/404
   response is the fastest "video doesn't exist" signal.

3. **`transcript.fetch_raw_transcript`** — timed caption segments
   (`{text, start, duration}`) via `youtube-transcript-api`.

## Local file branch (Whisper)

`local_media` slots in as an alternative front half of the pipeline,
converging on the same segment shape:

- **`ensure_ffmpeg`** gates first (Whisper shells out to the ffmpeg binary),
  so a missing ffmpeg fails fast with a `brew install ffmpeg` hint before any
  model download.
- **`load_whisper_model`** lazy-imports whisper *inside the function* so
  YouTube-URL runs never pay the multi-second torch import — URL-mode startup
  stays ~0.1s. Default model `base`; `--model` overrides (free-form, so
  unknown names surface Whisper's own error listing valid models). First use
  downloads the model to `~/.cache/whisper`.
- **`transcribe_file` + `adapt_whisper_segments`** — runs Whisper, then
  converts its `{text, start, end}` segments to the pipeline's
  `{text, start, duration}` shape. That conversion is the entire integration
  surface with the cleaner.
- **Metadata is synthesized** — title = filename stem, channel = "Local
  file", url = absolute path — so display and markdown save work unchanged;
  the panel title switches to "Local Transcript".

## Shared tail

- **`transcript.clean_transcript`** — groups segments into readable
  paragraphs: a new paragraph starts on a silence gap longer than
  `PAUSE_THRESHOLD` (2.0s) or when a paragraph exceeds `MAX_PARAGRAPH_CHARS`
  (500) and ends at a sentence boundary. HTML entities are unescaped and
  punctuation spacing normalized.
- **`display.display_video`** — rich panel header plus auto-wrapped body.
- **`transcript.coverage_percent`** — percentage of the video's duration
  covered by transcript segments, printed after every transcript and
  embedded in the saved markdown. Local files use the exact media duration
  (`local_media.media_duration`, via ffprobe); YouTube has no duration from
  oEmbed, so coverage is measured against the last caption's end.
- **`save.write_markdown`** — after a y/N prompt, writes a markdown file named
  after the sanitized title into a gitignored `transcripts/` subdirectory,
  appending a ` (2)` suffix on collision — it never overwrites.

## Entry modes

```mermaid
flowchart LR
    M[main] --> N{-i flag?}
    N -->|no| O["_process_source(argument)\nexit 0 / 1 / 130 on Ctrl-C"]
    N -->|yes| P["run_interactive loop\nalways exits 0"]
    P --> Q[_prompt_source]
    Q -->|URL or file path| O2[_process_source]
    O2 --> Q
    Q -->|exit / quit / Ctrl-D / Ctrl-C| S([leave loop])
```

Single-shot mode and the interactive loop share the same
`_process_source()` routing and pipeline, so error messages and behavior are
identical. The loop re-prompts after every entry *and* after errors, and
always exits 0; single-shot returns 1 on failure and 130 on Ctrl-C.
`--model` given at launch applies to any local files entered during an
interactive session; with a single-shot URL it warns and is ignored.

## Error contract

Each fetch module wraps its failures into one typed exception —
`InvalidYouTubeURLError`, `MetadataFetchError`, `TranscriptUnavailableError`,
`LocalTranscriptionError` — and `cli.py` is the only catch site, printing a
one-line stderr message and returning a non-zero exit code. A raw traceback
never reaches the user; a broad `except Exception` in `_process_source` is
the safety net.

## Testing

Unit tests are network-free and never import torch/whisper — a fake whisper
module is injected via `sys.modules`, and pipeline functions are monkeypatched
at the `cli` module level for routing/interactive tests.
