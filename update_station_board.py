#!/usr/bin/env python3

"""
Station-Board Auto-Update Script (Python)

Checks GitHub for the latest release and upgrades if a newer version exists.
Features:
  - Semantic version comparison
  - SHA256 checksum verification
  - Safe binary replacement
  - Comprehensive error handling
"""

import argparse
import hashlib
import json
import logging
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.error
import urllib.request
from fnmatch import fnmatch
from pathlib import Path
from typing import Tuple

# ============================================================================
# CONFIGURATION - Update these placeholder URLs for your environment
# ============================================================================

# GitHub release info endpoint (e.g., https://api.github.com/repos/owner/repo/releases/latest)
GITHUB_RELEASE_API_URL = (
    "https://api.github.com/repos/aarongibbon/station-board/releases/latest"
)

# Path to the station-board binary (default)
DEFAULT_BINARY_PATH = "./station-board"

# Asset filename pattern
# e.g., "station-board-v1.2.3-linux-x86_64"
ASSET_PATTERN = "station-board-*-linux-{architecture}"

SUPPORTED_ARCHITECTURES = {
    "x86_64": "x86_64",
    "amd64": "x86_64",
    "aarch64": "arm64",
    "arm64": "arm64",
}


# ============================================================================
# LOGGING SETUP
# ============================================================================


def setup_logging() -> logging.Logger:
    """Configure logging with timestamp."""
    log_format = "[%(asctime)s] %(levelname)s: %(message)s"
    logging.basicConfig(
        format=log_format,
        datefmt="%Y-%m-%d %H:%M:%S",
        level=logging.INFO,
        stream=sys.stdout,
    )
    return logging.getLogger(__name__)


logger = setup_logging()


# ============================================================================
# VERSION COMPARISON
# ============================================================================


def parse_version(version_string: str) -> Tuple[int, ...]:
    """
    Parse semantic version string to tuple of integers.
    Handles leading 'v', pre-release versions, etc.

    Examples:
        "v1.2.3" -> (1, 2, 3)
        "1.2.3-alpha" -> (1, 2, 3)
        "v2.0" -> (2, 0)
    """
    # Strip leading 'v'
    version_string = version_string.lstrip("v")

    # Strip pre-release suffix (e.g., "-alpha", "-rc1")
    version_string = version_string.split("-")[0]

    # Split by dots and convert to integers
    try:
        parts = [int(part) for part in version_string.split(".")]
        return tuple(parts)
    except ValueError:
        raise ValueError(f"Invalid version string: {version_string}")


def compare_versions(v1: str, v2: str) -> int:
    """
    Compare two semantic versions.

    Returns:
        1 if v1 > v2
        0 if v1 == v2
        -1 if v1 < v2
    """
    parsed_v1 = parse_version(v1)
    parsed_v2 = parse_version(v2)

    # Pad shorter version with zeros
    max_len = max(len(parsed_v1), len(parsed_v2))
    parsed_v1 += (0,) * (max_len - len(parsed_v1))
    parsed_v2 += (0,) * (max_len - len(parsed_v2))

    if parsed_v1 > parsed_v2:
        return 1
    elif parsed_v1 < parsed_v2:
        return -1
    else:
        return 0


# ============================================================================
# VERSION RETRIEVAL
# ============================================================================


def binary_exists(binary_path: str) -> bool:
    """Check if binary exists and is executable."""
    binary_path = Path(binary_path).resolve()
    return binary_path.exists() and os.access(binary_path, os.X_OK)


def get_current_version(binary_path: str) -> str:
    """Get the current version of the installed binary."""
    binary_path = Path(binary_path).resolve()

    if not binary_path.exists():
        raise FileNotFoundError(f"Binary not found at: {binary_path}")

    if not os.access(binary_path, os.X_OK):
        raise PermissionError(f"Binary is not executable: {binary_path}")

    try:
        result = subprocess.run(
            [str(binary_path), "--version"], capture_output=True, text=True, timeout=5
        )

        # Try to extract version from stdout or stderr
        output = result.stdout + result.stderr

        # Look for version pattern like "station-board 0.0.0" or "0.0.0"
        import re

        match = re.search(r"(\d+\.\d+\.\d+)", output)
        if match:
            return match.group(1)

        # If version flag didn't work, try alternative method
        if result.returncode != 0:
            logger.debug(f"--version flag output: {output}")
            raise RuntimeError(f"Failed to get version from --version flag")

        return result.stdout.strip().split("\n")[0]

    except subprocess.TimeoutExpired:
        raise RuntimeError("Binary version check timed out")
    except Exception as e:
        raise RuntimeError(f"Failed to execute binary: {e}")


