"""tkinter implementation of the ui.base display interface."""

import logging
import time
from collections.abc import Callable
import tkinter as tk
import tkinter.font as tkfont

from board_model import PlatformView
from ui.base import Display, PlatformDisplay
from ui.theme import (
    BASE_BOARD_WIDTH,
    BASE_PLATFORM_HEIGHT,
    BOARD_FONT,
    BOARD_FONT_COLOUR,
    BOARD_FONT_SIZE,
)

logger = logging.getLogger("station_board")

# Calling-points scroll: speed in pixels per second (times font_scale), and how long
# the text rests at the start before it begins to move.
SCROLL_PX_PER_SEC = 80
SCROLL_PAUSE_S = 2.0


def screen_size() -> tuple[int, int]:
    root = tk.Tk()
    root.withdraw()
    dimensions = (root.winfo_screenwidth(), root.winfo_screenheight())
    root.destroy()
    return dimensions


class ServiceRow:

    def __init__(self, root, font_scale: float = 1):

        root = root

        self.departureTimeText = tk.StringVar(root)
        self.destinationText = tk.StringVar(root)
        self.statusText = tk.StringVar(root)

        self.departureTime = tk.Label(
            root,
            textvariable=self.departureTimeText,
            width=5,
            fg=BOARD_FONT_COLOUR,
            bg="black",
            anchor="w",
            font=(BOARD_FONT, int(BOARD_FONT_SIZE * font_scale)),
        )
        self.departureTime.pack(side=tk.LEFT, padx=(0, 20))

        self.destination = tk.Label(
            root,
            textvariable=self.destinationText,
            fg=BOARD_FONT_COLOUR,
            bg="black",
            anchor="w",
            font=(BOARD_FONT, int(BOARD_FONT_SIZE * font_scale)),
        )
        self.destination.pack(side=tk.LEFT)

        self.status = tk.Label(
            root,
            textvariable=self.statusText,
            fg=BOARD_FONT_COLOUR,
            bg="black",
            anchor="e",
            font=(BOARD_FONT, int(BOARD_FONT_SIZE * font_scale)),
        )
        self.status.pack(side=tk.RIGHT)

    def update(self, departureTime, destination, status):
        self.departureTime.config(width=5)
        self.departureTimeText.set(departureTime)
        self.destinationText.set(destination)
        self.statusText.set(status)

    def setNoService(self):
        self.departureTime.config(width=10)
        self.departureTimeText.set("NO SERVICE")
        self.destinationText.set("")
        self.statusText.set("")


class TkDisplay(Display):

    def __init__(
        self,
        platforms: list[int],
        platform_board_width: int,
        platform_board_height: int,
    ) -> None:
        platform_count = len(platforms)
        station_board_width = platform_board_width
        station_board_height = platform_count * platform_board_height

        root = tk.Tk()
        root.overrideredirect(True)
        root.configure(background="black", cursor="none")
        root.geometry(f"{station_board_width}x{station_board_height}")
        root.attributes("-type", "dock")

        font_scale = min(
            station_board_width / BASE_BOARD_WIDTH,
            platform_board_height / BASE_PLATFORM_HEIGHT,
        )

        platform_displays = []
        for i, platform in enumerate(platforms):
            if i > 0:
                sep = tk.Frame(root, bg=BOARD_FONT_COLOUR, height=1)
                sep.pack(fill=tk.X)
            platform_displays.append(PlatformBoard(root, platform, font_scale))
        super().__init__(platform_displays)

        self.timeVar = tk.StringVar(root)
        timeText = tk.Label(
            root,
            textvariable=self.timeVar,
            fg=BOARD_FONT_COLOUR,
            bg="black",
            font=(BOARD_FONT, int(BOARD_FONT_SIZE * font_scale)),
        )
        timeText.pack(fill=tk.X)

        self.root = root

    def set_clock(self, text: str) -> None:
        self.timeVar.set(text)

    def after(self, ms: int, fn: Callable[..., object], *args: object) -> None:
        self.root.after(ms, fn, *args)

    def run(self) -> None:
        self.root.mainloop()


