import pytest

from vidscribe.url_parser import InvalidYouTubeURLError, extract_video_id

VID = "dQw4w9WgXcQ"


@pytest.mark.parametrize(
    "url",
    [
        f"https://www.youtube.com/watch?v={VID}",
        f"https://youtube.com/watch?v={VID}",
        f"https://m.youtube.com/watch?v={VID}",
        f"https://www.youtube.com/watch?v={VID}&t=30s",
        f"https://www.youtube.com/watch?v={VID}&list=PL123&index=2",
        f"https://youtu.be/{VID}",
        f"https://youtu.be/{VID}?t=30s",
        f"https://www.youtube.com/embed/{VID}",
        f"https://www.youtube.com/embed/{VID}?autoplay=1",
        f"https://www.youtube.com/v/{VID}",
        f"https://www.youtube.com/shorts/{VID}",
        f"https://www.youtube.com/live/{VID}",
        f"www.youtube.com/watch?v={VID}",
        f"youtu.be/{VID}",
        f"  https://www.youtube.com/watch?v={VID}  ",
    ],
)
def test_valid_urls(url):
    assert extract_video_id(url) == VID


@pytest.mark.parametrize(
    "url",
    [
        "https://example.com/not-youtube",
        "https://vimeo.com/12345",
        "https://www.youtube.com/watch",
        "https://www.youtube.com/watch?v=",
        "https://www.youtube.com/watch?v=short",
        "https://www.youtube.com/embed/",
        "https://youtu.be/",
        "not a url at all",
        "",
        f"https://www.youtube.com/watch?v={VID}TOOLONG",
    ],
)
def test_invalid_urls(url):
    with pytest.raises(InvalidYouTubeURLError):
        extract_video_id(url)
