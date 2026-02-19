"""Command-line interface for Transcripter."""
import ctypes
import logging
import os
import sys
from pathlib import Path
from typing import Optional

import click
from rich.console import Console
from rich.logging import RichHandler
from rich.panel import Panel
from rich.table import Table

from transcripter.capture.audio import AudioCapture
from transcripter.config import TranscripterSettings
from transcripter.output import TranscriptWriter
from transcripter.pipeline import BatchPipeline
from transcripter.session import SessionManager
from transcripter.stt import STTEngine

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format="%(message)s",
    handlers=[RichHandler(rich_tracebacks=True)],
)
logger = logging.getLogger(__name__)

console = Console()


def show_consent_dialog() -> bool:
    """Show privacy consent dialog.

    Returns:
        True if user consents, False otherwise
    """
    message = """
[bold cyan]Transcripter Privacy Notice[/bold cyan]

This application:
- Records system audio locally to your machine
- Performs speech-to-text conversion locally (no data sent to cloud)
- Stores all files in: %APPDATA%\\Transcripter\\sessions
- Does not collect any analytics or telemetry

Your consent is required to proceed.
    """

    console.print(Panel(message, border_style="cyan"))
    consent = console.input("[bold yellow]Do you consent? (yes/no): [/bold yellow]")
    return consent.lower() in ("yes", "y")


@click.group()
def cli() -> None:
    """Transcripter: Local audio recording and speech-to-text."""
    # Set DPI awareness for Windows
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        pass


@cli.command()
def setup() -> None:
    """Initial setup and configuration."""
    console.print("[bold cyan]Transcripter Setup[/bold cyan]\n")

    # Check consent
    if not show_consent_dialog():
        console.print("[red]Setup cancelled[/red]")
        return

    settings = TranscripterSettings.load_or_create()
    settings.consent_given = True
    settings.ensure_directories()
    settings.save()

    console.print("\n[bold green]OK[/bold green] Consent recorded")

    # Download model
    console.print("\n[yellow]Downloading Whisper model...[/yellow]")
    try:
        stt_engine = STTEngine(
            model_name=settings.model_size,
            compute_type=settings.compute_type,
            models_dir=settings.models_dir,
        )
        console.print(f"[bold green]OK[/bold green] Model {settings.model_size} ready")
    except Exception as e:
        console.print(f"[red]FAILED[/red] Model download failed: {e}")
        return

    # Test audio device
    console.print("\n[yellow]Checking audio devices...[/yellow]")
    device_idx = AudioCapture.find_loopback_device()
    if device_idx is not None:
        console.print(f"[bold green]OK[/bold green] WASAPI loopback found")
    else:
        console.print(
            "[yellow]WARNING[/yellow] No WASAPI loopback found. "
            "Enable Stereo Mix in Sound Settings (admin) or install VB-Audio Virtual Cable."
        )

    console.print("\n[bold green]Setup complete![/bold green]")
    console.print(f"Sessions: {settings.sessions_dir}")
    console.print(f"Models: {settings.models_dir}")


@cli.command()
@click.option(
    "--duration",
    type=float,
    default=None,
    help="Recording duration in seconds (leave empty for manual stop)",
)
def record(duration: Optional[float]) -> None:
    """Record system audio."""
    settings = TranscripterSettings.load_or_create()

    if not settings.consent_given:
        console.print("[red]Consent required. Run 'transcripter setup' first.[/red]")
        return

    console.print("[bold cyan]Starting audio recording...[/bold cyan]\n")

    session_manager = SessionManager(settings.sessions_dir)
    stt_engine = STTEngine(
        model_name=settings.model_size,
        compute_type=settings.compute_type,
        models_dir=settings.models_dir,
    )

    pipeline = BatchPipeline(session_manager, stt_engine)

    try:
        session_id, result = pipeline.record_and_transcribe(
            duration_seconds=duration,
            auto_delete_audio=settings.auto_delete_audio,
        )

        # Write output files
        session_dir = session_manager.get_session_dir(session_id)
        writer = TranscriptWriter(session_dir)
        writer.write_all(result, formats=settings.output_formats)

        console.print("\n[bold green]OK Transcription complete[/bold green]")
        console.print(f"\nSession ID: {session_id}")
        console.print(f"Output directory: {session_dir}")
        console.print(f"Text preview: {result.text[:200]}...")

    except Exception as e:
        console.print(f"[red]ERROR: {e}[/red]")
        sys.exit(1)


