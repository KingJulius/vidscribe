from vidscribe.save import sanitize_filename, write_markdown


def test_sanitize_strips_illegal_chars():
    assert sanitize_filename('What: Is "Life"? / A Talk') == "What Is Life A Talk"


def test_sanitize_collapses_whitespace():
    assert sanitize_filename("too   many    spaces") == "too many spaces"


def test_sanitize_empty_falls_back():
    assert sanitize_filename("???///") == "transcript"


def test_sanitize_trims_length():
    assert len(sanitize_filename("x" * 500)) <= 150


def test_write_markdown_contents(tmp_path):
    path = write_markdown(
        "My Video", "My Channel", "https://youtu.be/x", "Body text.", output_dir=tmp_path
    )
    content = path.read_text(encoding="utf-8")
    assert path.name == "My Video.md"
    assert "# My Video" in content
    assert "**Channel:** My Channel" in content
    assert "**URL:** https://youtu.be/x" in content
    assert "Body text." in content


def test_write_markdown_includes_coverage(tmp_path):
    path = write_markdown("V", "C", "u", "body", coverage=97.25, output_dir=tmp_path)
    assert "**Coverage:** 97.2% of the video" in path.read_text(encoding="utf-8")


def test_write_markdown_omits_coverage_when_none(tmp_path):
    path = write_markdown("V", "C", "u", "body", output_dir=tmp_path)
    assert "Coverage" not in path.read_text(encoding="utf-8")


def test_write_markdown_defaults_to_transcripts_subdir(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    path = write_markdown("My Video", "My Channel", "u", "body")
    assert path == tmp_path / "transcripts" / "My Video.md"
    assert path.is_file()


def test_write_markdown_collision_suffix(tmp_path):
    p1 = write_markdown("Same Title", "C", "u", "t", output_dir=tmp_path)
    p2 = write_markdown("Same Title", "C", "u", "t", output_dir=tmp_path)
    p3 = write_markdown("Same Title", "C", "u", "t", output_dir=tmp_path)
    assert p1.name == "Same Title.md"
    assert p2.name == "Same Title (2).md"
    assert p3.name == "Same Title (3).md"
