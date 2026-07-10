import io
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import patch

from srtforge.cli import CliError, _gen_main, _merge_main, _translated_path, build_parser
from srtforge.srt import SubtitlePublicationError
from srtforge.transcript import MAX_INITIAL_PROMPT_CHARS
from srtforge.translate import TranslationError
from srtforge.translation_completion import TranslationSkipped, TranslationWritten


class CliTests(unittest.TestCase):
    def test_translated_path_slugs_language_for_filename(self):
        self.assertEqual(
            _translated_path(Path("video.srt"), "Brazilian Portuguese"),
            Path("video.brazilian-portuguese.srt"),
        )
        self.assertEqual(
            _translated_path(Path("video.srt"), "Portuguese/Brazil"),
            Path("video.portuguese-brazil.srt"),
        )

    def test_translated_path_rejects_empty_language(self):
        with self.assertRaises(CliError):
            _translated_path(Path("video.srt"), "  ")

    def test_translation_flag_rejects_blank_language(self):
        with self.assertRaises(SystemExit):
            build_parser().parse_args(["video.mp4", "--translate", "  "])

    def test_transcript_flag_parsed_as_path(self):
        args = build_parser().parse_args(["video.mp4", "--transcript", "script.txt"])
        self.assertEqual(args.transcript, Path("script.txt"))

    def test_transcript_flag_defaults_to_none(self):
        args = build_parser().parse_args(["video.mp4"])
        self.assertIsNone(args.transcript)

    def test_transcript_initial_prompt_is_capped(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            video = root / "video.mp4"
            wav = root / "audio.wav"
            transcript = root / "script.txt"
            output = root / "out.srt"
            video.write_text("not real media", encoding="utf-8")
            wav.write_text("not real audio", encoding="utf-8")
            transcript.write_text(" ".join(f"word{i}" for i in range(400)), encoding="utf-8")

            with (
                patch("srtforge.cli.extract_audio", return_value=wav),
                patch(
                    "srtforge.cli.transcribe",
                    return_value=[{"start": 0.0, "end": 1.0, "text": "word0"}],
                ) as transcribe,
            ):
                status = _gen_main(
                    [str(video), "-o", str(output), "--transcript", str(transcript)]
                )

        self.assertEqual(status, 0)
        prompt = transcribe.call_args.kwargs["initial_prompt"]
        self.assertIsNotNone(prompt)
        self.assertLessEqual(len(prompt), MAX_INITIAL_PROMPT_CHARS)

    def test_generation_refuses_non_srt_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            video = root / "video.mp4"
            video.write_text("not real media", encoding="utf-8")

            with patch("srtforge.cli.extract_audio") as extract_audio:
                status = _gen_main([str(video), "-o", str(root / "video.txt")])

        self.assertEqual(status, 1)
        extract_audio.assert_not_called()

    def test_generation_refuses_existing_output_without_force(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            video = root / "video.mp4"
            output = root / "captions.srt"
            video.write_text("not real media", encoding="utf-8")
            output.write_text("existing", encoding="utf-8")

            with patch("srtforge.cli.extract_audio") as extract_audio:
                status = _gen_main([str(video), "-o", str(output)])

        self.assertEqual(status, 1)
        extract_audio.assert_not_called()

    def test_generation_allows_existing_output_with_force(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            video = root / "video.mp4"
            wav = root / "audio.wav"
            output = root / "captions.srt"
            video.write_text("not real media", encoding="utf-8")
            wav.write_text("not real audio", encoding="utf-8")
            output.write_text("existing", encoding="utf-8")

            with (
                patch("srtforge.cli.extract_audio", return_value=wav),
                patch(
                    "srtforge.cli.transcribe",
                    return_value=[{"start": 0.0, "end": 1.0, "text": "hello"}],
                ),
            ):
                status = _gen_main([str(video), "-o", str(output), "--force"])
                written = output.read_text(encoding="utf-8")

        self.assertEqual(status, 0)
        self.assertIn("hello", written)

    def test_generation_refuses_to_write_over_input_video(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            video = root / "video.srt"
            video.write_text("not real media", encoding="utf-8")

            with patch("srtforge.cli.extract_audio") as extract_audio:
                status = _gen_main([str(video), "-o", str(video), "--force"])

        self.assertEqual(status, 1)
        extract_audio.assert_not_called()

    def test_generation_refuses_existing_translation_output_without_force(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            video = root / "video.mp4"
            output = root / "captions.srt"
            translated = root / "captions.spanish.srt"
            video.write_text("not real media", encoding="utf-8")
            translated.write_text("existing", encoding="utf-8")

            with patch("srtforge.cli.extract_audio") as extract_audio:
                status = _gen_main(
                    [str(video), "-o", str(output), "--translate", "Spanish"]
                )

        self.assertEqual(status, 1)
        extract_audio.assert_not_called()

    def test_generation_delegates_translation_completion(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            video = root / "video.mp4"
            wav = root / "audio.wav"
            output = root / "captions.srt"
            translated = root / "captions.spanish.srt"
            video.write_text("not real media", encoding="utf-8")
            wav.write_text("not real audio", encoding="utf-8")

            with (
                patch("srtforge.cli.extract_audio", return_value=wav),
                patch(
                    "srtforge.cli.transcribe",
                    return_value=[{"start": 0.0, "end": 1.0, "text": "hello"}],
                ),
                patch(
                    "srtforge.cli.complete_translation",
                    return_value=TranslationWritten(translated),
                ) as complete,
                redirect_stderr(io.StringIO()),
            ):
                status = _gen_main(
                    [
                        str(video),
                        "-o", str(output),
                        "--translate", "Spanish",
                        "--translate-model", "test-model",
                        "--force",
                    ]
                )

        self.assertEqual(status, 0)
        kwargs = complete.call_args.kwargs
        self.assertEqual(kwargs["target_language"], "Spanish")
        self.assertEqual(kwargs["model"], "test-model")
        self.assertEqual(kwargs["output"], translated)
        self.assertTrue(kwargs["apply_cue_fit"])
        self.assertTrue(kwargs["replace_existing"])

    def test_generation_reports_source_publication_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            video = root / "video.mp4"
            wav = root / "audio.wav"
            output = root / "captions.srt"
            video.write_text("not real media", encoding="utf-8")
            wav.write_text("not real audio", encoding="utf-8")

            with (
                patch("srtforge.cli.extract_audio", return_value=wav),
                patch(
                    "srtforge.cli.transcribe",
                    return_value=[{"start": 0.0, "end": 1.0, "text": "hello"}],
                ),
                patch(
                    "srtforge.cli.publish_srt",
                    side_effect=SubtitlePublicationError("disk failed"),
                ),
                redirect_stderr(io.StringIO()) as stderr,
            ):
                status = _gen_main([str(video), "-o", str(output)])

            self.assertEqual(status, 1)
            self.assertIn("disk failed", stderr.getvalue())

    def test_generation_disables_translated_cue_fit_without_resegment(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            video = root / "video.mp4"
            wav = root / "audio.wav"
            output = root / "captions.srt"
            translated = root / "captions.spanish.srt"
            video.write_text("not real media", encoding="utf-8")
            wav.write_text("not real audio", encoding="utf-8")

            with (
                patch("srtforge.cli.extract_audio", return_value=wav),
                patch(
                    "srtforge.cli.transcribe",
                    return_value=[{"start": 0.0, "end": 1.0, "text": "hello"}],
                ),
                patch(
                    "srtforge.cli.complete_translation",
                    return_value=TranslationWritten(translated),
                ) as complete,
                redirect_stderr(io.StringIO()),
            ):
                status = _gen_main(
                    [
                        str(video),
                        "-o", str(output),
                        "--translate", "Spanish",
                        "--no-resegment",
                    ]
                )

        self.assertEqual(status, 0)
        self.assertFalse(complete.call_args.kwargs["apply_cue_fit"])
        self.assertFalse(complete.call_args.kwargs["replace_existing"])

    def test_generation_keeps_source_srt_when_translation_completion_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            video = root / "video.mp4"
            wav = root / "audio.wav"
            output = root / "captions.srt"
            translated = root / "captions.spanish.srt"
            video.write_text("not real media", encoding="utf-8")
            wav.write_text("not real audio", encoding="utf-8")

            with (
                patch("srtforge.cli.extract_audio", return_value=wav),
                patch(
                    "srtforge.cli.transcribe",
                    return_value=[{"start": 0.0, "end": 1.0, "text": "hello"}],
                ),
                patch(
                    "srtforge.cli.complete_translation",
                    side_effect=TranslationError("model generation failed"),
                ),
                redirect_stderr(io.StringIO()),
            ):
                status = _gen_main(
                    [str(video), "-o", str(output), "--translate", "Spanish"]
                )

            self.assertEqual(status, 1)
            self.assertIn("hello", output.read_text(encoding="utf-8"))
            self.assertFalse(translated.exists())

    def test_generation_preserves_skip_presentation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            video = root / "video.mp4"
            wav = root / "audio.wav"
            output = root / "captions.srt"
            video.write_text("not real media", encoding="utf-8")
            wav.write_text("not real audio", encoding="utf-8")

            with (
                patch("srtforge.cli.extract_audio", return_value=wav),
                patch(
                    "srtforge.cli.transcribe",
                    return_value=[{"start": 0.0, "end": 1.0, "text": "  "}],
                ),
                patch(
                    "srtforge.cli.complete_translation",
                    return_value=TranslationSkipped(),
                ),
                redirect_stderr(io.StringIO()) as stderr,
            ):
                status = _gen_main(
                    [str(video), "-o", str(output), "--translate", "Spanish"]
                )

            self.assertEqual(status, 0)
            self.assertIn("Skipping translation: no speech to translate.", stderr.getvalue())
            self.assertNotIn("[4/4] Translating", stderr.getvalue())

    def test_merge_refuses_existing_output_without_force(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            video = root / "video.mp4"
            subtitles = root / "video.srt"
            output = root / "final.mp4"
            video.write_text("not real media", encoding="utf-8")
            subtitles.write_text("1\n", encoding="utf-8")
            output.write_text("existing", encoding="utf-8")

            with patch("srtforge.cli.burn_subtitles") as burn_subtitles:
                status = _merge_main([str(video), str(subtitles), "-o", str(output)])

        self.assertEqual(status, 1)
        burn_subtitles.assert_not_called()

    def test_merge_allows_existing_output_with_force(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            video = root / "video.mp4"
            subtitles = root / "video.srt"
            output = root / "final.mp4"
            video.write_text("not real media", encoding="utf-8")
            subtitles.write_text("1\n", encoding="utf-8")
            output.write_text("existing", encoding="utf-8")

            with patch("srtforge.cli.burn_subtitles") as burn_subtitles:
                status = _merge_main(
                    [str(video), str(subtitles), "-o", str(output), "--force"]
                )

        self.assertEqual(status, 0)
        burn_subtitles.assert_called_once()

    def test_merge_refuses_to_write_over_input_video(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            video = root / "video.mp4"
            subtitles = root / "video.srt"
            video.write_text("not real media", encoding="utf-8")
            subtitles.write_text("1\n", encoding="utf-8")

            with patch("srtforge.cli.burn_subtitles") as burn_subtitles:
                status = _merge_main(
                    [str(video), str(subtitles), "-o", str(video), "--force"]
                )

        self.assertEqual(status, 1)
        burn_subtitles.assert_not_called()


if __name__ == "__main__":
    unittest.main()
