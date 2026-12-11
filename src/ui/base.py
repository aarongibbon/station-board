"""The base classes every UI backend inherits from.

The controller decides *what* to show and *when*; a backend decides *how* to draw it.
Only modules in this package may import a UI toolkit.

A backend that leaves out an abstract method fails with a TypeError as soon as it is
created. Required attributes are set by the base __init__, so backends must call
super().__init__(...).

Each backend module also provides a module-level screen_size() -> (width, height),
used by main.py when the board dimensions are not configured.
"""

from abc import ABC, abstractmethod
from collections.abc import Callable, Sequence

from board_model import PlatformView


class PlatformDisplay(ABC):

    def __init__(self, platform_number: int) -> None:
        self.platform_number = platform_number

    @abstractmethod
    def show(self, view: PlatformView) -> None:
        """Draw view and make the platform visible (undoes hide)."""

    @abstractmethod
    def hide(self) -> None:
        """Blank the platform's service rows."""

    @abstractmethod
    def show_bottom_service(self, index: int) -> None:
        """Show the 2nd (index 0) or 3rd (index 1) service on the shared bottom line."""

    @abstractmethod
    def advance_scroll(self) -> None:
        """Move the calling-points text on by one step."""


class Display(ABC):

    def __init__(self, platform_displays: Sequence[PlatformDisplay]) -> None:
        self.platform_displays = platform_displays

    @abstractmethod
    def set_clock(self, text: str) -> None:
        """Show text as the clock."""

    @abstractmethod
    def after(self, ms: int, fn: Callable[..., object], *args: object) -> None:
        """Call fn(*args) once on the UI thread after ms milliseconds."""

    @abstractmethod
    def run(self) -> None:
        """Run the UI event loop. Blocks until the window closes."""
