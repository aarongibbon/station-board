import argparse

from _version import __version__
from board_controller import BoardController
from board_data import ServiceSource
from config import (
    DEFAULT_PLATFORMS,
    loadConfig,
    validate_platforms,
    validate_positive_dimension,
)
from logger import configure_logger
from platform_fallback import validate_platform_fallback_config
from ui.tk_display import TkDisplay, screen_size

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("-t", "--test", action="store_true")
    parser.add_argument("--version", action="version", version=f"{__version__}")
    args = parser.parse_args()

    # Configure logger at application startup
    logger = configure_logger()
    logger.info("Starting station-board application")

    config = loadConfig()
    station = config["stationCode"]
    logger.info(f"Loaded configuration from config.json for station: {station}")
    logger.debug(f"Configuration keys loaded: {sorted(config.keys())}")
    platforms = config.get("platforms", DEFAULT_PLATFORMS)
    validate_platforms(platforms)
    logger.info(f"Configured platforms: {platforms}")
    platform_fallback = validate_platform_fallback_config(
        config.get("platform_fallback"), platforms
    )
    logger.info(
        "Platform fallback is %s",
        "enabled" if platform_fallback["enabled"] else "disabled",
    )

    station_board_width = config.get("station_board_width")
    station_board_height = config.get("station_board_height")
    logger.debug(
        f"Configured station dimensions: width={station_board_width}, "
        f"height={station_board_height}"
    )
    if station_board_width is None or station_board_height is None:
        logger.info("Station dimensions not fully configured; detecting display size")
        screen_width, screen_height = screen_size()
        logger.info(f"Detected display dimensions: {screen_width}x{screen_height}")
        if station_board_width is None:
            station_board_width = screen_width
        if station_board_height is None:
            station_board_height = screen_height
        logger.info(
            f"Using resolved station dimensions: "
            f"{station_board_width}x{station_board_height}"
        )
    else:
        logger.info("Using station dimensions from configuration")

    validate_positive_dimension("station_board_width", station_board_width)
    validate_positive_dimension("station_board_height", station_board_height)
    platform_board_width = station_board_width
    platform_board_height = station_board_height // len(platforms)
    logger.info(
        f"Starting station board with dimensions: "
        f"{station_board_width}x{station_board_height}; "
        f"platform height: {platform_board_height}"
    )

    source = ServiceSource(
        station,
        config["api_token"],
        platform_fallback=platform_fallback,
        test=args.test,
    )
    display = TkDisplay(platforms, platform_board_width, platform_board_height)
    BoardController(source, display).start()
