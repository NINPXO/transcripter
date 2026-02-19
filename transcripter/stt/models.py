"""Pydantic models for STT results."""
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class TranscriptSegment(BaseModel):
    """A segment of transcribed text with timing."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "id": 0,
                "start": 0.0,
                "end": 1.5,
                "text": "Hello, how are you?",
                "confidence": 0.95,
            }
        }
    )

    id: int = Field(description="Segment ID")
    start: float = Field(description="Start time in seconds")
    end: float = Field(description="End time in seconds")
    text: str = Field(description="Transcribed text")
    confidence: Optional[float] = Field(default=None, description="Confidence score")
    speaker: Optional[str] = Field(default=None, description="Speaker ID (future)")

    def to_srt_line(self) -> str:
        """Convert segment to SRT format.

        Returns:
            SRT line: "id\nstart --> end\ntext"
        """

        def seconds_to_srt_time(seconds: float) -> str:
            """Convert seconds to SRT time format (HH:MM:SS,mmm)."""
            hours = int(seconds // 3600)
            minutes = int((seconds % 3600) // 60)
            secs = int(seconds % 60)
            millis = int((seconds % 1) * 1000)
            return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"

        start_str = seconds_to_srt_time(self.start)
        end_str = seconds_to_srt_time(self.end)
        return f"{self.id}\n{start_str} --> {end_str}\n{self.text}\n"

    def to_vtt_line(self) -> str:
        """Convert segment to VTT format.

        Returns:
            VTT line: "start --> end\ntext"
        """

        def seconds_to_vtt_time(seconds: float) -> str:
            """Convert seconds to VTT time format (HH:MM:SS.mmm)."""
            hours = int(seconds // 3600)
            minutes = int((seconds % 3600) // 60)
            secs = int(seconds % 60)
            millis = int((seconds % 1) * 1000)
            return f"{hours:02d}:{minutes:02d}:{secs:02d}.{millis:03d}"

        start_str = seconds_to_vtt_time(self.start)
        end_str = seconds_to_vtt_time(self.end)
        return f"{start_str} --> {end_str}\n{self.text}\n"


class TranscriptionResult(BaseModel):
    """Complete transcription result."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "language": "en",
                "duration": 10.5,
                "text": "Hello, how are you? I am fine.",
                "segments": [
                    {
                        "id": 0,
                        "start": 0.0,
                        "end": 2.0,
                        "text": "Hello, how are you?",
                    },
                    {
                        "id": 1,
                        "start": 2.0,
                        "end": 5.0,
                        "text": "I am fine.",
                    },
                ],
            }
        }
    )

    language: str = Field(description="Detected language code")
    duration: float = Field(description="Audio duration in seconds")
    text: str = Field(description="Full transcribed text")
    segments: list[TranscriptSegment] = Field(
        description="List of transcript segments"
    )
