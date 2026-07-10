# srtforge

srtforge turns locally transcribed media into readable, timed subtitle files.

## Language

**Raw Segment**:
A text-and-time range returned by transcription. A Raw Segment may contain more than one Cue.
_Avoid_: Cue, subtitle

**Cue**:
A readable piece of subtitle text shown during one contiguous time range.
_Avoid_: Segment, caption block

**Cue Planning**:
The formation of Cues from Raw Segments and word timestamps while respecting text and timing rules.
_Avoid_: Re-cueing pass, segmentation pipeline

**Cue Fit**:
The readability constraint that a Cue occupies no more than its allowed lines and characters, except for one unbreakable word.
_Avoid_: Line wrapping, format pass

**Skipped Translation**:
The completion of a requested translation when no translatable Cues exist. A Skipped Translation produces no translated subtitle file.
_Avoid_: Empty translation, successful empty output

**Translation Completion**:
The outcome of a requested translation of completed Cues. It publishes a translated subtitle file, is a Skipped Translation, or fails.
_Avoid_: Translation result, translation success

**Subtitle Publication**:
The completion of placing one whole SRT document at its destination. A failed Subtitle Publication preserves any existing destination; source Cues may publish an empty document, while a Skipped Translation publishes nothing.
_Avoid_: File write, save

**Speech Gap**:
A silent interval between timestamped words. A substantial Speech Gap lasts at least one second and starts a new Cue during Cue Planning.
_Avoid_: Pause, blank segment
