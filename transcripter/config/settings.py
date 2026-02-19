"""Pydantic settings for Transcripter."""
import os
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class TranscripterSettings(BaseSettings):
    """Settings for Transcripter application."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        toml_file="config.toml",
    )

    # Paths
    app_data_dir: Path = Field(
        default_factory=lambda: Path(
            os.environ.get(
                "APPDATA", os.path.expanduser("~/.transcripter")
            )
        ) / "Transcripter",
        description="Application data directory for sessions and models",
    )
    sessions_dir: Path = Field(
        default_factory=lambda: Path(
            os.environ.get(
                "APPDATA", os.path.expanduser("~/.transcripter")
            )
        )
        / "Transcripter"
        / "sessions",
        description="Directory where recording sessions are stored",
    )
    models_dir: Path = Field(
        default_factory=lambda: Path(
            os.environ.get(
                "APPDATA", os.path.expanduser("~/.transcripter")
            )
        )
        / "Transcripter"
        / "models",
        description="Directory for cached Whisper models",
    )
    config_file: Path = Field(
        default_factory=lambda: Path(
            os.environ.get(
                "APPDATA", os.path.expanduser("~/.transcripter")
            )
        )
        / "Transcripter"
        / "config.toml",
        description="Configuration file path",
    )

    # Audio settings
    sample_rate_capture: int = Field(
        default=48000, description="Capture sample rate from system audio"
    )
    sample_rate_whisper: int = Field(
        default=16000, description="Sample rate for Whisper model"
    )
    audio_channels: int = Field(default=1, description="Number of audio channels (mono)")
    audio_format: str = Field(default="float32", description="NumPy audio format")
    chunk_duration_ms: int = Field(
        default=50, description="Chunk duration for ring buffer (ms)"
    )

    # STT settings
    model_size: str = Field(
        default="base.en",
        description="Whisper model size: tiny.en, base.en, small.en, medium.en",
    )
    compute_type: str = Field(
        default="int8", description="Compute type: int8, int16, float16, float32"
    )
    beam_size: int = Field(default=5, description="Beam search width")
    language: str = Field(default="en", description="Language code")

    # Output settings
    output_formats: list[str] = Field(
        default_factory=lambda: ["txt", "srt"],
        description="Output formats: txt, srt, json, docx",
    )
    auto_delete_audio: bool = Field(
        default=False, description="Auto-delete audio.wav after transcription"
    )

    # Privacy & consent
    consent_given: bool = Field(
        default=False,
        description="User has acknowledged privacy policy and consented to recording",
    )

    # UI settings
    dark_mode: bool = Field(default=False, description="Use dark mode in GUI")
    show_on_startup: bool = Field(default=False, description="Show GUI on startup")

    def ensure_directories(self) -> None:
        """Create necessary directories if they don't exist."""
        self.app_data_dir.mkdir(parents=True, exist_ok=True)
        self.sessions_dir.mkdir(parents=True, exist_ok=True)
        self.models_dir.mkdir(parents=True, exist_ok=True)

    @classmethod
    def load_or_create(cls) -> "TranscripterSettings":
        """Load settings from config file or create defaults."""
        appdata = Path(os.environ.get("APPDATA", os.path.expanduser("~/.transcripter")))
        config_file = appdata / "Transcripter" / "config.toml"

        if config_file.exists():
            return cls(_toml_file=str(config_file))
        else:
            settings = cls()
            settings.ensure_directories()
            return settings

    def save(self) -> None:
        """Save settings to config file."""
        self.config_file.parent.mkdir(parents=True, exist_ok=True)
        # Simple TOML write (can use tomli_w in future)
        content = self._to_toml_string()
        self.config_file.write_text(content, encoding="utf-8")

    def _to_toml_string(self) -> str:
        """Convert settings to TOML format."""
        import json

        lines = ["# Transcripter Configuration\n"]
        data = self.model_dump()

        # Group settings by category
        for key, value in data.items():
            if isinstance(value, Path):
                value = str(value)
            elif isinstance(value, list):
                value = json.dumps(value)

            lines.append(f'{key} = {json.dumps(value)}')

        return "\n".join(lines)
