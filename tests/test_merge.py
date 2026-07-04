import unittest
from pathlib import Path
from unittest.mock import patch

from srtforge.merge import _escape_sub_path, burn_subtitles


class MergeTests(unittest.TestCase):
    def test_subtitle_path_is_escaped_for_filtergraph(self):
        self.assertEqual(
            _escape_sub_path(Path("John's clip, [final].srt")),
            r"John\'s clip\, \[final\].srt",
        )

    def test_missing_video_is_reported_before_ffmpeg_probe(self):
        with patch("srtforge.merge._resolve_ffmpeg_with_subtitles") as resolve:
            with self.assertRaisesRegex(FileNotFoundError, "Video not found"):
                burn_subtitles(
                    Path("missing.mp4"),
                    Path(__file__),
                    Path("out.mp4"),
                )

        resolve.assert_not_called()

    def test_missing_subtitles_are_reported_before_ffmpeg_probe(self):
        with patch("srtforge.merge._resolve_ffmpeg_with_subtitles") as resolve:
            with self.assertRaisesRegex(FileNotFoundError, "Subtitle file not found"):
                burn_subtitles(
                    Path(__file__),
                    Path("missing.srt"),
                    Path("out.mp4"),
                )

        resolve.assert_not_called()


if __name__ == "__main__":
    unittest.main()
