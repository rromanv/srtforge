import unittest

from srtforge.srt import segments_to_srt


class SrtTests(unittest.TestCase):
    def test_segments_to_srt_formats_timestamps(self):
        text = segments_to_srt(
            [{"start": 1.2345, "end": 62.0, "text": "Hello\nworld"}]
        )

        self.assertIn("1\n00:00:01,234 --> 00:01:02,000\nHello\nworld", text)

    def test_empty_text_is_skipped(self):
        self.assertEqual(segments_to_srt([{"text": "  "}]), "")

    def test_reversed_timing_is_normalized(self):
        text = segments_to_srt(
            [{"start": 2.0, "end": 1.0, "text": "Hello"}]
        )

        self.assertIn("00:00:02,000 --> 00:00:02,001", text)

    def test_zero_length_timing_gets_minimum_duration(self):
        text = segments_to_srt(
            [{"start": 1.0, "end": 1.0, "text": "Hello"}]
        )

        self.assertIn("00:00:01,000 --> 00:00:01,001", text)

    def test_negative_timing_is_clamped_to_zero(self):
        text = segments_to_srt(
            [{"start": -1.0, "end": -0.5, "text": "Hello"}]
        )

        self.assertIn("00:00:00,000 --> 00:00:00,001", text)

    def test_non_monotonic_cues_are_moved_forward(self):
        text = segments_to_srt(
            [
                {"start": 1.0, "end": 2.0, "text": "First"},
                {"start": 0.5, "end": 0.8, "text": "Second"},
            ]
        )

        self.assertIn("00:00:02,000 --> 00:00:02,001\nSecond", text)


if __name__ == "__main__":
    unittest.main()
