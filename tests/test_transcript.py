from vidscribe.transcript import clean_transcript


def seg(text, start, duration=1.0):
    return {"text": text, "start": start, "duration": duration}


def test_html_entities_unescaped():
    result = clean_transcript([seg("Tom &amp; Jerry&#39;s show", 0.0)])
    assert result == "Tom & Jerry's show"


def test_embedded_newlines_joined():
    result = clean_transcript([seg("hello\nworld", 0.0)])
    assert result == "hello world"


def test_segments_joined_with_spaces():
    result = clean_transcript([seg("Hey there.", 0.0), seg("How are you?", 1.0)])
    assert result == "Hey there. How are you?"


def test_long_pause_creates_paragraph_break():
    segments = [
        seg("This is the first paragraph of the talk.", 0.0, 2.0),
        # 5-second gap after previous segment ends at 2.0
        seg("This is the second paragraph.", 7.0, 2.0),
    ]
    result = clean_transcript(segments)
    assert result.count("\n\n") == 1
    first, second = result.split("\n\n")
    assert first == "This is the first paragraph of the talk."
    assert second == "This is the second paragraph."


def test_short_buffer_not_split_on_pause():
    segments = [seg("Hi.", 0.0, 1.0), seg("Welcome back.", 10.0, 1.0)]
    result = clean_transcript(segments)
    assert "\n\n" not in result


def test_long_paragraph_split_at_sentence_boundary():
    sentence = "This sentence pads out the paragraph nicely."
    segments = [seg(sentence, i * 1.0) for i in range(20)]
    result = clean_transcript(segments)
    paragraphs = result.split("\n\n")
    assert len(paragraphs) > 1
    assert all(p.endswith(".") for p in paragraphs)


def test_whitespace_normalized():
    result = clean_transcript([seg("hello   there ,  friend .", 0.0)])
    assert result == "hello there, friend."


def test_empty_segments_skipped():
    result = clean_transcript([seg("  ", 0.0), seg("real text", 1.0)])
    assert result == "real text"


def test_empty_input():
    assert clean_transcript([]) == ""


def test_coverage_with_known_total():
    segments = [seg("a", 0.0, 10.0), seg("b", 10.0, 20.0)]
    assert clean_transcript is not None  # imported module sanity
    from vidscribe.transcript import coverage_percent

    assert coverage_percent(segments, total_duration=60.0) == 50.0


def test_coverage_falls_back_to_last_segment_end():
    from vidscribe.transcript import coverage_percent

    segments = [seg("a", 0.0, 10.0), seg("b", 20.0, 20.0)]  # ends at 40, covered 30
    assert coverage_percent(segments) == 75.0


def test_coverage_capped_at_100():
    from vidscribe.transcript import coverage_percent

    segments = [seg("a", 0.0, 50.0), seg("b", 10.0, 50.0)]  # overlapping
    assert coverage_percent(segments, total_duration=60.0) == 100.0


def test_coverage_empty_segments():
    from vidscribe.transcript import coverage_percent

    assert coverage_percent([]) == 0.0
    assert coverage_percent([], total_duration=10.0) == 0.0
