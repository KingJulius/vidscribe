import pytest

import vidscribe.cli as cli

SEGMENTS = [{"text": "This is a decently long test transcript.", "start": 0.0, "duration": 2.0}]
URL = "https://youtu.be/dQw4w9WgXcQ"


@pytest.fixture(autouse=True)
def no_save_prompt(monkeypatch):
    monkeypatch.setattr(cli, "prompt_save", lambda: False)


def feed_lines(monkeypatch, lines):
    it = iter(lines)

    def fake_prompt():
        try:
            return next(it)
        except StopIteration:
            raise EOFError

    monkeypatch.setattr(cli, "_prompt_source", fake_prompt)


def test_no_args_still_errors(capsys):
    with pytest.raises(SystemExit) as exc:
        cli.main([])
    assert exc.value.code == 2
    assert "the following arguments are required: source" in capsys.readouterr().err


def test_interactive_with_positional_rejected(capsys):
    with pytest.raises(SystemExit) as exc:
        cli.main(["-i", URL])
    assert exc.value.code == 2
    assert "not allowed" in capsys.readouterr().err


@pytest.mark.parametrize("word", ["exit", "quit", "EXIT", "  Quit  "])
def test_exit_word_leaves_loop_with_zero(monkeypatch, word):
    feed_lines(monkeypatch, [word])
    monkeypatch.setattr(
        cli, "_process_source", lambda *a, **kw: pytest.fail("should not process")
    )
    assert cli.main(["-i"]) == 0


def test_eof_leaves_loop_with_zero(monkeypatch):
    feed_lines(monkeypatch, [])
    assert cli.main(["-i"]) == 0


def test_ctrl_c_at_prompt_exits_zero(monkeypatch):
    def raise_interrupt():
        raise KeyboardInterrupt

    monkeypatch.setattr(cli, "_prompt_source", raise_interrupt)
    assert cli.main(["-i"]) == 0


def test_empty_lines_reprompt(monkeypatch):
    feed_lines(monkeypatch, ["", "   ", "exit"])
    monkeypatch.setattr(
        cli, "_process_source", lambda *a, **kw: pytest.fail("should not process")
    )
    assert cli.main(["-i"]) == 0


def test_url_processed_then_exit(monkeypatch):
    feed_lines(monkeypatch, [URL, "exit"])
    calls = []

    def fake_process(source, model_flag, console, err_console, **kw):
        calls.append(source)
        return 0

    monkeypatch.setattr(cli, "_process_source", fake_process)
    assert cli.main(["-i"]) == 0
    assert calls == [URL]


def test_error_reprompts_and_continues(monkeypatch):
    feed_lines(monkeypatch, ["bad-input", URL, "exit"])
    results = iter([1, 0])
    calls = []

    def fake_process(source, model_flag, console, err_console, **kw):
        calls.append(source)
        return next(results)

    monkeypatch.setattr(cli, "_process_source", fake_process)
    assert cli.main(["-i"]) == 0
    assert calls == ["bad-input", URL]


def test_file_path_routes_to_local_in_loop(tmp_path, monkeypatch):
    video = tmp_path / "clip.mp4"
    video.touch()
    feed_lines(monkeypatch, [str(video), "exit"])
    seen = {}

    def fake_local(path, model_flag, console):
        seen["path"] = path
        return "clip", "Local file", str(video), SEGMENTS, None

    monkeypatch.setattr(cli, "_local_pipeline", fake_local)
    monkeypatch.setattr(
        cli, "_youtube_pipeline", lambda *a: pytest.fail("YouTube pipeline should not run")
    )
    assert cli.main(["-i"]) == 0
    assert seen["path"] == video


def test_model_at_launch_reaches_local_pipeline(tmp_path, monkeypatch):
    video = tmp_path / "clip.mp4"
    video.touch()
    feed_lines(monkeypatch, [str(video), "exit"])
    seen = {}

    def fake_local(path, model_flag, console):
        seen["model"] = model_flag
        return "clip", "Local file", str(video), SEGMENTS, None

    monkeypatch.setattr(cli, "_local_pipeline", fake_local)
    assert cli.main(["-i", "--model", "small"]) == 0
    assert seen["model"] == "small"


def test_no_model_warning_for_url_in_interactive(monkeypatch, capsys):
    feed_lines(monkeypatch, [URL, "exit"])
    monkeypatch.setattr(
        cli, "_youtube_pipeline", lambda source, console: ("T", "C", "u", SEGMENTS, None)
    )
    assert cli.main(["-i", "--model", "tiny"]) == 0
    assert "only applies to local files" not in capsys.readouterr().err


def test_input_dir_resolves_in_loop(tmp_path, monkeypatch):
    (tmp_path / "clip.mp4").touch()
    feed_lines(monkeypatch, ["clip.mp4", "exit"])
    seen = {}

    def fake_local(path, model_flag, console):
        seen["path"] = path
        return "clip", "Local file", str(path), SEGMENTS, None

    monkeypatch.setattr(cli, "_local_pipeline", fake_local)
    monkeypatch.setattr(
        cli, "_youtube_pipeline", lambda *a: pytest.fail("YouTube pipeline should not run")
    )
    assert cli.main(["-i", "--input-dir", str(tmp_path)]) == 0
    assert seen["path"] == tmp_path / "clip.mp4"
