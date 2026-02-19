"""System tray icon for Transcripter."""
import logging
import threading
from typing import Callable, Optional

from PIL import Image, ImageDraw
from pystray import Icon, Menu, MenuItem

logger = logging.getLogger(__name__)


def _make_icon(recording: bool = False, size: int = 64) -> Image.Image:
    """Create a tray icon image.

    Args:
        recording: If True, show red recording state; else green idle state
        size: Icon size in pixels

    Returns:
        PIL Image object
    """
    # Create transparent image
    icon = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(icon)

    if recording:
        # Recording state: red circle with pulse
        # Outer red circle
        outer_color = (220, 50, 50)
        draw.ellipse(
            [(size // 8, size // 8), (7 * size // 8, 7 * size // 8)],
            fill=outer_color,
            outline=outer_color,
        )

        # Inner lighter red dot (pulse effect)
        inner_color = (255, 120, 120)
        inset = size // 4
        draw.ellipse(
            [(inset, inset), (size - inset, size - inset)],
            fill=inner_color,
            outline=inner_color,
        )
    else:
        # Idle state: green circle
        idle_color = (60, 180, 60)
        draw.ellipse(
            [(size // 8, size // 8), (7 * size // 8, 7 * size // 8)],
            fill=idle_color,
            outline=idle_color,
        )

    return icon


class TrayIcon:
    """System tray icon with recording state and menu."""

    def __init__(
        self,
        on_start: Callable[[], None],
        on_stop: Callable[[], None],
        on_show_window: Callable[[], None],
        on_quit: Callable[[], None],
    ):
        """Initialize tray icon.

        Args:
            on_start: Callback for Start menu item
            on_stop: Callback for Stop menu item
            on_show_window: Callback for Show Window menu item
            on_quit: Callback for Quit menu item
        """
        self.on_start = on_start
        self.on_stop = on_stop
        self.on_show_window = on_show_window
        self.on_quit = on_quit

        self._recording = False
        self._icon: Optional[Icon] = None
        self._thread: Optional[threading.Thread] = None

    def start(self) -> None:
        """Start the tray icon in a daemon thread."""
        if self._thread and self._thread.is_alive():
            logger.warning("Tray icon already running")
            return

        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _run(self) -> None:
        """Main tray icon event loop (runs in daemon thread)."""
        try:
            # Create menu items
            menu = Menu(
                MenuItem(
                    "Start Recording",
                    lambda icon, item: self.on_start(),
                    default=False,
                ),
                MenuItem(
                    "Stop Recording",
                    lambda icon, item: self.on_stop(),
                    default=False,
                ),
                MenuItem(None),  # Separator
                MenuItem(
                    "Show Window",
                    lambda icon, item: self.on_show_window(),
                    default=False,
                ),
                MenuItem(None),  # Separator
                MenuItem(
                    "Quit",
                    lambda icon, item: self.on_quit(),
                    default=False,
                ),
            )

            # Create icon
            self._icon = Icon(
                name="Transcripter",
                icon=_make_icon(recording=False),
                menu=menu,
                title="Transcripter (Ready)",
            )

            # Run event loop
            self._icon.run()

        except Exception as e:
            logger.error(f"Tray icon error: {e}")

    def set_recording(self, recording: bool) -> None:
        """Update recording state and icon.

        Args:
            recording: If True, show recording icon; else show idle icon
        """
        self._recording = recording

        if self._icon:
            try:
                self._icon.icon = _make_icon(recording=recording)
                if recording:
                    self._icon.title = "Transcripter (Recording...)"
                else:
                    self._icon.title = "Transcripter (Ready)"
            except Exception as e:
                logger.warning(f"Failed to update tray icon: {e}")

    def quit(self) -> None:
        """Stop the tray icon."""
        if self._icon:
            try:
                self._icon.stop()
            except Exception as e:
                logger.warning(f"Error stopping tray icon: {e}")
