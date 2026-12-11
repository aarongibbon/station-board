import json
import os

DEFAULT_PLATFORMS = [1, 2]


def loadConfig():
    # Look for config.json in current working directory
    config_path = "config.json"

    if not os.path.exists(config_path):
        raise FileNotFoundError(
            f"config.json not found in current directory: {os.getcwd()}"
        )

    with open(config_path, "r") as programConfig:
        config = json.load(programConfig)
        return config


def validate_positive_dimension(name, value):
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{name} must be a positive integer, got {value!r}")


def validate_platforms(platforms):
    if not isinstance(platforms, list) or not platforms:
        raise ValueError("platforms must be a non-empty list")
    if any(
        isinstance(platform, bool) or not isinstance(platform, int) or platform <= 0
        for platform in platforms
    ):
        raise ValueError("platforms must contain only positive integers")
    if len(platforms) != len(set(platforms)):
        raise ValueError("platforms must not contain duplicates")
