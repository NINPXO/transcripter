"""STT engine using faster-whisper."""
import logging
import os
import tempfile
from pathlib import Path
from typing import Optional

import numpy as np
import soundfile as sf
from faster_whisper import WhisperModel

from transcripter.stt.models import TranscriptionResult, TranscriptSegment

logger = logging.getLogger(__name__)


class STTEngine:
    """Wrapper around faster-whisper for speech-to-text."""

    def __init__(
        self,
        model_name: str = "base.en",
        compute_type: str = "int8",
        models_dir: Optional[Path] = None,
    ):
        """Initialize STT engine.

        Args:
            model_name: Model name (e.g., 'base.en')
            compute_type: Compute type: int8, int16, float16, float32
            models_dir: Directory for cached models (uses faster-whisper default if None)
        """
        self.model_name = model_name
        self.compute_type = compute_type
        self.models_dir = models_dir

        logger.info(f"Loading model {model_name} with compute_type={compute_type}")
        self.model = WhisperModel(
            model_name,
            device="cpu",
            compute_type=compute_type,
            download_root=str(models_dir) if models_dir else None,
            num_workers=1,
        )
        logger.info(f"Model {model_name} loaded successfully")

    def transcribe(
        self,
        audio_file: Path,
        language: Optional[str] = "en",
        beam_size: int = 5,
        best_of: int = 5,
    ) -> TranscriptionResult:
        """Transcribe audio file.

        Args:
            audio_file: Path to WAV file
            language: Language code (e.g., 'en')
            beam_size: Beam search width
            best_of: Number of candidates for best selection

        Returns:
            TranscriptionResult with segments and full text
        """
        logger.info(f"Transcribing {audio_file}")

        try:
            segments, info = self.model.transcribe(
                str(audio_file),
                language=language,
                beam_size=beam_size,
                best_of=best_of,
                vad_filter=True,
                vad_parameters={"min_silence_duration_ms": 300},
                word_level=False,
            )

            # Convert to list to process
            segments_list = list(segments)

            # Create TranscriptSegment objects
            transcript_segments = []
            for i, segment in enumerate(segments_list):
                transcript_segment = TranscriptSegment(
                    id=i,
                    start=segment.start,
                    end=segment.end,
                    text=segment.text.strip(),
                )
                transcript_segments.append(transcript_segment)

            # Get full text
            full_text = " ".join(seg.text for seg in transcript_segments)

            result = TranscriptionResult(
                language=info.language,
                duration=info.duration,
                text=full_text,
                segments=transcript_segments,
            )

            logger.info(
                f"Transcription complete: {len(transcript_segments)} segments, "
                f"{len(full_text)} chars"
            )
            return result

        except Exception as e:
            logger.error(f"Transcription failed: {e}")
            raise

    def transcribe_segment(
        self,
        audio: np.ndarray,
        sample_rate: int = 16000,
        language: Optional[str] = "en",
    ) -> TranscriptionResult:
        """Transcribe a short audio segment (for real-time streaming).

        Args:
            audio: Audio data as float32 NumPy array
            sample_rate: Sample rate of audio data (default 16kHz)
            language: Language code (e.g., 'en')

        Returns:
            TranscriptionResult with segments and full text
        """
        # Write to temporary file (faster-whisper needs file path)
        tmp_file = None
        try:
            tmp_file = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
            tmp_path = tmp_file.name
            tmp_file.close()

            # Write audio to temp file
            sf.write(tmp_path, audio, sample_rate, subtype="PCM_16")

            # Transcribe with lower latency settings
            segments, info = self.model.transcribe(
                str(tmp_path),
                language=language,
                beam_size=3,
                best_of=1,
                vad_filter=True,
                vad_parameters={"min_silence_duration_ms": 300},
                word_level=False,
            )

            # Convert to list
            segments_list = list(segments)

            # Create TranscriptSegment objects
            transcript_segments = []
            for i, segment in enumerate(segments_list):
                transcript_segment = TranscriptSegment(
                    id=i,
                    start=segment.start,
                    end=segment.end,
                    text=segment.text.strip(),
                )
                transcript_segments.append(transcript_segment)

            # Get full text
            full_text = " ".join(seg.text for seg in transcript_segments)

            result = TranscriptionResult(
                language=info.language,
                duration=info.duration,
                text=full_text,
                segments=transcript_segments,
            )

            return result

        except Exception as e:
            logger.error(f"Segment transcription failed: {e}")
            raise

        finally:
            # Clean up temp file
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.unlink(tmp_path)
                except Exception as e:
                    logger.warning(f"Failed to delete temp file: {e}")

    def get_model_info(self) -> dict:
        """Get information about loaded model.

        Returns:
            Dictionary with model info
        """
        return {
            "model_name": self.model_name,
            "compute_type": self.compute_type,
            "device": "cpu",
        }
