"""Convert Whisper segments into SRT subtitle text."""

from __future__ import annotations

from typing import Iterable

from ._types import Segment

MIN_CUE_DURATION = 0.001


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


def segments_to_srt(segments: Iterable[Segment]) -> str:
    """Render Whisper segments to an SRT document string."""
    blocks: list[str] = []
    index = 1
    previous_end = 0.0
    for seg in segments:
        text = (seg.get("text") or "").strip()
        if not text:
            continue
        start_seconds, end_seconds = _normalize_timing(
            float(seg.get("start", 0.0)),
            float(seg.get("end", 0.0)),
            previous_end,
        )
        previous_end = end_seconds
        start = _format_timestamp(start_seconds)
        end = _format_timestamp(end_seconds)
        blocks.append(f"{index}\n{start} --> {end}\n{text}\n")
        index += 1
    return "\n".join(blocks)
