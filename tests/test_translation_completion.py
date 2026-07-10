import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from srtforge.segment import Opts
from srtforge.srt import SubtitlePublicationError
from srtforge.translate import TranslationError
from srtforge.translation_completion import (
    TranslationSkipped,
    TranslationWritten,
    complete_translation,
)


class TranslationCompletionTests(unittest.TestCase):
    def test_skips_without_creating_an_output_for_no_translatable_cues(self):
        def translate(segments, *, target_language, model):
            self.fail("translation adapter must not run for skipped translation")

        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "captions.spanish.srt"

            result = complete_translation(
                [{"start": 0.0, "end": 1.0, "text": "  "}],
                target_language="Spanish",
                output=output,
                translate=translate,
            )

            self.assertIsInstance(result, TranslationSkipped)
            self.assertFalse(output.exists())

    def test_writes_translated_srt_through_translation_adapter(self):
        def translate(segments, *, target_language, model):
            self.assertEqual(target_language, "Spanish")
            self.assertEqual(model, "test-model")
            return [
                {**segment, "text": "Hola"}
                for segment in segments
            ]

        segments = [{"start": 0.0, "end": 1.0, "text": "Hello"}]
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "captions.spanish.srt"

            result = complete_translation(
                segments,
                target_language="Spanish",
                model="test-model",
                output=output,
                translate=translate,
            )

            self.assertIsInstance(result, TranslationWritten)
            self.assertEqual(result.output, output)
            self.assertEqual(
                output.read_text(encoding="utf-8"),
                "1\n00:00:00,000 --> 00:00:01,000\nHola\n",
            )
        self.assertEqual(segments[0]["text"], "Hello")

    def test_retains_source_text_for_blank_translated_cue(self):
        def translate(segments, *, target_language, model):
            return [{**segment, "text": "  "} for segment in segments]

        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "captions.spanish.srt"

            complete_translation(
                [{"start": 0.0, "end": 1.0, "text": "Hello"}],
                target_language="Spanish",
                output=output,
                translate=translate,
            )

            self.assertIn("Hello", output.read_text(encoding="utf-8"))

    def test_normalizes_adapter_failure_without_replacing_existing_target(self):
        def translate(segments, *, target_language, model):
            raise RuntimeError("model generation failed")

        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "captions.spanish.srt"
            output.write_text("previous translation", encoding="utf-8")

            with self.assertRaisesRegex(TranslationError, "model generation failed"):
                complete_translation(
                    [{"start": 0.0, "end": 1.0, "text": "Hello"}],
                    target_language="Spanish",
                    output=output,
                    translate=translate,
                )

            self.assertEqual(output.read_text(encoding="utf-8"), "previous translation")

    def test_rejects_translation_that_drops_source_cues(self):
        def translate(segments, *, target_language, model):
            return []

        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "captions.spanish.srt"

            with self.assertRaisesRegex(TranslationError, "Cue count"):
                complete_translation(
                    [{"start": 0.0, "end": 1.0, "text": "Hello"}],
                    target_language="Spanish",
                    output=output,
                    translate=translate,
                )

            self.assertFalse(output.exists())

    def test_applies_cue_fit_before_publishing_when_requested(self):
        def translate(segments, *, target_language, model):
            return [{**segment, "text": "red blue"} for segment in segments]

        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "captions.spanish.srt"

            complete_translation(
                [{"start": 0.0, "end": 2.0, "text": "red blue"}],
                target_language="Spanish",
                output=output,
                apply_cue_fit=True,
                opts=Opts(max_cpl=3, max_lines=1, reading_cps=1_000, min_duration=0.01),
                translate=translate,
            )

            self.assertEqual(output.read_text(encoding="utf-8").count("-->"), 2)

    def test_propagates_publication_failure_without_replacing_existing_target(self):
        def translate(segments, *, target_language, model):
            return [{**segment, "text": "Hola"} for segment in segments]

        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "captions.spanish.srt"
            output.write_text("previous translation", encoding="utf-8")

            with (
                patch("pathlib.Path.replace", side_effect=OSError("disk failed")),
                self.assertRaisesRegex(SubtitlePublicationError, "disk failed"),
            ):
                complete_translation(
                    [{"start": 0.0, "end": 1.0, "text": "Hello"}],
                    target_language="Spanish",
                    output=output,
                    replace_existing=True,
                    translate=translate,
                )

            self.assertEqual(output.read_text(encoding="utf-8"), "previous translation")
            self.assertEqual(list(output.parent.glob(".captions.spanish.*")), [])


if __name__ == "__main__":
    unittest.main()
