import pytest

import vidscribe.cli as cli

SEGMENTS = [{"text": "This is a decently long test transcript.", "start": 0.0, "duration": 2.0}]


@pytest.fixture(autouse=True)
def no_save_prompt(monkeypatch):
    monkeypatch.setattr(cli, "prompt_save", lambda: False)


def test_existing_file_routes_to_local_mode(tmp_path, monkeypatch):
    video = tmp_path / "clip.mp4"
    video.touch()
    calls = {}

    def fake_local(path, model_flag, console):
        calls["local"] = (path, model_flag)
        return "clip", "Local file", str(path), SEGMENTS, None

    monkeypatch.setattr(cli, "_local_pipeline", fake_local)
    monkeypatch.setattr(
        cli, "_youtube_pipeline", lambda *a: pytest.fail("YouTube pipeline should not run")
    )
    assert cli.main([str(video)]) == 0
    assert calls["local"][1] is None  # default model flag


def test_non_file_arg_routes_to_youtube(monkeypatch):
    calls = {}

    def fake_yt(source, console):
        calls["yt"] = source
        return "Title", "Channel", "https://www.youtube.com/watch?v=x", SEGMENTS, None

    monkeypatch.setattr(cli, "_youtube_pipeline", fake_yt)
    monkeypatch.setattr(
        cli, "_local_pipeline", lambda *a: pytest.fail("Local pipeline should not run")
    )
    assert cli.main(["https://youtu.be/dQw4w9WgXcQ"]) == 0
    assert calls["yt"] == "https://youtu.be/dQw4w9WgXcQ"


def test_invalid_arg_message_mentions_url_and_file(capsys):
    assert cli.main(["definitely-not-a-thing"]) == 1
    err = capsys.readouterr().err
    assert "YouTube URL" in err
    assert "file" in err


def test_model_flag_with_url_warns_and_ignores(monkeypatch, capsys):
    monkeypatch.setattr(
        cli, "_youtube_pipeline", lambda source, console: ("T", "C", "u", SEGMENTS, None)
    )
    assert cli.main(["--model", "tiny", "https://youtu.be/dQw4w9WgXcQ"]) == 0
    assert "only applies to local files" in capsys.readouterr().err


def test_model_flag_passed_to_local_pipeline(tmp_path, monkeypatch):
    video = tmp_path / "clip.mp4"
    video.touch()
    seen = {}

    def fake_local(path, model_flag, console):
        seen["model"] = model_flag
        return "clip", "Local file", str(path), SEGMENTS, None

    monkeypatch.setattr(cli, "_local_pipeline", fake_local)
    assert cli.main(["--model", "small", str(video)]) == 0
    assert seen["model"] == "small"


def test_local_panel_title_used(tmp_path, monkeypatch):
    video = tmp_path / "clip.mp4"
    video.touch()
    monkeypatch.setattr(
        cli, "_local_pipeline", lambda path, flag, console: ("clip", "Local file", "p", SEGMENTS, None)
    )
    seen = {}

    def fake_display(console, title, channel, url, transcript, panel_title=""):
        seen["panel"] = panel_title

    monkeypatch.setattr(cli, "display_video", fake_display)
    assert cli.main([str(video)]) == 0
    assert seen["panel"] == "Local Transcript"


def test_input_dir_resolves_bare_filename(tmp_path, monkeypatch):
    (tmp_path / "clip.mp4").touch()
    seen = {}

    def fake_local(path, model_flag, console):
        seen["path"] = path
        return "clip", "Local file", str(path), SEGMENTS, None

    monkeypatch.setattr(cli, "_local_pipeline", fake_local)
    monkeypatch.setattr(
        cli, "_youtube_pipeline", lambda *a: pytest.fail("YouTube pipeline should not run")
    )
    assert cli.main(["--input-dir", str(tmp_path), "clip.mp4"]) == 0
    assert seen["path"] == tmp_path / "clip.mp4"


def test_input_dir_missing_directory_rejected(tmp_path, capsys):
    with pytest.raises(SystemExit) as exc:
        cli.main(["--input-dir", str(tmp_path / "nope"), "clip.mp4"])
    assert exc.value.code == 2
    assert "not an existing directory" in capsys.readouterr().err


def test_output_dir_passed_to_write_markdown(tmp_path, monkeypatch):
    video = tmp_path / "clip.mp4"
    video.touch()
    out = tmp_path / "out"
    monkeypatch.setattr(
        cli,
        "_local_pipeline",
        lambda path, flag, console: ("clip", "Local file", str(video), SEGMENTS, None),
    )
    monkeypatch.setattr(cli, "prompt_save", lambda: True)
    seen = {}

    def fake_write(title, channel, url, transcript, coverage=None, output_dir=None):
        seen["output_dir"] = output_dir
        return out / "clip.md"

    monkeypatch.setattr(cli, "write_markdown", fake_write)
    assert cli.main(["--output-dir", str(out), str(video)]) == 0
    assert seen["output_dir"] == out


def test_absolute_path_wins_over_input_dir(tmp_path, monkeypatch):
    real = tmp_path / "real"
    real.mkdir()
    video = real / "clip.mp4"
    video.touch()
    base = tmp_path / "base"
    base.mkdir()
    (base / "clip.mp4").touch()
    seen = {}

    def fake_local(path, model_flag, console):
        seen["path"] = path
        return "clip", "Local file", str(path), SEGMENTS, None

    monkeypatch.setattr(cli, "_local_pipeline", fake_local)
    assert cli.main(["--input-dir", str(base), str(video)]) == 0
    assert seen["path"] == video
