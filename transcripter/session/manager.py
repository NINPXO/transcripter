"""Session manager for Transcripter."""
import json
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Optional
from uuid import uuid4

from pydantic import BaseModel, Field


class SessionState(str, Enum):
    """Session state machine."""

    CREATED = "created"
    RECORDING = "recording"
    RECORDED = "recorded"
    PROCESSING = "processing"
    COMPLETE = "complete"
    ERROR = "error"


class SessionManifest(BaseModel):
    """Session metadata manifest."""

    session_id: str = Field(description="Unique session identifier")
    created_at: datetime = Field(description="Session creation timestamp")
    started_at: Optional[datetime] = Field(default=None, description="Recording start time")
    stopped_at: Optional[datetime] = Field(default=None, description="Recording stop time")
    state: SessionState = Field(default=SessionState.CREATED, description="Session state")
    audio_file: Optional[Path] = Field(default=None, description="Audio file path")
    transcript_file: Optional[Path] = Field(default=None, description="Transcript file path")
    srt_file: Optional[Path] = Field(default=None, description="SRT file path")
    json_file: Optional[Path] = Field(default=None, description="JSON metadata file path")
    docx_file: Optional[Path] = Field(default=None, description="DOCX export file path")
    error_message: Optional[str] = Field(default=None, description="Error message if failed")
    metadata: dict = Field(default_factory=dict, description="Custom metadata")

    def to_dict(self) -> dict:
        """Convert to dictionary with proper serialization."""
        data = self.model_dump()
        data["created_at"] = self.created_at.isoformat() if self.created_at else None
        data["started_at"] = self.started_at.isoformat() if self.started_at else None
        data["stopped_at"] = self.stopped_at.isoformat() if self.stopped_at else None
        data["state"] = self.state.value
        data["audio_file"] = str(self.audio_file) if self.audio_file else None
        data["transcript_file"] = str(self.transcript_file) if self.transcript_file else None
        data["srt_file"] = str(self.srt_file) if self.srt_file else None
        data["json_file"] = str(self.json_file) if self.json_file else None
        data["docx_file"] = str(self.docx_file) if self.docx_file else None
        return data


class SessionManager:
    """Manages session lifecycle and storage."""

    def __init__(self, sessions_dir: Path):
        """Initialize session manager.

        Args:
            sessions_dir: Root directory for session storage
        """
        self.sessions_dir = Path(sessions_dir)
        self.sessions_dir.mkdir(parents=True, exist_ok=True)

    def create_session(self) -> SessionManifest:
        """Create a new recording session.

        Returns:
            SessionManifest: New session manifest
        """
        session_id = str(uuid4())
        session_dir = self.sessions_dir / session_id
        session_dir.mkdir(parents=True, exist_ok=True)

        manifest = SessionManifest(
            session_id=session_id,
            created_at=datetime.now(),
            audio_file=session_dir / "audio.wav",
        )

        self._save_manifest(manifest)
        return manifest

    def get_session(self, session_id: str) -> Optional[SessionManifest]:
        """Load session manifest by ID.

        Args:
            session_id: Session identifier

        Returns:
            SessionManifest or None if not found
        """
        manifest_file = self.sessions_dir / session_id / "manifest.json"
        if not manifest_file.exists():
            return None

        data = json.loads(manifest_file.read_text(encoding="utf-8"))
        return self._manifest_from_dict(data)

    def update_session(self, manifest: SessionManifest) -> None:
        """Update session manifest.

        Args:
            manifest: Updated session manifest
        """
        self._save_manifest(manifest)

    def list_sessions(self) -> list[SessionManifest]:
        """List all sessions.

        Returns:
            List of all SessionManifest objects
        """
        sessions = []
        for session_dir in self.sessions_dir.iterdir():
            if session_dir.is_dir():
                manifest = self.get_session(session_dir.name)
                if manifest:
                    sessions.append(manifest)
        return sorted(sessions, key=lambda m: m.created_at, reverse=True)

    def delete_session(self, session_id: str) -> None:
        """Delete a session and all its files.

        Args:
            session_id: Session identifier
        """
        session_dir = self.sessions_dir / session_id
        if session_dir.exists():
            import shutil

            shutil.rmtree(session_dir)

    def get_session_dir(self, session_id: str) -> Path:
        """Get session directory path.

        Args:
            session_id: Session identifier

        Returns:
            Path to session directory
        """
        return self.sessions_dir / session_id

    def _save_manifest(self, manifest: SessionManifest) -> None:
        """Save manifest to JSON file.

        Args:
            manifest: Session manifest to save
        """
        session_dir = self.sessions_dir / manifest.session_id
        session_dir.mkdir(parents=True, exist_ok=True)
        manifest_file = session_dir / "manifest.json"
        manifest_file.write_text(
            json.dumps(manifest.to_dict(), indent=2),
            encoding="utf-8",
        )

    @staticmethod
    def _manifest_from_dict(data: dict) -> SessionManifest:
        """Reconstruct manifest from dict.

        Args:
            data: Dictionary data

        Returns:
            SessionManifest object
        """
        if data.get("created_at"):
            data["created_at"] = datetime.fromisoformat(data["created_at"])
        if data.get("started_at"):
            data["started_at"] = datetime.fromisoformat(data["started_at"])
        if data.get("stopped_at"):
            data["stopped_at"] = datetime.fromisoformat(data["stopped_at"])
        if data.get("state"):
            data["state"] = SessionState(data["state"])
        if data.get("audio_file"):
            data["audio_file"] = Path(data["audio_file"])
        if data.get("transcript_file"):
            data["transcript_file"] = Path(data["transcript_file"])
        if data.get("srt_file"):
            data["srt_file"] = Path(data["srt_file"])
        if data.get("json_file"):
            data["json_file"] = Path(data["json_file"])
        if data.get("docx_file"):
            data["docx_file"] = Path(data["docx_file"])

        return SessionManifest(**data)
