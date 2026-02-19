"""Thread-safe ring buffer for audio streaming."""
import threading
from typing import Optional

import numpy as np


class RingBuffer:
    """Thread-safe circular buffer for audio data."""

    def __init__(self, capacity: int, dtype: str = "float32"):
        """Initialize ring buffer.

        Args:
            capacity: Maximum number of samples
            dtype: NumPy data type for samples
        """
        self.capacity = capacity
        self.dtype = dtype
        self.buffer = np.zeros(capacity, dtype=dtype)
        self.write_idx = 0
        self.read_idx = 0
        self.lock = threading.RLock()
        self.samples_written = 0

    def write(self, data: np.ndarray) -> None:
        """Write data to buffer.

        Args:
            data: NumPy array of samples
        """
        with self.lock:
            data = np.asarray(data, dtype=self.dtype)
            n_samples = len(data)

            if n_samples > self.capacity:
                # Only keep the last `capacity` samples
                data = data[-self.capacity :]
                n_samples = self.capacity

            if self.write_idx + n_samples <= self.capacity:
                # No wrap-around
                self.buffer[self.write_idx : self.write_idx + n_samples] = data
            else:
                # Wrap-around: split data
                first_part = self.capacity - self.write_idx
                self.buffer[self.write_idx :] = data[:first_part]
                self.buffer[: n_samples - first_part] = data[first_part:]

            self.write_idx = (self.write_idx + n_samples) % self.capacity
            self.samples_written += n_samples
            self.read_idx = max(
                self.read_idx,
                max(0, self.write_idx - self.capacity),
            )

    def read(self, n_samples: int) -> np.ndarray:
        """Read samples from buffer without removing them.

        Args:
            n_samples: Number of samples to read

        Returns:
            NumPy array of samples (may be < n_samples if buffer is smaller)
        """
        with self.lock:
            available = (self.write_idx - self.read_idx) % self.capacity
            if available == 0:
                return np.array([], dtype=self.dtype)

            n_samples = min(n_samples, available)
            indices = (self.read_idx + np.arange(n_samples)) % self.capacity
            return self.buffer[indices].copy()

    def read_and_advance(self, n_samples: int) -> np.ndarray:
        """Read samples and advance read pointer.

        Args:
            n_samples: Number of samples to read

        Returns:
            NumPy array of samples
        """
        with self.lock:
            data = self.read(n_samples)
            self.read_idx = (self.read_idx + len(data)) % self.capacity
            return data

    def reset(self) -> None:
        """Reset buffer state."""
        with self.lock:
            self.buffer.fill(0)
            self.write_idx = 0
            self.read_idx = 0

    def available(self) -> int:
        """Get number of available samples.

        Returns:
            Number of samples available to read
        """
        with self.lock:
            return (self.write_idx - self.read_idx) % self.capacity

    def flush(self) -> np.ndarray:
        """Read all available data and reset.

        Returns:
            All available samples
        """
        with self.lock:
            data = self.read_and_advance(self.available())
            return data
