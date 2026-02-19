"""Real-time transcription pipeline with VAD and streaming."""
import logging
import queue
import threading
import time
from typing import Optional

import numpy as np
import webrtcvad

from transcripter.capture.audio import AudioCapture
from transcripter.capture.ring_buffer import RingBuffer
from transcripter.output.writer import TranscriptWriter
from transcripter.session.manager import SessionManager, SessionState
from transcripter.stt.engine import STTEngine
from transcripter.stt.models import TranscriptionResult, TranscriptSegment

logger = logging.getLogger(__name__)

# Constants for VAD and real-time processing
SAMPLE_RATE = 16000
FRAME_MS = 30
FRAME_SAMPLES = 480  # 16000 * 0.030
FRAME_BYTES = 960  # 480 * 2 (int16)
RING_CAPACITY = 32000  # ~2 seconds headroom


class VadChunker:
    """Voice Activity Detector that groups frames into utterances."""

    def __init__(
        self,
        aggressiveness: int = 2,
        silence_ms: int = 600,
        min_utterance_ms: int = 300,
        max_utterance_ms: int = 10000,
    ):
        """Initialize VAD chunker.

        Args:
            aggressiveness: VAD aggressiveness (0-3, higher = more aggressive)
            silence_ms: Silence duration before flushing utterance
            min_utterance_ms: Minimum utterance duration
            max_utterance_ms: Maximum utterance duration (force flush if exceeded)
        """
        self._vad = webrtcvad.Vad(aggressiveness)
        self.silence_ms = silence_ms
        self.min_utterance_ms = min_utterance_ms
        self.max_utterance_ms = max_utterance_ms

        # Calculate frame counts from milliseconds
        self.silence_frames = silence_ms // FRAME_MS
        self.min_frames = min_utterance_ms // FRAME_MS
        self.max_frames = max_utterance_ms // FRAME_MS

        self._speech_frames = []
        self._silence_frames = 0

    def process_frame(self, frame_bytes: bytes) -> Optional[np.ndarray]:
        """Process a single 30ms frame of audio.

        Args:
            frame_bytes: 960 bytes of int16 PCM audio

        Returns:
            NumPy array of utterance audio if completed, None otherwise
        """
        try:
            is_speech = self._vad.is_speech(frame_bytes, SAMPLE_RATE)
        except Exception as e:
            logger.warning(f"VAD processing error: {e}")
            is_speech = False

        if is_speech:
            self._speech_frames.append(frame_bytes)
            self._silence_frames = 0
        else:
            self._silence_frames += 1

            # Check if we should flush the utterance
            if (
                self._silence_frames > self.silence_frames
                and len(self._speech_frames) >= self.min_frames
            ):
                result = self._frames_to_array()
                self._reset()
                return result

        # Check if utterance is too long (force flush)
        if len(self._speech_frames) >= self.max_frames:
            result = self._frames_to_array()
            self._reset()
            return result

        return None

    def flush(self) -> Optional[np.ndarray]:
        """Force flush any remaining utterance."""
        if self._speech_frames:
            return self._frames_to_array()
        return None

    def _frames_to_array(self) -> np.ndarray:
        """Convert accumulated frames to NumPy array."""
        audio_bytes = b"".join(self._speech_frames)
        audio_int16 = np.frombuffer(audio_bytes, dtype=np.int16)
        return audio_int16.astype(np.float32) / 32768.0

    def _reset(self) -> None:
        """Reset state."""
        self._speech_frames = []
        self._silence_frames = 0