def get_latest_release() -> str:
    """Fetch latest release tag from GitHub API."""
    try:
        with urllib.request.urlopen(GITHUB_RELEASE_API_URL, timeout=10) as response:
            data = json.loads(response.read().decode("utf-8"))
            tag_name = data.get("tag_name")

            if not tag_name:
                raise ValueError("No 'tag_name' found in GitHub response")

            return tag_name

    except urllib.error.URLError as e:
        raise RuntimeError(f"Failed to fetch GitHub releases: {e}")
    except json.JSONDecodeError as e:
        raise RuntimeError(f"Failed to parse GitHub response: {e}")


def get_system_architecture() -> str:
    """Return the release architecture label for the current machine."""
    machine = platform.machine().lower()
    try:
        return SUPPORTED_ARCHITECTURES[machine]
    except KeyError:
        supported = ", ".join(sorted(set(SUPPORTED_ARCHITECTURES.values())))
        raise RuntimeError(
            f"Unsupported architecture: {machine}. Supported architectures: {supported}"
        )


def get_release_assets(tag: str, architecture: str | None = None) -> dict:
    """Fetch release assets info (tar.gz and sha256 URLs) for a specific tag."""
    architecture = architecture or get_system_architecture()
    if architecture not in set(SUPPORTED_ARCHITECTURES.values()):
        raise ValueError(f"Unsupported release architecture: {architecture}")

    archive_pattern = f"{ASSET_PATTERN.format(architecture=architecture)}.tar.gz"
    checksum_pattern = f"{archive_pattern}.sha256"

    try:
        release_url = f"{GITHUB_RELEASE_API_URL}".replace("/latest", f"/tags/{tag}")
        with urllib.request.urlopen(release_url, timeout=10) as response:
            data = json.loads(response.read().decode("utf-8"))
            assets = data.get("assets", [])

            if not assets:
                raise ValueError(f"No assets found for release {tag}")

            tar_gz_asset = None
            sha256_asset = None

            for asset in assets:
                name = asset.get("name", "")
                if fnmatch(name, checksum_pattern):
                    sha256_asset = asset
                elif fnmatch(name, archive_pattern):
                    tar_gz_asset = asset

            if not tar_gz_asset:
                raise ValueError(f"No tar.gz asset found for linux-{architecture}")

            result = {
                "tar_gz_url": tar_gz_asset.get("browser_download_url"),
                "tar_gz_name": tar_gz_asset.get("name"),
            }

            if sha256_asset:
                result["sha256_url"] = sha256_asset.get("browser_download_url")
                result["sha256_name"] = sha256_asset.get("name")

            return result

    except urllib.error.URLError as e:
        raise RuntimeError(f"Failed to fetch release assets: {e}")
    except json.JSONDecodeError as e:
        raise RuntimeError(f"Failed to parse release response: {e}")


# ============================================================================
# DOWNLOAD AND VERIFICATION
# ============================================================================


def download_file(url: str, destination: Path) -> None:
    """Download a file from URL to destination."""
    logger.info(f"Downloading: {url}")
    try:
        urllib.request.urlretrieve(url, destination)
    except urllib.error.URLError as e:
        raise RuntimeError(f"Failed to download {url}: {e}")


def verify_checksum(file_path: Path, expected_sha256: str) -> None:
    """Verify SHA256 checksum of a file."""
    logger.info("Verifying checksum...")

    sha256_hash = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(4096), b""):
            sha256_hash.update(chunk)

    actual_sha256 = sha256_hash.hexdigest()

    if actual_sha256.lower() != expected_sha256.lower():
        raise RuntimeError(
            f"Checksum mismatch!\n"
            f"  Expected: {expected_sha256}\n"
            f"  Got:      {actual_sha256}"
        )

    logger.info("Checksum verified ✓")


# ============================================================================
# INSTALLATION
# ============================================================================


def download_and_install(binary_path: str, version: str | None = None) -> None:
    """Download and install the specified release or the latest release."""
    initial_setup = version is None

    if version is None:
        logger.info("No binary found. Starting initial setup...")
        try:
            version = get_latest_release()
            logger.info(f"Latest version available: {version}")
        except Exception as e:
            logger.error(f"Failed to check for latest release: {e}")
            raise

    # Get release assets
    try:
        assets = get_release_assets(version)
    except Exception as e:
        logger.error(f"Failed to get release assets: {e}")
        raise

    temp_dir_prefix = (
        "station-board-init-" if initial_setup else "station-board-update-"
    )
    install_release(assets, binary_path, version, temp_dir_prefix)


