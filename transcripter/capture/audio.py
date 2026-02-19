"""Audio capture from WASAPI loopback on Windows."""
import logging
import threading
from pathlib import Path
from typing import TYPE_CHECKING, Optional

import numpy as np
import sounddevice as sd
import soundfile as sf
from scipy.signal import resample_poly

if TYPE_CHECKING:
    from transcripter.capture.ring_buffer import RingBuffer

logger = logging.getLogger(__name__)


class AudioCapture:
    """WASAPI loopback audio capture with resampling."""

    def __init__(
        self,
        output_file: Path,
        sample_rate_capture: int = 48000,
        sample_rate_target: int = 16000,
        channels: int = 1,
        chunk_duration_ms: int = 50,
        ring_buffer: Optional["RingBuffer"] = None,
    ):
        """Initialize audio capture.

        Args:
            output_file: Path to save WAV file
            sample_rate_capture: Capture sample rate (typically 48kHz for Windows)
            sample_rate_target: Target sample rate (16kHz for Whisper)
            channels: Number of channels (1 for mono)
            chunk_duration_ms: Chunk size in milliseconds
            ring_buffer: Optional RingBuffer for real-time audio streaming
        """
        self.output_file = Path(output_file)
        self.sample_rate_capture = sample_rate_capture
        self.sample_rate_target = sample_rate_target
        self.channels = channels
        self.chunk_duration_ms = chunk_duration_ms
        self.chunk_size = int(sample_rate_capture * chunk_duration_ms / 1000)
        self.ring_buffer = ring_buffer

        self.is_recording = False
        self.is_paused = False
        self.stream = None
        self.audio_data = []
        self.lock = threading.RLock()

    @staticmethod
    def list_devices() -> list[dict]:
        """List all available audio devices.

        Returns:
            List of device info dictionaries
        """
        devices = sd.query_devices()
        if isinstance(devices, dict):
            devices = [devices]
        return list(devices)

    @staticmethod
    def find_loopback_device() -> Optional[int]:
        """Find WASAPI loopback device on Windows.

        Returns:
            Device index or None if not found
        """
        try:
            devices = sd.query_devices()
            if isinstance(devices, dict):
                devices = [devices]

            for i, device in enumerate(devices):
                name = device.get("name", "").lower()
                if (
                    "stereo mix" in name
                    or "loopback" in name
                    or "what u hear" in name
                ):
                    return i

            # Fallback: look for WASAPI devices with input capability
            hostapis = sd.query_hostapis()
            wasapi_idx = None
            for api in hostapis:
                if "WASAPI" in api.get("name", ""):
                    wasapi_idx = api["index"]
                    break

            if wasapi_idx is not None:
                for i, device in enumerate(devices):
                    if (
                        device.get("hostapi") == wasapi_idx
                        and device.get("max_input_channels", 0) > 0
                    ):
                        return i

            return None
        except Exception as e:
            logger.error(f"Error finding loopback device: {e}")
            return None

    def start_recording(self) -> None:
        """Start recording from WASAPI loopback."""
        if self.is_recording:
            logger.warning("Recording already in progress")
            return

        device_idx = self.find_loopback_device()
        if device_idx is None:
            raise RuntimeError(
                "No WASAPI loopback device found. "
                "Enable Stereo Mix in Sound Settings or install VB-Audio Virtual Cable."
            )

        logger.info(f"Starting recording from device {device_idx}")
        self.is_recording = True
        self.audio_data = []

        try:
            self.stream = sd.InputStream(
                device=device_idx,
                samplerate=self.sample_rate_capture,
                channels=self.channels,
                blocksize=self.chunk_size,
                callback=self._audio_callback,
                dtype="float32",
            )
            self.stream.start()
            logger.info("Recording started successfully")
        except Exception as e:
            self.is_recording = False
            logger.error(f"Failed to start recording: {e}")
            raise

    def stop_recording(self) -> None:
        """Stop recording and save to file."""
        if not self.is_recording:
            return

        self.is_recording = False

        if self.stream:
            self.stream.stop()
            self.stream.close()
            self.stream = None

        logger.info(f"Recording stopped. Saving to {self.output_file}")
        self._save_audio()

    def pause_recording(self) -> None:
        """Pause recording (audio not captured but file remains open)."""
        if self.is_recording and not self.is_paused:
            self.is_paused = True
            logger.info("Recording paused")

    def resume_recording(self) -> None:
        """Resume recording."""
        if self.is_recording and self.is_paused:
            self.is_paused = False
            logger.info("Recording resumed")

    def _audio_callback(
        self,
        indata: np.ndarray,
        frames: int,
        time_info,
        status,
    ) -> None:
        """Callback for audio stream.

        Args:
            indata: Input audio data
            frames: Number of frames
            time_info: Timing information
            status: Stream status
        """
        if status:
            logger.warning(f"Audio stream status: {status}")

        if not self.is_paused:
            with self.lock:
                self.audio_data.append(indata.copy())

            # Write to ring buffer for real-time processing if provided
            if self.ring_buffer is not None:
                # Extract mono from multichannel if needed
                mono = indata[:, 0] if indata.ndim > 1 else indata.flatten()

                # Resample from 48kHz to 16kHz (exact ratio: down by 3)
                resampled = resample_poly(mono, up=1, down=3)

                # Convert to int16 PCM
                pcm16 = (resampled * 32767).clip(-32768, 32767).astype(np.int16)

                # Write to ring buffer
                self.ring_buffer.write(pcm16)

    def _save_audio(self) -> None:
        """Save captured audio to WAV file with resampling."""
        if not self.audio_data:
            logger.warning("No audio data to save")
            return

        # Concatenate all chunks
        with self.lock:
            audio = np.concatenate(self.audio_data, axis=0)

        # Remove any NaN or Inf values
        audio = np.nan_to_num(audio, nan=0.0, posinf=1.0, neginf=-1.0)

        # Resample from capture rate to target rate
        if self.sample_rate_capture != self.sample_rate_target:
            logger.info(
                f"Resampling audio from {self.sample_rate_capture}Hz "
                f"to {self.sample_rate_target}Hz"
            )
            # Calculate resampling ratio
            up = self.sample_rate_target
            down = self.sample_rate_capture
            from math import gcd

            g = gcd(up, down)
            up //= g
            down //= g

            audio = resample_poly(audio, up=up, down=down)

        # Normalize to [-1, 1] range
        max_val = np.abs(audio).max()
        if max_val > 1.0:
            audio = audio / (max_val * 1.05)

        # Save to file
        self.output_file.parent.mkdir(parents=True, exist_ok=True)
        try:
            sf.write(
                str(self.output_file),
                audio,
                self.sample_rate_target,
                subtype="PCM_16",
            )
            logger.info(f"Audio saved to {self.output_file}")
            logger.info(f"Audio duration: {len(audio) / self.sample_rate_target:.1f}s")
        except Exception as e:
            logger.error(f"Failed to save audio: {e}")
            raise

    def get_duration(self) -> float:
        """Get duration of recorded audio in seconds.

        Returns:
            Duration in seconds
        """
        with self.lock:
            if not self.audio_data:
                return 0.0
            total_samples = sum(len(chunk) for chunk in self.audio_data)
            return total_samples / self.sample_rate_capture
