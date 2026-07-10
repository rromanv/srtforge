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

**Speech Gap**:
A silent interval between timestamped words. A substantial Speech Gap lasts at least one second and starts a new Cue during Cue Planning.
_Avoid_: Pause, blank segment
