import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from srtforge.srt import SubtitlePublicationError, publish_srt


class SrtTests(unittest.TestCase):
    def _publish_text(self, cues):
        with tempfile.TemporaryDirectory() as tmp:
            destination = Path(tmp) / "captions.srt"
            publish_srt(cues, destination)
            return destination.read_text(encoding="utf-8")

    def test_publishes_completed_cues_without_mutating_them(self):
        cues = [{"start": 1.2345, "end": 62.0, "text": "Hello\nworld"}]

        with tempfile.TemporaryDirectory() as tmp:
            destination = Path(tmp) / "captions.srt"

            result = publish_srt(cues, destination)

            self.assertEqual(result, destination)
            self.assertEqual(
                destination.read_text(encoding="utf-8"),
                "1\n00:00:01,234 --> 00:01:02,000\nHello\nworld\n",
            )
        self.assertEqual(
            cues,
            [{"start": 1.2345, "end": 62.0, "text": "Hello\nworld"}],
        )

    def test_refuses_to_replace_an_existing_destination_by_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            destination = Path(tmp) / "captions.srt"
            destination.write_text("previous subtitles", encoding="utf-8")

            with self.assertRaisesRegex(
                SubtitlePublicationError,
                "already exists",
            ):
                publish_srt(
                    [{"start": 0.0, "end": 1.0, "text": "New subtitles"}],
                    destination,
                )

            self.assertEqual(
                destination.read_text(encoding="utf-8"),
                "previous subtitles",
            )

    def test_replaces_an_existing_destination_when_requested(self):
        with tempfile.TemporaryDirectory() as tmp:
            destination = Path(tmp) / "captions.srt"
            destination.write_text("previous subtitles", encoding="utf-8")

            publish_srt(
                [{"start": 0.0, "end": 1.0, "text": "New subtitles"}],
                destination,
                replace_existing=True,
            )

            self.assertIn(
                "New subtitles",
                destination.read_text(encoding="utf-8"),
            )

    def test_failed_replacement_preserves_destination_and_cleans_up(self):
        with tempfile.TemporaryDirectory() as tmp:
            destination = Path(tmp) / "captions.srt"
            destination.write_text("previous subtitles", encoding="utf-8")

            with (
                patch("pathlib.Path.replace", side_effect=OSError("disk failed")),
                self.assertRaisesRegex(SubtitlePublicationError, "disk failed"),
            ):
                publish_srt(
                    [{"start": 0.0, "end": 1.0, "text": "New subtitles"}],
                    destination,
                    replace_existing=True,
                )

            self.assertEqual(
                destination.read_text(encoding="utf-8"),
                "previous subtitles",
            )
            self.assertEqual(list(destination.parent.glob(".captions.*")), [])

    def test_destination_created_after_early_check_is_not_replaced(self):
        with tempfile.TemporaryDirectory() as tmp:
            destination = Path(tmp) / "captions.srt"
            destination.write_text("concurrent subtitles", encoding="utf-8")
            path_exists = Path.exists

            def hide_destination(path):
                return False if path == destination else path_exists(path)

            with (
                patch(
                    "pathlib.Path.exists",
                    autospec=True,
                    side_effect=hide_destination,
                ),
                self.assertRaisesRegex(SubtitlePublicationError, "already exists"),
            ):
                publish_srt(
                    [{"start": 0.0, "end": 1.0, "text": "New subtitles"}],
                    destination,
                )

            self.assertEqual(
                destination.read_text(encoding="utf-8"),
                "concurrent subtitles",
            )
            self.assertEqual(list(destination.parent.glob(".captions.*")), [])

    def test_rejects_a_non_srt_destination(self):
        with tempfile.TemporaryDirectory() as tmp:
            destination = Path(tmp) / "captions.txt"

            with self.assertRaisesRegex(SubtitlePublicationError, "end in .srt"):
                publish_srt([], destination)

            self.assertFalse(destination.exists())

    def test_rejects_a_missing_parent_without_creating_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            destination = Path(tmp) / "missing" / "captions.srt"

            with self.assertRaisesRegex(
                SubtitlePublicationError,
                "parent directory does not exist",
            ):
                publish_srt([], destination)

            self.assertFalse(destination.parent.exists())

    def test_rendering_failure_removes_temporary_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            destination = Path(tmp) / "captions.srt"

            with self.assertRaisesRegex(
                SubtitlePublicationError,
                "could not convert string to float",
            ):
                publish_srt(
                    [{"start": "invalid", "end": 1.0, "text": "Hello"}],
                    destination,
                )

            self.assertFalse(destination.exists())
            self.assertEqual(list(destination.parent.glob(".captions.*")), [])

    def test_interruption_removes_temporary_file(self):
        def interrupted_cues():
            raise KeyboardInterrupt
            yield

        with tempfile.TemporaryDirectory() as tmp:
            destination = Path(tmp) / "captions.srt"

            with self.assertRaises(KeyboardInterrupt):
                publish_srt(interrupted_cues(), destination)

            self.assertFalse(destination.exists())
            self.assertEqual(list(destination.parent.glob(".captions.*")), [])

    def test_publication_formats_timestamps(self):
        text = self._publish_text(
            [{"start": 1.2345, "end": 62.0, "text": "Hello\nworld"}]
        )

        self.assertIn("1\n00:00:01,234 --> 00:01:02,000\nHello\nworld", text)

    def test_empty_cues_publish_an_empty_document(self):
        self.assertEqual(self._publish_text([{"text": "  "}]), "")

    def test_reversed_timing_is_normalized(self):
        text = self._publish_text(
            [{"start": 2.0, "end": 1.0, "text": "Hello"}]
        )

        self.assertIn("00:00:02,000 --> 00:00:02,001", text)

    def test_zero_length_timing_gets_minimum_duration(self):
        text = self._publish_text(
            [{"start": 1.0, "end": 1.0, "text": "Hello"}]
        )

        self.assertIn("00:00:01,000 --> 00:00:01,001", text)

    def test_negative_timing_is_clamped_to_zero(self):
        text = self._publish_text(
            [{"start": -1.0, "end": -0.5, "text": "Hello"}]
        )

        self.assertIn("00:00:00,000 --> 00:00:00,001", text)

    def test_non_monotonic_cues_are_moved_forward(self):
        text = self._publish_text(
            [
                {"start": 1.0, "end": 2.0, "text": "First"},
                {"start": 0.5, "end": 0.8, "text": "Second"},
            ]
        )

        self.assertIn("00:00:02,000 --> 00:00:02,001\nSecond", text)


if __name__ == "__main__":
    unittest.main()