class RealtimePipeline:
    """Real-time audio streaming pipeline with live transcription."""

    def __init__(
        self,
        session_manager: SessionManager,
        stt_engine: STTEngine,
        aggressiveness: int = 2,
        result_queue: Optional[queue.Queue] = None,
    ):
        """Initialize real-time pipeline.

        Args:
            session_manager: Session manager
            stt_engine: STT engine instance
            aggressiveness: VAD aggressiveness (0-3)
            result_queue: Optional queue for transcription results
        """
        self.session_manager = session_manager
        self.stt_engine = stt_engine
        self.aggressiveness = aggressiveness
        self.result_queue = result_queue or queue.Queue()

        self._session_id: Optional[str] = None
        self._capture: Optional[AudioCapture] = None
        self._ring_buffer: Optional[RingBuffer] = None
        self._stop_event = threading.Event()
        self._worker: Optional[threading.Thread] = None
        self._all_segments = []
        self._start_time: float = 0.0

    def start(self) -> str:
        """Start real-time transcription session.

        Returns:
            Session ID
        """
        # Create session
        manifest = self.session_manager.create_session()
        self._session_id = manifest.session_id
        logger.info(f"Created session {self._session_id}")

        # Create ring buffer for real-time audio
        self._ring_buffer = RingBuffer(RING_CAPACITY, dtype="int16")

        # Create audio capture with ring buffer
        self._capture = AudioCapture(
            output_file=manifest.audio_file,
            sample_rate_capture=48000,
            sample_rate_target=16000,
            ring_buffer=self._ring_buffer,
        )

        # Start recording
        self._capture.start_recording()
        logger.info("Recording started")

        # Record start time for timestamp offset
        self._start_time = time.time()

        # Update session state
        manifest.state = SessionState.RECORDING
        import datetime

        manifest.started_at = datetime.datetime.now()
        self.session_manager.update_session(manifest)

        # Start reader thread
        self._stop_event.clear()
        self._worker = threading.Thread(
            target=self._reader_loop, daemon=True, name="RealtimeReader"
        )
        self._worker.start()

        return self._session_id

    def stop(self) -> None:
        """Stop recording and finalize transcription."""
        if not self._session_id:
            logger.warning("No active session")
            return

        # Signal reader thread to stop
        self._stop_event.set()

        # Stop audio capture
        if self._capture:
            self._capture.stop_recording()
            logger.info("Recording stopped")

        # Wait for reader thread
        if self._worker:
            self._worker.join(timeout=10.0)
            logger.info("Reader thread finished")

        # Flush remaining audio
        if self._ring_buffer:
            remaining = self._ring_buffer.flush()
            if len(remaining) > 0:
                self._transcribe_and_enqueue(remaining)

        # Build final result
        manifest = self.session_manager.get_session(self._session_id)
        if manifest:
            manifest.state = SessionState.COMPLETE
            import datetime

            manifest.stopped_at = datetime.datetime.now()

            # Build result from all segments
            full_text = " ".join(seg.text for seg in self._all_segments)
            duration = time.time() - self._start_time

            result = TranscriptionResult(
                language="en",
                duration=duration,
                text=full_text,
                segments=self._all_segments,
            )

            # Write output files
            session_dir = self.session_manager.get_session_dir(self._session_id)
            writer = TranscriptWriter(session_dir)
            writer.write_all(result, formats=["txt", "srt"])

            self.session_manager.update_session(manifest)
            logger.info(
                f"Session complete: {len(self._all_segments)} segments, "
                f"{len(full_text)} chars"
            )

    def _reader_loop(self) -> None:
        """Main reader loop: drain ring buffer, chunk with VAD, and transcribe."""
        chunker = VadChunker(
            aggressiveness=self.aggressiveness,
            silence_ms=600,
            min_utterance_ms=300,
            max_utterance_ms=10000,
        )

        leftover = b""

        while not self._stop_event.is_set():
            # Read from ring buffer
            try:
                data = self._ring_buffer.read_and_advance(FRAME_SAMPLES)
                if len(data) == 0:
                    time.sleep(0.01)  # Small delay if no data
                    continue

                # Convert to bytes
                frame_bytes = (data * 32767).clip(-32768, 32767).astype(np.int16).tobytes()

            except Exception as e:
                logger.warning(f"Ring buffer read error: {e}")
                time.sleep(0.01)
                continue

            # Accumulate frames
            leftover += frame_bytes

            # Process complete frames
            while len(leftover) >= FRAME_BYTES:
                frame = leftover[:FRAME_BYTES]
                leftover = leftover[FRAME_BYTES :]

                # Process frame through VAD
                utterance = chunker.process_frame(frame)

                if utterance is not None:
                    # Transcribe completed utterance
                    self._transcribe_and_enqueue(utterance)

        # Flush remaining data
        if leftover:
            logger.debug(f"Flushing {len(leftover)} leftover bytes")

        final = chunker.flush()
        if final is not None:
            self._transcribe_and_enqueue(final)

    def _transcribe_and_enqueue(self, audio: np.ndarray) -> None:
        """Transcribe audio segment and enqueue result.

        Args:
            audio: Audio data as float32 NumPy array
        """
        try:
            # Skip very short audio
            if len(audio) < SAMPLE_RATE * 0.1:  # Less than 0.1 seconds
                return

            # Transcribe segment
            result = self.stt_engine.transcribe_segment(audio, sample_rate=SAMPLE_RATE)

            if result.segments:
                # Offset timestamps by elapsed time
                elapsed = time.time() - self._start_time

                for i, segment in enumerate(result.segments):
                    # Adjust segment ID to be globally unique
                    segment.id = len(self._all_segments) + i

                    # Offset times by elapsed duration
                    segment.start += elapsed
                    segment.end += elapsed

                    # Enqueue for GUI
                    self.result_queue.put(segment)

                    # Add to all segments
                    self._all_segments.append(segment)

                logger.info(
                    f"Transcribed: {result.text[:50]}... "
                    f"({len(self._all_segments)} total segments)"
                )

        except Exception as e:
            logger.warning(f"Segment transcription error: {e}")
