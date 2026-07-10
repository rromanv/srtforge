import unittest

from srtforge.segment import Opts, fit_cues, resegment, wrap_lines


class SegmentTests(unittest.TestCase):
    def test_wrap_lines_balances_two_lines(self):
        wrapped = wrap_lines("one two three four five six", max_cpl=16, max_lines=2)
        self.assertEqual(wrapped, "one two three\nfour five six")

    def test_resegment_uses_word_timestamps(self):
        segments = [
            {
                "start": 0.0,
                "end": 2.0,
                "text": "Hello world. Goodbye now.",
                "words": [
                    {"word": "Hello", "start": 0.0, "end": 0.3},
                    {"word": "world.", "start": 0.3, "end": 0.7},
                    {"word": "Goodbye", "start": 1.0, "end": 1.4},
                    {"word": "now.", "start": 1.4, "end": 1.8},
                ],
            }
        ]

        cues = resegment(segments, Opts(max_cpl=20, max_lines=1))

        self.assertEqual([cue["text"] for cue in cues], ["Hello world.", "Goodbye now."])
        self.assertLessEqual(cues[0]["end"], cues[1]["start"])

    def test_resegment_replans_a_clause_tail_to_preserve_cue_fit(self):
        segments = [
            {
                "start": 0.0,
                "end": 1.0,
                "text": "a, bbbb cccccc",
                "words": [
                    {"word": "a,", "start": 0.0, "end": 0.2},
                    {"word": "bbbb", "start": 0.3, "end": 0.5},
                    {"word": "cccccc", "start": 0.6, "end": 0.8},
                ],
            }
        ]

        cues = resegment(segments, Opts(max_cpl=10, max_lines=1))

        self.assertEqual([cue["text"] for cue in cues], ["a,", "bbbb", "cccccc"])
        self.assertTrue(all(len(cue["text"]) <= 10 for cue in cues))

    def test_fit_cues_uses_the_same_clause_preferred_cue_fit(self):
        cues = fit_cues(
            [{"start": 0.0, "end": 3.0, "text": "a, bbbb cccccc"}],
            Opts(max_cpl=10, max_lines=1),
        )

        self.assertEqual([cue["text"] for cue in cues], ["a,", "bbbb", "cccccc"])
        self.assertTrue(all(len(cue["text"]) <= 10 for cue in cues))

    def test_resegment_splits_a_sentence_at_a_substantial_speech_gap(self):
        segments = [
            {
                "start": 0.0,
                "end": 0.3,
                "text": "Hello",
                "words": [
                    {"word": "Hello", "start": 0.0, "end": 0.3},
                ],
            },
            {
                "start": 20.0,
                "end": 20.4,
                "text": "again.",
                "words": [
                    {"word": "again.", "start": 20.0, "end": 20.4},
                ],
            },
        ]

        cues = resegment(segments, Opts(max_cpl=20, max_lines=1))

        self.assertEqual([cue["text"] for cue in cues], ["Hello", "again."])
        self.assertEqual([cue["start"] for cue in cues], [0.0, 20.0])
        self.assertLess(cues[0]["end"], 1.0)

    def test_resegment_keeps_a_sentence_below_the_speech_gap_threshold(self):
        segments = [
            {
                "start": 0.0,
                "end": 0.2,
                "text": "Hello",
                "words": [
                    {"word": "Hello", "start": 0.0, "end": 0.2},
                ],
            },
            {
                "start": 1.199,
                "end": 1.5,
                "text": "again.",
                "words": [
                    {"word": "again.", "start": 1.199, "end": 1.5},
                ],
            },
        ]

        cues = resegment(segments, Opts(max_cpl=20, max_lines=1))

        self.assertEqual([cue["text"] for cue in cues], ["Hello again."])

    def test_resegment_splits_a_sentence_at_the_speech_gap_threshold(self):
        segments = [
            {
                "start": 0.0,
                "end": 0.2,
                "text": "Hello",
                "words": [
                    {"word": "Hello", "start": 0.0, "end": 0.2},
                ],
            },
            {
                "start": 1.2,
                "end": 1.5,
                "text": "again.",
                "words": [
                    {"word": "again.", "start": 1.2, "end": 1.5},
                ],
            },
        ]

        cues = resegment(segments, Opts(max_cpl=20, max_lines=1))

        self.assertEqual([cue["text"] for cue in cues], ["Hello", "again."])

    def test_resegment_preserves_text_segments_without_word_timestamps(self):
        segments = [
            {"start": 0.0, "end": 2.0, "text": "This cue has no word timestamps."},
        ]

        cues = resegment(segments, Opts(max_cpl=18, max_lines=2))

        self.assertEqual(len(cues), 1)
        self.assertEqual(cues[0]["text"], "This cue has no\nword timestamps.")
        self.assertEqual(cues[0]["start"], 0.0)

    def test_resegment_preserves_mixed_word_and_text_segments(self):
        segments = [
            {
                "start": 0.0,
                "end": 1.0,
                "text": "Hello world.",
                "words": [
                    {"word": "Hello", "start": 0.0, "end": 0.3},
                    {"word": "world.", "start": 0.3, "end": 0.7},
                ],
            },
            {"start": 1.0, "end": 2.0, "text": "Text only cue."},
            {
                "start": 2.0,
                "end": 3.0,
                "text": "Goodbye now.",
                "words": [
                    {"word": "Goodbye", "start": 2.0, "end": 2.3},
                    {"word": "now.", "start": 2.3, "end": 2.8},
                ],
            },
        ]

        cues = resegment(segments, Opts(max_cpl=20, max_lines=1))

        self.assertEqual(
            [cue["text"] for cue in cues],
            ["Hello world.", "Text only cue.", "Goodbye now."],
        )


if __name__ == "__main__":
    unittest.main()
