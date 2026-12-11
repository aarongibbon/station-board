"""What a platform board should show, built from raw API services. No UI toolkit imports."""

import json
import logging
from dataclasses import dataclass

logger = logging.getLogger("station_board")

SERVICES_PER_PLATFORM = 3


@dataclass(frozen=True)
class ServiceLine:
    departure_time: str
    destination: str
    status: str


@dataclass(frozen=True)
class PlatformView:
    """Everything a display needs to draw one platform.

    services always has SERVICES_PER_PLATFORM entries; None means "NO SERVICE".
    calling_points, carriages and is_bus describe the primary (first) service and are
    empty/0/False when there is no primary service.
    """

    platform_number: int
    services: tuple[ServiceLine | None, ...]
    calling_points: str
    carriages: int
    is_bus: bool

    @property
    def has_primary_service(self) -> bool:
        return self.services[0] is not None


def extractDataFromService(service: dict) -> dict:
    """
    Extract all relevant data from a service object.

    Returns:
        dict: Service data including departure time, destination, status,
              carriages, operator, and calling points
    """
    return {
        "departureTime": service["std"],
        "destination": service["destination"][0]["locationName"],
        "status": service["etd"],
        "carriages": service.get("length", 0),
        "operator": service.get("operator", "Unknown"),
        "callingPoints": service.get("subsequentCallingPoints", [{}])[0].get(
            "callingPoint", []
        ),
        "serviceType": service.get("serviceType"),
        "isBusService": service.get("isBusService", False),
    }


def generateCallingPointsString(callingPoints: list[dict]) -> str:
    callingPointsInfo = [
        f"{callingPoint['locationName']} ({callingPoint['st']})"
        for callingPoint in callingPoints
    ]
    if len(callingPointsInfo) == 1:
        return callingPointsInfo[0]
    else:
        return (
            ", ".join(callingPointsInfo[:-1]) + " and " + callingPointsInfo[-1] + "."
        )


def build_platform_view(platform_number: int, services: list[dict]) -> PlatformView:
    """Build the PlatformView for the first SERVICES_PER_PLATFORM services.

    A service that raises IndexError while being read is shown as NO SERVICE
    (matching the previous process_service behaviour).
    """
    lines: list[ServiceLine | None] = []
    primary: dict | None = None
    calling_points = ""

    for service_index in range(SERVICES_PER_PLATFORM):
        try:
            data = extractDataFromService(services[service_index])
            logger.info(
                f"Extracted data for service {service_index + 1}: {json.dumps(data)}"
            )
            line = ServiceLine(
                data["departureTime"], data["destination"], data["status"]
            )
            # Special handling for primary service (index 0)
            if service_index == 0:
                calling_points = generateCallingPointsString(data["callingPoints"])
                primary = data
        except IndexError:
            logger.info(f"No service {service_index + 1} available")
            line = None
        lines.append(line)

    return PlatformView(
        platform_number=platform_number,
        services=tuple(lines),
        calling_points=calling_points if primary else "",
        carriages=primary["carriages"] if primary else 0,
        is_bus=primary["isBusService"] if primary else False,
    )
