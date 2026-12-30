"""Decides what each platform shows and when. Talks to the display only through ui.base.

Imports ui.base (the abstract interface) but never a UI toolkit or a concrete backend.
"""

import logging
from datetime import datetime

from board_data import ServiceSource, returnServicesForPlatform
from board_model import build_platform_view
from ui.base import Display, PlatformDisplay

logger = logging.getLogger("station_board")

REFRESH_MS = 15000
BLANK_MS = 500
SWITCH_BOTTOM_SERVICE_MS = 3000
SCROLL_MS = 20  # tk backend scrolls by pixels, based on time; this only sets the frame rate
CLOCK_MS = 500


class BoardController:

    def __init__(self, source: ServiceSource, display: Display) -> None:
        self.source = source
        self.display = display
        self._current_services: dict[int, list[dict]] = {
            platform_display.platform_number: []
            for platform_display in display.platform_displays
        }
        self._bottom_service_index = 0

    def start(self) -> None:
        for platform_display in self.display.platform_displays:
            platform_display.show_bottom_service(self._bottom_service_index)
        self.display.after(SWITCH_BOTTOM_SERVICE_MS, self.switchBottomService)
        self.display.after(SCROLL_MS, self.scrollText)
        self.display.after(CLOCK_MS, self.updateClock)
        self.updateBoards()
        self.display.run()

    def updateBoards(self) -> None:
        station_data = self.source.fetch()
        for platform_display in self.display.platform_displays:
            self.setServices(
                platform_display,
                returnServicesForPlatform(
                    station_data, platform_display.platform_number
                ),
            )
        self.display.after(REFRESH_MS, self.updateBoards)

    def setServices(
        self, platform_display: PlatformDisplay, services: list[dict]
    ) -> None:
        """
        Hide the platform and show the new services after a short delay, simulating a
        momentary blank screen on a change of service without halting the rest of the program.
        """
        current_services = self._current_services[platform_display.platform_number]

        # If services is [] (no services) and current_services is [], it could be that the app
        # has just started up and its late at night (so no further services). We still want
        # want to set data in this scenario to display NO SERVICE.
        if services == [] and current_services == []:
            self.showServices(platform_display, services)
        elif services[:3] == current_services:
            logger.info(f"No change in services, not updating display")
        else:
            platform_display.hide()
            self.display.after(
                BLANK_MS, self.showServices, platform_display, services
            )

    def showServices(
        self, platform_display: PlatformDisplay, services: list[dict]
    ) -> None:
        platform = platform_display.platform_number
        platform_display.show(build_platform_view(platform, services))
        self._current_services[platform] = services[:3]

    def switchBottomService(self) -> None:
        self._bottom_service_index = 1 - self._bottom_service_index
        for platform_display in self.display.platform_displays:
            platform_display.show_bottom_service(self._bottom_service_index)
        self.display.after(SWITCH_BOTTOM_SERVICE_MS, self.switchBottomService)

    def scrollText(self) -> None:
        logger.debug("scrollText callback running")
        try:
            for platform_display in self.display.platform_displays:
                platform_display.advance_scroll()
        except Exception:
            logger.exception("scrollText failed")
            raise
        self.display.after(SCROLL_MS, self.scrollText)

    def updateClock(self) -> None:
        self.display.set_clock(datetime.now().strftime("%H:%M:%S"))
        self.display.after(CLOCK_MS, self.updateClock)
