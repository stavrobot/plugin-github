#!/usr/bin/env -S uv run
# /// script
# dependencies = []
# ///

import json
import os
import pathlib
import shlex
import subprocess
import sys
import tarfile
import urllib.request


KNOWN_PARAMS = {"command"}
GH_BINARY = pathlib.Path.home() / ".local" / "bin" / "gh"


def get_latest_gh_version() -> str:
    """Resolve the latest gh release version by following the redirect from the releases/latest URL."""
    request = urllib.request.Request(
        "https://github.com/cli/cli/releases/latest",
        # GitHub redirects to the tag URL; we need to follow it to read the version.
        headers={"User-Agent": "stavrobot-plugin-github"},
    )
    with urllib.request.urlopen(request) as response:
        # The final URL looks like: .../releases/tag/v2.x.y
        final_url = response.url
    tag = final_url.rstrip("/").split("/")[-1]
    # Strip the leading "v" to get a bare version string like "2.x.y".
    return tag.lstrip("v")


def download_gh(version: str) -> None:
    """Download the gh tarball for the given version and install the binary to GH_BINARY."""
    archive_name = f"gh_{version}_linux_amd64.tar.gz"
    url = f"https://github.com/cli/cli/releases/latest/download/{archive_name}"
    binary_path_in_archive = f"gh_{version}_linux_amd64/bin/gh"

    GH_BINARY.parent.mkdir(parents=True, exist_ok=True)

    with urllib.request.urlopen(url) as response:
        with tarfile.open(fileobj=response, mode="r|gz") as archive:
            for member in archive:
                if member.name == binary_path_in_archive:
                    extracted = archive.extractfile(member)
                    if extracted is None:
                        print(
                            f"Failed to extract {binary_path_in_archive} from archive",
                            file=sys.stderr,
                        )
                        sys.exit(1)
                    GH_BINARY.write_bytes(extracted.read())
                    GH_BINARY.chmod(0o755)
                    return

    print(
        f"gh binary not found at expected path {binary_path_in_archive!r} inside archive",
        file=sys.stderr,
    )
    sys.exit(1)


def ensure_gh() -> None:
    """Download and cache the gh binary if it is not already present."""
    if GH_BINARY.exists():
        return
    version = get_latest_gh_version()
    download_gh(version)


def main() -> None:
    """Read a gh subcommand from stdin, ensure gh is available, and run it."""
    params = json.load(sys.stdin)

    unknown = set(params) - KNOWN_PARAMS
    if unknown:
        print(
            f"Unknown parameters: {', '.join(sorted(unknown))}",
            file=sys.stderr,
        )
        sys.exit(1)

    if "command" not in params:
        print("Missing required parameter: command", file=sys.stderr)
        sys.exit(1)

    command = params["command"]
    if not isinstance(command, str):
        print("Parameter 'command' must be a string", file=sys.stderr)
        sys.exit(1)

    config = json.loads(pathlib.Path("../config.json").read_text())
    github_token = config["github_token"]

    ensure_gh()

    env = {
        "PATH": os.environ.get("PATH", "") + ":" + str(GH_BINARY.parent),
        "GITHUB_TOKEN": github_token,
        "HOME": os.environ.get("HOME", ""),
    }

    result = subprocess.run(
        [str(GH_BINARY)] + shlex.split(command),
        capture_output=True,
        text=True,
        env=env,
    )

    if result.returncode != 0:
        print(result.stderr, file=sys.stderr, end="")
        sys.exit(1)

    json.dump({"output": result.stdout}, sys.stdout)


main()