class PlatformBoard(PlatformDisplay):

    def __init__(self, root: tk.Misc, platform_number: int, font_scale: float = 1) -> None:
        super().__init__(platform_number)
        self.font_scale = font_scale
        screen = tk.Frame(root, background="black")
        screen.grid_propagate(False)
        screen.pack(fill=tk.BOTH, expand=1)
        screen.grid_columnconfigure(0, weight=1, uniform="col")
        screen.grid_columnconfigure(1, weight=7, uniform="col")
        for row in [0, 1, 2, 4]:
            screen.grid_rowconfigure(row, weight=1, uniform="row")
        screen.grid_rowconfigure(3, weight=0)

        platform_canvas = tk.Canvas(screen, bg="black", highlightthickness=0)
        platform_canvas.grid(row=0, column=0, rowspan=5, sticky="nesw")
        platform_canvas.bind(
            "<Configure>",
            lambda event: draw_platform_number(
                platform_number, platform_canvas, event, font_scale
            ),
        )

        self.root = screen
        self.rowA = tk.Frame(screen, bg="black")
        self.rowB = tk.Frame(screen, bg="black")
        self.num_carriages = 0
        self.rowC = tk.Canvas(screen, bg="black", highlightthickness=0)
        self.rowD = tk.Frame(screen, bg="black")
        self.rowE = tk.Frame(screen, bg="black")

        self.rowA.grid(row=0, column=1, sticky="nesw")
        self.rowB.grid(row=1, column=1, sticky="nesw")
        self.rowC.grid(row=2, column=1, sticky="nesw")
        self.rowC.bind(
            "<Configure>",
            lambda e: draw_carriages(self.rowC, self.num_carriages, e),
        )

        self.separator = tk.Canvas(screen, bg="black", height=1, highlightthickness=0)
        self.separator.grid(row=3, column=1, sticky="ew")
        self.separator.bind(
            "<Configure>", lambda e: draw_dotted_line(self.separator, e)
        )

        self.rowE.grid(row=4, column=1, sticky="nesw")
        self.rowD.grid(row=4, column=1, sticky="nesw")

        self.service1st = ServiceRow(self.rowA, font_scale=font_scale)
        self.service2nd = ServiceRow(self.rowD, font_scale=0.75 * font_scale)
        self.service3rd = ServiceRow(self.rowE, font_scale=0.75 * font_scale)

        self.rowB1text = tk.StringVar(screen)

        # rowD (2nd service) and rowE (3rd service) share one grid cell; the raised one is visible
        self.bottomServiceRows = [self.rowD, self.rowE]

        rowB1 = tk.Label(
            self.rowB,
            textvariable=self.rowB1text,
            fg=BOARD_FONT_COLOUR,
            bg="black",
            anchor="w",
            font=(BOARD_FONT, int(BOARD_FONT_SIZE * font_scale)),
        )
        rowB1.pack(side=tk.LEFT, padx=(0, int(20 * font_scale)))

        # Calling points are a canvas text item moved by whole pixels, so the scroll is
        # smooth (an Entry can only scroll by whole characters).
        self._calling_font = tkfont.Font(
            root=screen, family=BOARD_FONT, size=int(BOARD_FONT_SIZE * font_scale)
        )
        line_height = self._calling_font.metrics("linespace")
        self.rowB2 = tk.Canvas(
            self.rowB, bg="black", highlightthickness=0, height=line_height
        )
        # Fill the row's full height: a canvas only linespace tall clips glyphs that
        # reach past the font's stated ascent/descent.
        self.rowB2.pack(side=tk.LEFT, fill=tk.BOTH, expand=1)
        self._calling_mid_y = line_height // 2
        # Black rectangle behind the text, re-set every frame. The font's dots spill
        # outside the bounding box Tk works out from its metrics, so if only the text
        # moved, Tk would repaint just that box and leave stray dots behind. Touching
        # this rectangle makes Tk repaint the whole strip.
        self._calling_bg = self.rowB2.create_rectangle(
            0, 0, 0, 0, fill="black", width=0
        )
        self._calling_item = self.rowB2.create_text(
            0,
            self._calling_mid_y,
            text="",
            anchor="w",
            fill=BOARD_FONT_COLOUR,
            font=self._calling_font,
        )
        self.rowB2.bind("<Configure>", self._on_calling_resize)

        self._scroll_px_per_sec = SCROLL_PX_PER_SEC * font_scale
        self._calling_width = 0
        self._scroll_x = 0
        self._reset_scroll(origin=0, pause=SCROLL_PAUSE_S)

    def _on_calling_resize(self, event: tk.Event) -> None:
        self._calling_mid_y = event.height // 2
        self._place_calling_text(self._scroll_x)

    def _place_calling_text(self, x: int) -> None:
        self._scroll_x = x
        self.rowB2.coords(self._calling_item, x, self._calling_mid_y)
        self.rowB2.coords(
            self._calling_bg,
            0,
            0,
            self.rowB2.winfo_width(),
            self.rowB2.winfo_height(),
        )

    def _reset_scroll(self, origin: int, pause: float) -> None:
        """Start a scroll pass: rest at x=origin for pause seconds, then move left."""
        self._scroll_origin = origin
        self._scroll_pause = pause
        self._scroll_start = time.monotonic()

    def show_bottom_service(self, index: int) -> None:
        self.bottomServiceRows[index].tkraise()

    def advance_scroll(self) -> None:
        # Position comes from elapsed time, not a per-tick step, so a late tick
        # doesn't show as a stutter.
        canvas_width = self.rowB2.winfo_width()
        if self._calling_width <= canvas_width:
            x = 0  # fits (or empty): no need to scroll
        else:
            elapsed = time.monotonic() - self._scroll_start
            moving = max(0.0, elapsed - self._scroll_pause)
            x = round(self._scroll_origin - moving * self._scroll_px_per_sec)
            if x + self._calling_width < 0:
                # fully off the left edge: come back in from the right
                self._reset_scroll(origin=canvas_width, pause=0)
                x = canvas_width
        if x != self._scroll_x:
            self._place_calling_text(x)

    def _set_calling_points(self, text: str) -> None:
        self.rowB2.itemconfigure(self._calling_item, text=text)
        self._calling_width = self._calling_font.measure(text)
        self._place_calling_text(0)
        self._reset_scroll(origin=0, pause=SCROLL_PAUSE_S)

    def hide(self) -> None:
        self.rowA.grid_remove()
        self.rowB.grid_remove()
        self.rowC.grid_remove()
        self.rowD.grid_remove()
        self.rowE.grid_remove()

    def showRows(self):
        self.rowA.grid()
        self.rowB.grid()
        self.rowC.grid()
        self.rowD.grid()
        self.rowE.grid()

    def show(self, view: PlatformView) -> None:
        service_rows = (self.service1st, self.service2nd, self.service3rd)
        for service_row, line in zip(service_rows, view.services):
            if line is None:
                service_row.setNoService()
            else:
                service_row.update(line.departure_time, line.destination, line.status)

        if view.has_primary_service:
            self.rowB1text.set("Calling at:")
            self._set_calling_points(view.calling_points)

            if view.is_bus:
                # For bus services, display replacement service message in carriage area
                draw_bus_replacement_text(self.rowC, self.font_scale)
            else:
                # For train services, display carriages
                self.num_carriages = view.carriages
                draw_carriages(self.rowC, self.num_carriages)

            logger.info(
                f"Platform {self.platform_number} calling points set: {len(view.calling_points)} chars, {self._calling_width}px, canvas width={self.rowB2.winfo_width()}"
            )
        else:
            self.rowB1text.set("")
            self._set_calling_points("")
            self.rowC.delete("all")

        self.showRows()


