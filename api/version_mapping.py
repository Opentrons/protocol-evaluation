"""Protocol API version to robot stack version mappings."""

from evaluate.env_config import ENVIRONMENT_CONFIGS

# Mapping of protocol API versions to robot stack release versions
# Source: https://docs.opentrons.com/v2/versioning.html
# Only includes versions 2.20 (8.0.0) and up
PROTOCOL_API_TO_ROBOT_STACK = {
    "2.13": "6.2.1",
    "2.20": "8.0.0",
    "2.21": "8.2.0",
    "2.22": "8.3.0",
    "2.23": "8.4.0",
    "2.24": "8.5.0",
    "2.25": "8.6.0",
    "2.26": "8.7.0",
    "2.27": "8.8.0",
    "2.28": "9.0.0",
    "2.29": "9.1.1",
    "2.30": "10.0.0",
}

VALID_ROBOT_VERSIONS = set(ENVIRONMENT_CONFIGS.keys())


def sorted_robot_versions(versions: set[str] | list[str]) -> list[str]:
    """Sort robot versions numerically (6.2.1 < 10.0.0), then non-numeric aliases."""

    def key(version: str) -> tuple[int, tuple[int, ...], str]:
        parts = version.split(".")
        if all(part.isdigit() for part in parts):
            return (0, tuple(int(part) for part in parts), version)
        return (1, (), version)

    return sorted(versions, key=key)


# The special 'next' value tracks the latest published alpha build of Opentrons.
