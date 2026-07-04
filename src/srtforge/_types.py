"""Shared subtitle data shapes used across the pipeline."""

from __future__ import annotations

from typing import TypedDict


class WhisperWord(TypedDict, total=False):
    word: str
    start: float
    end: float


class Segment(TypedDict, total=False):
    start: float
    end: float
    text: str
    words: list[WhisperWord]


class Cue(TypedDict, total=False):
    start: float
    end: float
    text: str