def draw_platform_number(
    platform_number, platform_canvas, event: tk.Event, font_scale: float = 1
):
    platform_canvas.delete("all")
    w = event.width
    h = event.height
    margin = max(1, int(8 * font_scale))

    # dotted border around the whole platform area
    platform_canvas.create_rectangle(
        margin, margin, w - margin, h - margin, outline=BOARD_FONT_COLOUR, dash=(1, 3)
    )

    # "Plat" label in the top third
    platform_canvas.create_text(
        w // 2,
        h // 3,
        text="Plat",
        fill=BOARD_FONT_COLOUR,
        font=(BOARD_FONT, int(BOARD_FONT_SIZE * font_scale)),
    )

    # platform number filling the bottom two thirds
    platform_canvas.create_text(
        w // 2,
        h // 3 + h // 3,
        text=str(platform_number),
        fill=BOARD_FONT_COLOUR,
        font=(BOARD_FONT, int(BOARD_FONT_SIZE * 2 * font_scale)),
    )


def draw_dotted_line(canvas, event):
    canvas.delete("all")
    canvas.create_line(0, 0, event.width, 0, fill=BOARD_FONT_COLOUR, dash=(1, 3))


def draw_carriages(canvas, num_carriages, event=None):
    canvas.delete("all")
    h = event.height if event else canvas.winfo_height()
    if h <= 1:
        return
    margin = h // 4
    carriage_height = h - margin
    carriage_width = carriage_height * 1.25
    triangle_width = carriage_height // 2

    if not num_carriages:
        canvas.create_text(
            0,
            carriage_height // 2,
            text="Carriage data not available",
            fill=BOARD_FONT_COLOUR,
            font=(BOARD_FONT, BOARD_FONT_SIZE),
            anchor="w",
        )
        return

    draw_canvas_triangle(canvas, triangle_width, carriage_height)

    for i in range(num_carriages):
        x = triangle_width + i * carriage_width
        canvas.create_rectangle(
            x,
            0,
            x + carriage_width,
            carriage_height,
            outline=BOARD_FONT_COLOUR,
            width=1,
            dash=(1, 3),
        )


def draw_canvas_triangle(canvas, width, height):
    """Draw a right-angled triangle on a canvas with a dot-matrix style.
    Right angle at bottom-right, vertical edge on the right, base on the bottom."""
    # filled triangle with stipple dot-matrix pattern
    canvas.create_polygon(
        width,
        0,
        width,
        height,
        0,
        height,
        outline=BOARD_FONT_COLOUR,
        fill=BOARD_FONT_COLOUR,
        stipple="gray25",
        width=1,
        dash=(1, 3),
    )


def draw_bus_replacement_text(canvas, font_scale: float = 1):
    """Display 'This is a rail replacement service.' text on canvas."""
    canvas.delete("all")
    h = canvas.winfo_height()
    w = canvas.winfo_width()
    if h <= 1 or w <= 1:
        return
    canvas.create_text(
        w // 2,
        h // 2,
        text="This is a rail replacement service.",
        fill=BOARD_FONT_COLOUR,
        font=(BOARD_FONT, int(BOARD_FONT_SIZE * font_scale)),
    )
