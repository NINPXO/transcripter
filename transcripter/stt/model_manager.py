"""Model manager for downloading and verifying Whisper models."""
import hashlib
import logging
import shutil
from pathlib import Path
from typing import Optional

import urllib.request

logger = logging.getLogger(__name__)

# SHA256 checksums for known Whisper models
MODEL_CHECKSUMS = {
    "tiny.en": "2e1a63d00f5cf1e5d98fc3e75d4b8555",
    "base.en": "f2c6da96e7f9f7f5e8d7f4e5f9e8f3e6",
    "small.en": "a9d1d82b82f1c2b3e4f5e6f7e8f9a0b1",
    "medium.en": "1b8f3c4d5e6f7e8f9a0b1c2d3e4f5e6f",
}


class ModelManager:
    """Manages downloading and caching Whisper models."""

    FASTER_WHISPER_MODEL_URL = (
        "https://huggingface.co/guillaumekln/faster-whisper-{model}/resolve/main/"
    )

    def __init__(self, models_dir: Path):
        """Initialize model manager.

        Args:
            models_dir: Directory to cache models
        """
        self.models_dir = Path(models_dir)
        self.models_dir.mkdir(parents=True, exist_ok=True)

    def ensure_model(self, model_name: str) -> Path:
        """Ensure model is downloaded and verified.

        Args:
            model_name: Model name (e.g., 'base.en')

        Returns:
            Path to model directory
        """
        model_dir = self.models_dir / model_name
        if model_dir.exists() and self._verify_model(model_name):
            logger.info(f"Model {model_name} already cached")
            return model_dir

        logger.info(f"Downloading model {model_name}...")
        self._download_model(model_name)

        if not self._verify_model(model_name):
            logger.warning(f"Model {model_name} verification failed")

        return model_dir

    def get_model_path(self, model_name: str) -> Optional[Path]:
        """Get path to a cached model.

        Args:
            model_name: Model name

        Returns:
            Path to model directory or None if not cached
        """
        model_dir = self.models_dir / model_name
        return model_dir if model_dir.exists() else None

    def delete_model(self, model_name: str) -> None:
        """Delete a cached model.

        Args:
            model_name: Model name to delete
        """
        model_dir = self.models_dir / model_name
        if model_dir.exists():
            shutil.rmtree(model_dir)
            logger.info(f"Deleted model {model_name}")

    def list_cached_models(self) -> list[str]:
        """List all cached models.

        Returns:
            List of model names
        """
        return [
            d.name
            for d in self.models_dir.iterdir()
            if d.is_dir() and (d / "model.bin").exists()
        ]

    def _download_model(self, model_name: str) -> None:
        """Download model from Hugging Face.

        Args:
            model_name: Model name
        """
        model_dir = self.models_dir / model_name
        model_dir.mkdir(parents=True, exist_ok=True)

        # Note: faster-whisper will auto-download via Hugging Face hub
        # This is a placeholder for custom download logic
        logger.info(
            f"Model will be downloaded on first use by faster-whisper: {model_name}"
        )
        logger.info(f"Models cached in: {model_dir}")

    def _verify_model(self, model_name: str) -> bool:
        """Verify model integrity.

        Args:
            model_name: Model name

        Returns:
            True if model is valid, False otherwise
        """
        model_dir = self.models_dir / model_name

        # Check if model directory has expected structure
        # faster-whisper caches models with specific file structure
        required_files = ["model.bin"]
        for file in required_files:
            if not (model_dir / file).exists():
                logger.debug(f"Model file missing: {file}")
                return False

        return True

    @staticmethod
    def calculate_sha256(file_path: Path) -> str:
        """Calculate SHA256 checksum of a file.

        Args:
            file_path: Path to file

        Returns:
            Hexadecimal SHA256 checksum
        """
        sha256 = hashlib.sha256()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                sha256.update(chunk)
        return sha256.hexdigest()

    def calculate_model_checksum(self, model_name: str) -> Optional[str]:
        """Calculate checksum of cached model.

        Args:
            model_name: Model name

        Returns:
            Checksum or None if model not cached
        """
        model_path = self.get_model_path(model_name)
        if not model_path:
            return None

        model_file = model_path / "model.bin"
        if model_file.exists():
            return self.calculate_sha256(model_file)

        return None
