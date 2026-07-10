"""Render and publish completed Cues as SRT subtitle documents."""

from __future__ import annotations

import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Iterable

from ._types import Segment

MIN_CUE_DURATION = 0.001


class SubtitlePublicationError(RuntimeError):
    """Raised when a complete SRT document cannot be published."""


def _format_timestamp(seconds: float) -> str:
    """Format seconds as SRT timestamp: HH:MM:SS,mmm."""
    if seconds < 0:
        seconds = 0.0
    millis = round(seconds * 1000)
    hours, millis = divmod(millis, 3_600_000)
    minutes, millis = divmod(millis, 60_000)
    secs, millis = divmod(millis, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def _normalize_timing(start: float, end: float, previous_end: float) -> tuple[float, float]:
    start = max(0.0, start, previous_end)
    end = max(start + MIN_CUE_DURATION, end)
    return start, end


def _render_srt(cues: Iterable[Segment]) -> str:
    """Render completed Cues to an SRT document string."""
    blocks: list[str] = []
    index = 1
    previous_end = 0.0
    for cue in cues:
        text = (cue.get("text") or "").strip()
        if not text:
            continue
        start_seconds, end_seconds = _normalize_timing(
            float(cue.get("start", 0.0)),
            float(cue.get("end", 0.0)),
            previous_end,
        )
        previous_end = end_seconds
        start = _format_timestamp(start_seconds)
        end = _format_timestamp(end_seconds)
        blocks.append(f"{index}\n{start} --> {end}\n{text}\n")
        index += 1
    return "\n".join(blocks)


def publish_srt(
    cues: Iterable[Segment],
    destination: Path,
    *,
    replace_existing: bool = False,
) -> Path:
    """Publish completed Cues as an SRT document."""
    if destination.suffix.lower() != ".srt":
        raise SubtitlePublicationError(
            f"Subtitle destination must end in .srt: {destination}"
        )
    if not destination.parent.exists():
        raise SubtitlePublicationError(
            f"Subtitle parent directory does not exist: {destination.parent}"
        )
    if destination.exists() and not replace_existing:
        raise SubtitlePublicationError(
            f"Subtitle destination already exists: {destination}"
        )

    temporary: Path | None = None
    try:
        with NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=destination.parent,
            prefix=f".{destination.stem}.",
            suffix=destination.suffix,
            delete=False,
        ) as stream:
            temporary = Path(stream.name)
            stream.write(_render_srt(cues))
            stream.flush()
            os.fsync(stream.fileno())
        if replace_existing:
            temporary.replace(destination)
        else:
            os.link(temporary, destination)
        return destination
    except FileExistsError as exc:
        raise SubtitlePublicationError(
            f"Subtitle destination already exists: {destination}"
        ) from exc
    except Exception as exc:
        raise SubtitlePublicationError(
            f"Failed to publish subtitles to {destination}: {exc}"
        ) from exc
    finally:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass
