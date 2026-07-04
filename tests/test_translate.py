import unittest

from srtforge.translate import translate_segments


class FakeBackend:
    def __init__(self, responses):
        self.responses = list(responses)
        self.prompts = []
        self.max_tokens = []

    def chat(self, user_text: str, max_tokens: int) -> str:
        self.prompts.append(user_text)
        self.max_tokens.append(max_tokens)
        if not self.responses:
            raise AssertionError("unexpected backend call")
        return self.responses.pop(0)


class TranslateTests(unittest.TestCase):
    def test_translate_segments_parses_tagged_output(self):
        backend = FakeBackend(["[[1]] Hola\n[[2]] Mundo"])
        segments = [
            {"start": 0.0, "end": 1.0, "text": "Hello"},
            {"start": 1.0, "end": 2.0, "text": "World"},
        ]

        result = translate_segments(segments, "Spanish", backend=backend)

        self.assertEqual([s["text"] for s in result], ["Hola", "Mundo"])
        self.assertEqual(len(backend.prompts), 1)

    def test_translate_segments_retries_malformed_window(self):
        backend = FakeBackend([
            "Hola\nMundo",
            "[[1]] Hola\n[[2]] Mundo",
        ])
        segments = [
            {"start": 0.0, "end": 1.0, "text": "Hello"},
            {"start": 1.0, "end": 2.0, "text": "World"},
        ]

        result = translate_segments(segments, "Spanish", backend=backend)

        self.assertEqual([s["text"] for s in result], ["Hola", "Mundo"])
        self.assertEqual(len(backend.prompts), 2)
        self.assertIn("IMPORTANT", backend.prompts[1])

    def test_translate_segments_retries_duplicate_tags(self):
        backend = FakeBackend([
            "[[1]] Uno\n[[1]] Dos\n[[2]] Mundo",
            "[[1]] Hola\n[[2]] Mundo",
        ])
        segments = [
            {"start": 0.0, "end": 1.0, "text": "Hello"},
            {"start": 1.0, "end": 2.0, "text": "World"},
        ]

        result = translate_segments(segments, "Spanish", backend=backend)

        self.assertEqual([s["text"] for s in result], ["Hola", "Mundo"])
        self.assertEqual(len(backend.prompts), 2)

    def test_translate_segments_falls_back_per_line(self):
        backend = FakeBackend([
            "not tagged",
            "still not tagged",
            "Hola",
            "Mundo",
        ])
        segments = [
            {"start": 0.0, "end": 1.0, "text": "Hello"},
            {"start": 1.0, "end": 2.0, "text": "World"},
        ]

        result = translate_segments(segments, "Spanish", backend=backend)

        self.assertEqual([s["text"] for s in result], ["Hola", "Mundo"])
        self.assertEqual(len(backend.prompts), 4)
        self.assertIn("Output only the translation", backend.prompts[2])

    def test_translate_segments_preserves_empty_cues(self):
        backend = FakeBackend(["[[1]] Hola"])
        segments = [
            {"start": 0.0, "end": 1.0, "text": " "},
            {"start": 1.0, "end": 2.0, "text": "Hello"},
        ]

        result = translate_segments(segments, "Spanish", backend=backend)

        self.assertEqual([s["text"] for s in result], [" ", "Hola"])
        self.assertEqual(len(backend.prompts), 1)

    def test_translate_segments_passes_rolling_context(self):
        backend = FakeBackend(["[[1]] Primero", "[[1]] Segundo"])
        segments = [
            {"start": 0.0, "end": 1.0, "text": "First"},
            {"start": 1.0, "end": 2.0, "text": "Second"},
        ]

        result = translate_segments(
            segments,
            "Spanish",
            window=1,
            context_cues=1,
            backend=backend,
        )

        self.assertEqual([s["text"] for s in result], ["Primero", "Segundo"])
        self.assertIn("Preceding context", backend.prompts[1])
        self.assertIn("source: First", backend.prompts[1])
        self.assertIn("target: Primero", backend.prompts[1])


if __name__ == "__main__":
    unittest.main()
