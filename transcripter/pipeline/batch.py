"""Batch pipeline: audio capture -> transcription."""
import logging
from pathlib import Path
from typing import Optional

from transcripter.capture.audio import AudioCapture
from transcripter.session.manager import SessionManager, SessionState
from transcripter.stt.engine import STTEngine
from transcripter.stt.models import TranscriptionResult

logger = logging.getLogger(__name__)


class BatchPipeline:
    """Batch recording and transcription pipeline."""

    def __init__(
        self,
        session_manager: SessionManager,
        stt_engine: STTEngine,
    ):
        """Initialize batch pipeline.

        Args:
            session_manager: Session manager
            stt_engine: STT engine instance
        """
        self.session_manager = session_manager
        self.stt_engine = stt_engine

    def record_and_transcribe(
        self,
        duration_seconds: Optional[float] = None,
        auto_delete_audio: bool = False,
    ) -> tuple[str, TranscriptionResult]:
        """Record audio and transcribe it.

        Args:
            duration_seconds: Recording duration (None for manual stop)
            auto_delete_audio: Delete audio file after transcription

        Returns:
            Tuple of (session_id, TranscriptionResult)
        """
        # Create session
        manifest = self.session_manager.create_session()
        session_id = manifest.session_id
        logger.info(f"Created session {session_id}")

        # Record audio
        try:
            manifest.state = SessionState.RECORDING
            self.session_manager.update_session(manifest)

            audio_capture = AudioCapture(
                output_file=manifest.audio_file,
                sample_rate_capture=48000,
                sample_rate_target=16000,
            )

            audio_capture.start_recording()
            logger.info(
                f"Recording started. Duration: {duration_seconds or 'unlimited'} seconds"
            )

            if duration_seconds:
                import time

                time.sleep(duration_seconds)
                audio_capture.stop_recording()
            else:
                # Manual stop via user input
                try:
                    input("Press Enter to stop recording...")
                except KeyboardInterrupt:
                    pass
                audio_capture.stop_recording()

            manifest.state = SessionState.RECORDED
            manifest.stopped_at = __import__("datetime").datetime.now()
            self.session_manager.update_session(manifest)
            logger.info("Recording completed")

        except Exception as e:
            manifest.state = SessionState.ERROR
            manifest.error_message = str(e)
            self.session_manager.update_session(manifest)
            logger.error(f"Recording failed: {e}")
            raise

        # Transcribe
        try:
            manifest.state = SessionState.PROCESSING
            self.session_manager.update_session(manifest)

            result = self.stt_engine.transcribe(manifest.audio_file)
            logger.info(f"Transcription completed: {len(result.segments)} segments")

            manifest.state = SessionState.COMPLETE
            manifest.transcript_file = (
                manifest.audio_file.parent / "transcript.txt"
            )
            manifest.srt_file = manifest.audio_file.parent / "transcript.srt"
            manifest.json_file = manifest.audio_file.parent / "transcript.json"
            self.session_manager.update_session(manifest)

            # Optional: delete audio file
            if auto_delete_audio:
                manifest.audio_file.unlink(missing_ok=True)
                logger.info("Audio file deleted")

            return session_id, result

        except Exception as e:
            manifest.state = SessionState.ERROR
            manifest.error_message = str(e)
            self.session_manager.update_session(manifest)
            logger.error(f"Transcription failed: {e}")
            raise

    def transcribe_only(
        self,
        audio_file: Path,
        session_id: Optional[str] = None,
    ) -> TranscriptionResult:
        """Transcribe an existing audio file.

        Args:
            audio_file: Path to audio file
            session_id: Optional session ID to link transcription to

        Returns:
            TranscriptionResult
        """
        if not audio_file.exists():
            raise FileNotFoundError(f"Audio file not found: {audio_file}")

        logger.info(f"Transcribing {audio_file}")

        if session_id:
            manifest = self.session_manager.get_session(session_id)
            if manifest:
                manifest.state = SessionState.PROCESSING
                self.session_manager.update_session(manifest)

        result = self.stt_engine.transcribe(audio_file)

        if session_id:
            manifest = self.session_manager.get_session(session_id)
            if manifest:
                manifest.state = SessionState.COMPLETE
                manifest.transcript_file = audio_file.parent / "transcript.txt"
                manifest.srt_file = audio_file.parent / "transcript.srt"
                manifest.json_file = audio_file.parent / "transcript.json"
                self.session_manager.update_session(manifest)

        return result