def install_release(
    assets: dict, binary_path: str, tag: str, temp_dir_prefix: str
) -> None:
    """Download, verify, extract, and install a release."""
    temp_dir = Path(tempfile.mkdtemp(prefix=temp_dir_prefix))

    try:
        tar_gz_path = temp_dir / assets["tar_gz_name"]
        download_file(assets["tar_gz_url"], tar_gz_path)

        if "sha256_url" in assets:
            sha256_path = temp_dir / assets["sha256_name"]
            download_file(assets["sha256_url"], sha256_path)

            with open(sha256_path, "r") as f:
                checksum_line = f.read().strip()
                expected_sha256 = checksum_line.split()[0]
                verify_checksum(tar_gz_path, expected_sha256)

        extract_and_install(tar_gz_path, binary_path, tag)
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


def extract_and_install(archive_path: Path, binary_path: str, tag: str) -> None:
    """Extract tar.gz archive and install binary."""
    binary_path = Path(binary_path)

    logger.info("Extracting archive...")

    with tempfile.TemporaryDirectory() as extract_dir:
        extract_path = Path(extract_dir)

        try:
            with tarfile.open(archive_path, "r:gz") as tar:
                tar.extractall(extract_path)
        except tarfile.TarError as e:
            raise RuntimeError(f"Failed to extract archive: {e}")

        # Find the station-board binary
        binary_candidates = list(extract_path.glob("station-board"))

        if not binary_candidates:
            raise RuntimeError("Binary 'station-board' not found in archive")

        extracted_binary = binary_candidates[0]

        # Make executable
        extracted_binary.chmod(0o755)

        logger.info("Installing binary...")

        try:
            shutil.copy2(extracted_binary, binary_path)
            binary_path.chmod(0o755)
        except IOError as e:
            raise RuntimeError(f"Failed to install binary: {e}")

        logger.info("Binary upgraded successfully ✓")

        # Verify the new version
        try:
            new_version = get_current_version(str(binary_path))
            logger.info(f"Installed version: {new_version}")
        except Exception as e:
            logger.warning(f"Could not verify installed version: {e}")


# ============================================================================
# MAIN UPDATE LOGIC
# ============================================================================


def check_and_update(binary_path: str, dry_run: bool = False) -> None:
    """Main update check and installation logic."""
    logger.info("Checking for station-board updates...")

    # Check if binary exists (initial setup)
    if not binary_exists(binary_path):
        logger.info("Binary not found. This appears to be initial setup.")
        if dry_run:
            logger.info("[DRY-RUN] Would download latest release")
            return
        try:
            download_and_install(binary_path)
            return
        except Exception as e:
            logger.error(f"Initial setup failed: {e}")
            sys.exit(1)

    # Get current version
    try:
        current_version = get_current_version(binary_path)
        logger.info(f"Current version: {current_version}")
    except Exception as e:
        logger.error(f"Failed to get current version: {e}")
        sys.exit(1)

    # Get latest version
    try:
        latest_version = get_latest_release()
        logger.info(f"Latest version: {latest_version}")
    except Exception as e:
        logger.error(f"Failed to check for updates: {e}")
        sys.exit(1)

    # Compare versions
    cmp_result = compare_versions(latest_version, current_version)

    if cmp_result <= 0:
        logger.info("Already up to date!")
        return

    if dry_run:
        logger.info(f"[DRY-RUN] Would download and install version: {latest_version}")
        return

    logger.info(f"Update available: {latest_version}")

    download_and_install(binary_path, latest_version)


# ============================================================================
# CLI INTERFACE
# ============================================================================


def main() -> None:
    """Main entry point."""
    parser = argparse.ArgumentParser(
        prog="update_station_board.py",
        description="Check GitHub for station-board updates and install if newer version available",
    )

    parser.add_argument(
        "-b",
        "--binary",
        default=DEFAULT_BINARY_PATH,
        help=f"Path to station-board binary (default: {DEFAULT_BINARY_PATH})",
    )

    parser.add_argument(
        "-d",
        "--dry-run",
        action="store_true",
        help="Check for updates without downloading",
    )

    parser.add_argument(
        "-v", "--verbose", action="store_true", help="Enable verbose logging"
    )

    args = parser.parse_args()

    if args.verbose:
        logger.setLevel(logging.DEBUG)

    try:
        check_and_update(args.binary, dry_run=args.dry_run)
        logger.info("Done!")
    except KeyboardInterrupt:
        logger.info("\nUpdate cancelled by user")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Update failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
