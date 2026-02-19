"""Tkinter GUI for real-time transcription."""
import logging
import queue
import threading
from pathlib import Path
from tkinter import Listbox, PanedWindow, Scrollbar, Text, Toplevel, scrolledtext
from tkinter import simpledialog, ttk
from typing import Optional

import tkinter as tk

from transcripter.config.settings import TranscripterSettings
from transcripter.pipeline.realtime import RealtimePipeline
from transcripter.session.manager import SessionManager
from transcripter.stt.engine import STTEngine
from transcripter.stt.models import TranscriptSegment
from transcripter.ui.tray import TrayIcon

logger = logging.getLogger(__name__)

# Theme palettes
DARK = {
    "bg": "#1e1e1e",
    "fg": "#d4d4d4",
    "btn_bg": "#3c3c3c",
    "accent": "#007acc",
    "text_bg": "#252526",
    "sidebar_bg": "#2d2d30",
}

LIGHT = {
    "bg": "#f3f3f3",
    "fg": "#1e1e1e",
    "btn_bg": "#e8e8e8",
    "accent": "#0066cc",
    "text_bg": "#ffffff",
    "sidebar_bg": "#e0e0e0",
}


class TranscripterGUI:
    """Main GUI window for Transcripter."""

    def __init__(self, settings: TranscripterSettings):
        """Initialize GUI.

        Args:
            settings: TranscripterSettings object
        """
        self.settings = settings
        self.session_manager = SessionManager(settings.sessions_dir)
        self._stt_engine: Optional[STTEngine] = None
        self._pipeline: Optional[RealtimePipeline] = None
        self._is_recording = False

        # Result queue for live transcript updates
        self.result_queue: queue.Queue = queue.Queue()

        # Create root window
        self.root = tk.Tk()
        self.root.title("Transcripter")
        self.root.geometry("1000x600")

        # Select theme
        self.theme = DARK if settings.dark_mode else LIGHT

        # Build UI
        self._build_ui()
        self._apply_theme()

        # Tray icon
        self.tray = TrayIcon(
            on_start=lambda: self.root.after(0, self._start_recording),
            on_stop=lambda: self.root.after(0, self._stop_recording),
            on_show_window=lambda: self.root.after(0, self._show_window),
            on_quit=lambda: self.root.after(0, self.root.quit),
        )

        # Handle window close
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_ui(self) -> None:
        """Build UI layout."""
        # Top bar
        top_frame = tk.Frame(self.root)
        top_frame.pack(side=tk.TOP, fill=tk.X, padx=5, pady=5)

        # Status label
        self.status_label = tk.Label(top_frame, text="Ready")
        self.status_label.pack(side=tk.LEFT, padx=5)

        # Settings button
        settings_btn = tk.Button(top_frame, text="Settings", command=self._open_settings)
        settings_btn.pack(side=tk.RIGHT, padx=5)

        # Record button
        self.record_btn = tk.Button(
            top_frame,
            text="Start Recording",
            command=self._toggle_recording,
            font=("Arial", 10, "bold"),
        )
        self.record_btn.pack(side=tk.RIGHT, padx=5)

        # Main content: PanedWindow with sidebar and transcript
        paned = PanedWindow(self.root, orient=tk.HORIZONTAL, sashwidth=5)
        paned.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # Sidebar: sessions listbox
        sidebar_frame = tk.Frame(self.root)
        sidebar_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=False)

        # Sessions label
        sessions_label = tk.Label(sidebar_frame, text="Sessions", font=("Arial", 10, "bold"))
        sessions_label.pack(padx=5, pady=5)

        # Sessions listbox
        self.sessions_listbox = Listbox(sidebar_frame, width=20, height=20)
        self.sessions_listbox.pack(padx=5, pady=5, fill=tk.BOTH, expand=True)
        self.sessions_listbox.bind("<<ListboxSelect>>", lambda e: self._on_session_select())

        # Add to paned window
        paned.add(sidebar_frame)

        # Transcript area: ScrolledText
        transcript_frame = tk.Frame(self.root)
        self.transcript_text = scrolledtext.ScrolledText(
            transcript_frame, wrap=tk.WORD, font=("Courier", 10)
        )
        self.transcript_text.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # Make read-only until we add text
        self.transcript_text.config(state=tk.DISABLED)

        paned.add(transcript_frame)

        # Configure scrolled text tag for normal text
        self.transcript_text.tag_configure("NORMAL", foreground=self.theme["fg"])

        # Load sessions
        self._refresh_session_list()

    def _apply_theme(self) -> None:
        """Apply theme to all widgets."""
        self.root.config(bg=self.theme["bg"])

        # Apply to all widgets (simplified)
        for widget in self.root.winfo_children():
            self._apply_theme_recursive(widget)

        # Apply to transcript text
        self.transcript_text.config(
            bg=self.theme["text_bg"],
            fg=self.theme["fg"],
            insertbackground=self.theme["fg"],
        )

    def _apply_theme_recursive(self, widget) -> None:
        """Recursively apply theme to widget and children."""
        try:
            widget_type = type(widget).__name__

            if isinstance(widget, tk.Label):
                widget.config(bg=self.theme["bg"], fg=self.theme["fg"])
            elif isinstance(widget, tk.Button):
                widget.config(bg=self.theme["btn_bg"], fg=self.theme["fg"])
            elif isinstance(widget, tk.Frame):
                widget.config(bg=self.theme["bg"])
            elif isinstance(widget, Listbox):
                widget.config(bg=self.theme["text_bg"], fg=self.theme["fg"])

            # Recurse
            for child in widget.winfo_children():
                self._apply_theme_recursive(child)
        except Exception:
            pass

    def _toggle_recording(self) -> None:
        """Toggle recording on/off."""
        if self._is_recording:
            self._stop_recording()
        else:
            self._start_recording()

    def _start_recording(self) -> None:
        """Start recording in background thread."""
        if self._is_recording:
            return

        # Spawn daemon thread to avoid blocking GUI
        worker = threading.Thread(target=self._start_recording_worker, daemon=True)
        worker.start()

    def _start_recording_worker(self) -> None:
        """Worker thread for starting recording."""
        try:
            # Load STT engine if not loaded
            if self._stt_engine is None:
                self._stt_engine = STTEngine(
                    model_name=self.settings.model_size,
                    compute_type=self.settings.compute_type,
                    models_dir=self.settings.models_dir,
                )

            # Create and start pipeline
            self._pipeline = RealtimePipeline(
                self.session_manager,
                self._stt_engine,
                aggressiveness=2,
                result_queue=self.result_queue,
            )

            session_id = self._pipeline.start()
            logger.info(f"Recording started: {session_id}")

            # Signal main thread
            self.root.after(0, self._on_recording_started)

        except Exception as e:
            logger.error(f"Failed to start recording: {e}")
            self.root.after(0, lambda: self.status_label.config(text=f"Error: {e}"))

    def _on_recording_started(self) -> None:
        """Called on main thread when recording started."""
        self._is_recording = True
        self.record_btn.config(text="Stop Recording", bg="#dc3545")
        self.status_label.config(text="Recording...", fg="#dc3545")

        # Update tray
        self.tray.set_recording(True)

        # Clear transcript
        self.transcript_text.config(state=tk.NORMAL)
        self.transcript_text.delete("1.0", tk.END)
        self.transcript_text.config(state=tk.DISABLED)

        # Start polling results
        self._poll_results()

    def _stop_recording(self) -> None:
        """Stop recording in background thread."""
        if not self._is_recording:
            return

        worker = threading.Thread(target=self._stop_recording_worker, daemon=True)
        worker.start()

    def _stop_recording_worker(self) -> None:
        """Worker thread for stopping recording."""
        try:
            if self._pipeline:
                self._pipeline.stop()
                logger.info("Recording stopped")

            # Signal main thread
            self.root.after(0, self._on_recording_stopped)

        except Exception as e:
            logger.error(f"Failed to stop recording: {e}")

    def _on_recording_stopped(self) -> None:
        """Called on main thread when recording stopped."""
        self._is_recording = False
        self.record_btn.config(text="Start Recording", bg=self.theme["btn_bg"])
        self.status_label.config(text="Processing...", fg=self.theme["fg"])

        # Update tray
        self.tray.set_recording(False)

        # Drain final results
        self._drain_final_results()

        # Update session list
        self._refresh_session_list()

        # Done
        self.status_label.config(text="Ready", fg=self.theme["fg"])

    def _poll_results(self) -> None:
        """Poll result queue and update transcript."""
        if not self._is_recording:
            return

        # Drain queue
        while True:
            try:
                segment = self.result_queue.get_nowait()
                self._append_transcript(segment)
            except queue.Empty:
                break

        # Schedule next poll
        if self._is_recording:
            self.root.after(50, self._poll_results)

    def _drain_final_results(self) -> None:
        """Drain remaining results from queue after recording stops."""
        while True:
            try:
                segment = self.result_queue.get_nowait()
                self._append_transcript(segment)
            except queue.Empty:
                break

    def _append_transcript(self, segment: TranscriptSegment) -> None:
        """Append segment to transcript display.

        Args:
            segment: TranscriptSegment to display
        """
        self.transcript_text.config(state=tk.NORMAL)
        self.transcript_text.insert(
            tk.END, f"[{segment.start:.1f}s] {segment.text}\n", "NORMAL"
        )
        self.transcript_text.see(tk.END)
        self.transcript_text.config(state=tk.DISABLED)

    def _refresh_session_list(self) -> None:
        """Refresh sessions listbox."""
        self.sessions_listbox.delete(0, tk.END)

        sessions = self.session_manager.list_sessions()
        for manifest in sessions:
            session_id = manifest.session_id[:12] + "..."
            self.sessions_listbox.insert(tk.END, session_id)

    def _on_session_select(self) -> None:
        """Load selected session into transcript view."""
        try:
            selection = self.sessions_listbox.curselection()
            if not selection:
                return

            sessions = self.session_manager.list_sessions()
            manifest = sessions[selection[0]]

            # Load transcript.txt if it exists
            transcript_file = manifest.audio_file.parent / "transcript.txt"
            if transcript_file.exists():
                content = transcript_file.read_text(encoding="utf-8")
                self.transcript_text.config(state=tk.NORMAL)
                self.transcript_text.delete("1.0", tk.END)
                self.transcript_text.insert("1.0", content, "NORMAL")
                self.transcript_text.config(state=tk.DISABLED)

        except Exception as e:
            logger.error(f"Failed to load session: {e}")

    def _open_settings(self) -> None:
        """Open settings dialog."""
        dialog = Toplevel(self.root)
        dialog.title("Settings")
        dialog.geometry("400x250")
        dialog.transient(self.root)
        dialog.grab_set()

        # Apply theme
        dialog.config(bg=self.theme["bg"], fg=self.theme["fg"])

        # Model selection
        model_frame = tk.Frame(dialog, bg=self.theme["bg"], fg=self.theme["fg"])
        model_frame.pack(padx=10, pady=10, fill=tk.X)

        tk.Label(
            model_frame, text="Model Size:", bg=self.theme["bg"], fg=self.theme["fg"]
        ).pack(anchor=tk.W)

        model_var = tk.StringVar(value=self.settings.model_size)
        model_combo = ttk.Combobox(
            model_frame,
            textvariable=model_var,
            values=["tiny.en", "base.en", "small.en", "medium.en"],
            state="readonly",
        )
        model_combo.pack(fill=tk.X, pady=5)

        # Output formats
        formats_frame = tk.Frame(dialog, bg=self.theme["bg"], fg=self.theme["fg"])
        formats_frame.pack(padx=10, pady=10, fill=tk.X)

        tk.Label(
            formats_frame, text="Output Formats:", bg=self.theme["bg"], fg=self.theme["fg"]
        ).pack(anchor=tk.W)

        formats_var = tk.StringVar(value=", ".join(self.settings.output_formats))
        formats_entry = tk.Entry(formats_frame)
        formats_entry.insert(0, ", ".join(self.settings.output_formats))
        formats_entry.pack(fill=tk.X, pady=5)

        # Dark mode checkbox
        dark_var = tk.BooleanVar(value=self.settings.dark_mode)
        dark_check = tk.Checkbutton(
            dialog,
            text="Dark Mode",
            variable=dark_var,
            bg=self.theme["bg"],
            fg=self.theme["fg"],
            selectcolor=self.theme["bg"],
        )
        dark_check.pack(padx=10, pady=5, anchor=tk.W)

        # Save button
        def save_settings() -> None:
            self.settings.model_size = model_var.get()
            self.settings.dark_mode = dark_var.get()

            # Parse formats
            formats_str = formats_entry.get()
            self.settings.output_formats = [f.strip() for f in formats_str.split(",")]

            self.settings.save()

            # Reset engine to reload model
            self._stt_engine = None

            dialog.destroy()

        save_btn = tk.Button(
            dialog,
            text="Save",
            command=save_settings,
            bg=self.theme["btn_bg"],
            fg=self.theme["fg"],
        )
        save_btn.pack(padx=10, pady=10)

    def _show_window(self) -> None:
        """Show and focus window."""
        self.root.deiconify()
        self.root.lift()
        self.root.focus()

    def _on_close(self) -> None:
        """Handle window close."""
        if self._is_recording:
            self._stop_recording_worker()

        self.tray.quit()
        self.root.destroy()

    def run(self) -> None:
        """Start the GUI event loop."""
        # Start tray icon
        self.tray.start()

        # Run main loop
        self.root.mainloop()
