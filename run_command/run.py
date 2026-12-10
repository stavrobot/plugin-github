#!/usr/bin/env -S uv run
# /// script
# dependencies = []
# ///

import json
import os
import pathlib
import re
import shlex
import subprocess
import sys
import tarfile
import tempfile
import urllib.request


KNOWN_PARAMS = {"command", "arguments"}
GH_BINARY = pathlib.Path.home() / ".local" / "bin" / "gh"
# The approval is granted per value of `command`, so `command` must be only a
# top-level gh command name. This stops a caller from smuggling extra words
# (an argument, or the top-level command itself when it is empty) into it.
TOP_LEVEL_COMMAND_PATTERN = re.compile(r"[a-z][a-z0-9-]*")
# `gh repo clone/fork/sync <repo> -- <gitflags>` forwards everything after `--`
# to git. Flags such as `-c core.sshCommand=...` can run any program in the
# sandbox, and that program would see GITHUB_TOKEN from ../config.json. So an
# always-approval of `repo` would in practice approve arbitrary execution, and
# we refuse the git passthrough instead.
REPO_GIT_PASSTHROUGH_SUBCOMMANDS = {"clone", "fork", "sync"}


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
    """Read a top-level gh command and its arguments from stdin, ensure gh is available, and run it."""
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

    if not TOP_LEVEL_COMMAND_PATTERN.fullmatch(command):
        print(
            f"Invalid command {command!r}: expected a top-level gh command such as "
            "'repo', with no arguments",
            file=sys.stderr,
        )
        sys.exit(1)

    arguments = params.get("arguments", "")
    if not isinstance(arguments, str):
        print("Parameter 'arguments' must be a string", file=sys.stderr)
        sys.exit(1)

    split_arguments = shlex.split(arguments)
    if (
        command == "repo"
        # Look for the subcommand anywhere, not only first, because a flag such
        # as --help can come before it.
        and REPO_GIT_PASSTHROUGH_SUBCOMMANDS & set(split_arguments)
        and "--" in split_arguments
    ):
        print(
            "Refusing to pass git flags after '--' to gh repo clone, fork or "
            "sync: those flags can run arbitrary programs",
            file=sys.stderr,
        )
        sys.exit(1)

    config = json.loads(pathlib.Path("../config.json").read_text())
    github_token = config["github_token"]

    ensure_gh()

    # Each run gets an empty home and working directory, deleted afterwards.
    # Approval is per top-level command, so no run may leave state that changes
    # what a later run does. Otherwise one approved call could set a nested gh
    # alias such as "repo x" that runs a shell command, or write a .gitconfig
    # that runs a program on the next git call, and an always-approved command
    # would then run it. The cost is that nothing persists between calls (gh
    # config, aliases, cloned repositories), which this plugin does not need.
    with tempfile.TemporaryDirectory() as run_home:
        env = {
            "PATH": os.environ.get("PATH", "") + ":" + str(GH_BINARY.parent),
            "GITHUB_TOKEN": github_token,
            "HOME": run_home,
        }

        result = subprocess.run(
            [str(GH_BINARY), command, *split_arguments],
            capture_output=True,
            text=True,
            env=env,
            cwd=run_home,
        )

    if result.returncode != 0:
        print(result.stderr, file=sys.stderr, end="")
        sys.exit(1)

    json.dump({"output": result.stdout}, sys.stdout)


main()
