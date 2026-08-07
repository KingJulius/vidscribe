import shutil
import sys
import types
from pathlib import Path

import pytest

from vidscribe.local_media import (
    LocalTranscriptionError,
    adapt_whisper_segments,
    ensure_ffmpeg,
    load_whisper_model,
    local_metadata,
    transcribe_file,
)
from vidscribe.transcript import clean_transcript


class FakeModel:
    def __init__(self, result=None, error=None):
        self.result = result or {"segments": []}
        self.error = error

    def transcribe(self, path, **kwargs):
        if self.error:
            raise self.error
        return self.result


def test_adapt_segments_computes_duration():
    out = adapt_whisper_segments([{"text": "hi", "start": 1.0, "end": 3.5}])
    assert out == [{"text": "hi", "start": 1.0, "duration": 2.5}]


def test_adapt_segments_preserves_text_and_start():
    out = adapt_whisper_segments([{"text": " Hello there.", "start": 0.0, "end": 2.0}])
    assert out[0]["text"] == " Hello there."
    assert out[0]["start"] == 0.0


def test_adapt_segments_empty_list():
    assert adapt_whisper_segments([]) == []


def test_adapted_segments_flow_through_clean_transcript():
    whisper_segments = [
        {"text": " The quick brown fox.", "start": 0.0, "end": 2.0},
        {"text": " Jumps over the lazy dog.", "start": 2.0, "end": 4.0},
    ]
    result = clean_transcript(adapt_whisper_segments(whisper_segments))
    assert result == "The quick brown fox. Jumps over the lazy dog."


def test_local_metadata_fields(tmp_path):
    video = tmp_path / "My Talk.mp4"
    video.touch()
    meta = local_metadata(video)
    assert meta["title"] == "My Talk"
    assert meta["author_name"] == "Local file"
    assert meta["url"] == str(video.resolve())
    assert Path(meta["url"]).is_absolute()


def test_ensure_ffmpeg_missing_raises(monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda name: None)
    with pytest.raises(LocalTranscriptionError, match="brew install ffmpeg"):
        ensure_ffmpeg()


def test_ensure_ffmpeg_present_ok(monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda name: "/opt/homebrew/bin/ffmpeg")
    ensure_ffmpeg()


def test_load_model_unknown_name_wrapped(monkeypatch):
    fake = types.ModuleType("whisper")
    fake.load_model = lambda name: (_ for _ in ()).throw(
        RuntimeError("Model bogus not found; available models = [tiny, base]")
    )
    monkeypatch.setitem(sys.modules, "whisper", fake)
    with pytest.raises(LocalTranscriptionError, match="available models"):
        load_whisper_model("bogus")


def test_load_model_download_failure_wrapped(monkeypatch):
    fake = types.ModuleType("whisper")
    fake.load_model = lambda name: (_ for _ in ()).throw(ConnectionError("dns fail"))
    monkeypatch.setitem(sys.modules, "whisper", fake)
    with pytest.raises(LocalTranscriptionError, match="network connection"):
        load_whisper_model("base")


def test_transcribe_file_returns_adapted_shape(tmp_path):
    model = FakeModel(result={"segments": [{"text": "hey", "start": 0.0, "end": 1.5}]})
    out = transcribe_file(model, tmp_path / "clip.mp4")
    assert out == [{"text": "hey", "start": 0.0, "duration": 1.5}]


def test_transcribe_file_decode_error_wrapped(tmp_path):
    model = FakeModel(error=RuntimeError("Failed to load audio: garbage"))
    with pytest.raises(LocalTranscriptionError, match="clip.mp4"):
        transcribe_file(model, tmp_path / "clip.mp4")


def test_transcribe_file_other_error_wrapped(tmp_path):
    model = FakeModel(error=ValueError("weird"))
    with pytest.raises(LocalTranscriptionError, match="Transcription failed"):
        transcribe_file(model, tmp_path / "clip.mp4")


def test_media_duration_parses_ffprobe_output(monkeypatch, tmp_path):
    import subprocess
    from vidscribe.local_media import media_duration

    monkeypatch.setattr(shutil, "which", lambda name: "/opt/homebrew/bin/ffprobe")

    class FakeResult:
        stdout = "123.456\n"

    monkeypatch.setattr(subprocess, "run", lambda *a, **kw: FakeResult())
    assert media_duration(tmp_path / "clip.mp4") == 123.456


def test_media_duration_none_without_ffprobe(monkeypatch, tmp_path):
    from vidscribe.local_media import media_duration

    monkeypatch.setattr(shutil, "which", lambda name: None)
    assert media_duration(tmp_path / "clip.mp4") is None


def test_media_duration_none_on_garbage_output(monkeypatch, tmp_path):
    import subprocess
    from vidscribe.local_media import media_duration

    monkeypatch.setattr(shutil, "which", lambda name: "/opt/homebrew/bin/ffprobe")

    class FakeResult:
        stdout = "N/A\n"

    monkeypatch.setattr(subprocess, "run", lambda *a, **kw: FakeResult())
    assert media_duration(tmp_path / "clip.mp4") is None
