"""Fetch station services (live or test data) and split them by platform. No UI toolkit imports."""

import json
import logging
import os

from platform_fallback import apply_platform_fallback
from trains import TrainApi

logger = logging.getLogger("station_board")


class ServiceSource:

    def __init__(
        self,
        station: str,
        api_token: str,
        platform_fallback: dict | None = None,
        test: bool = False,
    ) -> None:
        self.station = station
        self.test = test
        self.platform_fallback = platform_fallback or {
            "enabled": False,
            "rules": [],
        }
        self._platform_fallback_logged_notes = {}
        self.trainApi = TrainApi(api_token)

    def fetch(self) -> list[dict]:
        """Return all services for the station, with the platform fallback applied."""
        if self.test:
            logger.info("Loading test data")
            with open(
                os.path.dirname(__file__) + "/../data/test_data.json", "r"
            ) as json_file:
                station_data = json.load(json_file)
            logger.info(f"Loaded {len(station_data)} services from test data")
        else:
            logger.info(f"Fetching live data for station: {self.station}")
            try:
                response = self.trainApi.getStationArrivalsDepartures(self.station)
                logger.info(f"API response keys: {list(response.keys())}")
                train_services = response.get("trainServices", [])
                bus_services = response.get("busServices", [])
                # Mark bus services so we can identify them later
                for bus_service in bus_services:
                    bus_service["isBusService"] = True
                station_data = train_services + bus_services
                logger.info(
                    f"Received {len(train_services)} train services and {len(bus_services)} bus services from API"
                )
            except Exception as e:
                logger.error(f"Error fetching station data: {e}")
                station_data = []

        apply_platform_fallback(
            station_data,
            self.platform_fallback,
            logger,
            self._platform_fallback_logged_notes,
        )
        return station_data


def returnServicesForPlatform(stationServices: list[dict], platform: int) -> list[dict]:
    return [
        service
        for service in stationServices
        if service.get("platform", "") == str(platform)
    ]
