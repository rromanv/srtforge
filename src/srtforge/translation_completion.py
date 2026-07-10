"""Publish the outcome of a requested Cue translation."""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Protocol

from ._types import Segment
from .segment import Opts, fit_cues
from .srt import segments_to_srt
from .translate import DEFAULT_TRANSLATE_MODEL, TranslationError, translate_segments


class TranslationAdapter(Protocol):
    """Translate Cues while keeping their source order and timing."""

    def __call__(
        self,
        segments: list[Segment],
        *,
        target_language: str,
        model: str,
    ) -> list[Segment]: ...


@dataclass(frozen=True)
class TranslationWritten:
    """A Translation Completion that published a translated subtitle file."""

    output: Path


@dataclass(frozen=True)
class TranslationSkipped:
    """A Translation Completion with no translatable Cues."""


TranslationCompletion = TranslationWritten | TranslationSkipped


def _publish_srt(output: Path, text: str) -> None:
    """Atomically replace ``output`` with a complete translated SRT."""
    temporary: Path | None = None
    try:
        with NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=output.parent,
            prefix=f".{output.stem}.",
            suffix=output.suffix,
            delete=False,
        ) as stream:
            temporary = Path(stream.name)
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(output)
    except OSError as exc:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass
        raise TranslationError(
            f"Failed to publish translated subtitles to {output}: {exc}"
        ) from exc


def complete_translation(
    segments: list[Segment],
    *,
    target_language: str,
    output: Path,
    model: str = DEFAULT_TRANSLATE_MODEL,
    apply_cue_fit: bool = False,
    opts: Opts | None = None,
    translate: TranslationAdapter = translate_segments,
) -> TranslationCompletion:
    """Translate Cues and publish the resulting SRT, or skip empty input."""
    if not any((segment.get("text") or "").strip() for segment in segments):
        return TranslationSkipped()

    try:
        translated = translate(
            segments,
            target_language=target_language,
            model=model,
        )
    except TranslationError:
        raise
    except Exception as exc:
        raise TranslationError(f"Translation failed: {exc}") from exc

    if len(translated) != len(segments):
        raise TranslationError(
            "Translation failed: Cue count differs from the source Cues."
        )

    completed = [dict(segment) for segment in translated]
    for source, target in zip(segments, completed):
        if (source.get("text") or "").strip() and not (target.get("text") or "").strip():
            target["text"] = source["text"]

    rendered = fit_cues(completed, opts) if apply_cue_fit else completed
    _publish_srt(output, segments_to_srt(rendered))
    return TranslationWritten(output)