@cli.command()
@click.argument("session_id")
def transcribe(session_id: str) -> None:
    """Transcribe an existing audio file."""
    settings = TranscripterSettings.load_or_create()
    session_manager = SessionManager(settings.sessions_dir)

    manifest = session_manager.get_session(session_id)
    if not manifest or not manifest.audio_file.exists():
        console.print(f"[red]Session {session_id} not found[/red]")
        return

    console.print(f"[yellow]Transcribing {manifest.audio_file}...[/yellow]\n")

    stt_engine = STTEngine(
        model_name=settings.model_size,
        compute_type=settings.compute_type,
        models_dir=settings.models_dir,
    )

    pipeline = BatchPipeline(session_manager, stt_engine)

    try:
        result = pipeline.transcribe_only(manifest.audio_file, session_id)

        # Write output files
        session_dir = session_manager.get_session_dir(session_id)
        writer = TranscriptWriter(session_dir)
        writer.write_all(result, formats=settings.output_formats)

        console.print("[bold green]OK Transcription complete[/bold green]")
        console.print(f"Text preview: {result.text[:200]}...")

    except Exception as e:
        console.print(f"[red]ERROR: {e}[/red]")
        sys.exit(1)


@cli.command()
def list() -> None:
    """List all sessions."""
    settings = TranscripterSettings.load_or_create()
    session_manager = SessionManager(settings.sessions_dir)

    sessions = session_manager.list_sessions()

    if not sessions:
        console.print("[yellow]No sessions found[/yellow]")
        return

    table = Table(title="Sessions")
    table.add_column("Session ID")
    table.add_column("Created")
    table.add_column("State")
    table.add_column("Duration")

    for manifest in sessions:
        duration = ""
        if manifest.started_at and manifest.stopped_at:
            delta = manifest.stopped_at - manifest.started_at
            duration = f"{delta.total_seconds():.1f}s"

        table.add_row(
            manifest.session_id[:12] + "...",
            manifest.created_at.strftime("%Y-%m-%d %H:%M"),
            manifest.state.value,
            duration,
        )

    console.print(table)


@cli.command()
@click.argument("session_id")
def open_session(session_id: str) -> None:
    """Open session directory in explorer."""
    settings = TranscripterSettings.load_or_create()
    session_manager = SessionManager(settings.sessions_dir)

    session_dir = session_manager.get_session_dir(session_id)
    if not session_dir.exists():
        console.print(f"[red]Session {session_id} not found[/red]")
        return

    try:
        if sys.platform == "win32":
            os.startfile(session_dir)
        elif sys.platform == "darwin":
            os.system(f"open '{session_dir}'")
        else:
            os.system(f"xdg-open '{session_dir}'")

        console.print(f"[green]OK Opened {session_dir}[/green]")
    except Exception as e:
        console.print(f"[red]ERROR Failed to open: {e}[/red]")


@cli.command()
def devices() -> None:
    """List available audio devices."""
    console.print("[bold cyan]Audio Devices[/bold cyan]\n")

    devices = AudioCapture.list_devices()
    table = Table()
    table.add_column("ID", style="cyan")
    table.add_column("Name")
    table.add_column("Channels", justify="right")
    table.add_column("Sample Rate", justify="right")

    for i, device in enumerate(devices):
        table.add_row(
            str(i),
            device.get("name", ""),
            str(device.get("max_input_channels", 0)),
            str(device.get("default_samplerate", 0)),
        )

    console.print(table)

    loopback_idx = AudioCapture.find_loopback_device()
    if loopback_idx is not None:
        console.print(f"\n[bold green]OK[/bold green] Loopback device: {loopback_idx}")
    else:
        console.print("[yellow]WARNING[/yellow] No loopback device found")


@cli.command()
@click.option(
    "--model",
    type=click.Choice(["tiny.en", "base.en", "small.en", "medium.en"]),
    default="base.en",
    help="Model size",
)
def config(model: str) -> None:
    """Configure settings."""
    settings = TranscripterSettings.load_or_create()
    settings.model_size = model
    settings.save()

    console.print(f"[green]OK[/green] Model set to: {model}")


@cli.command()
def gui() -> None:
    """Launch the graphical interface."""
    from transcripter.ui.gui import TranscripterGUI

    settings = TranscripterSettings.load_or_create()

    if not settings.consent_given:
        console.print("[red]Consent required. Run 'transcripter setup' first.[/red]")
        return

    app = TranscripterGUI(settings)
    app.run()


def main() -> None:
    """Main CLI entry point."""
    if __name__ == "__main__":
        # Multiprocessing support for PyInstaller
        import multiprocessing

        multiprocessing.freeze_support()
        cli()


if __name__ == "__main__":
    cli()
