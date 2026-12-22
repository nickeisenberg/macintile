from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from macintile import instance, paths, version


def register(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser(
        "service",
        help="Start macintile at login, and control that copy.",
        description=(
            "The login service starts macintile at login, and again after "
            "a crash (not after you quit it). It runs through "
            "~/Applications/Macintile.app, so the Accessibility permission "
            'belongs to "Macintile", and logs to '
            f"{paths.log_file()}."
        ),
    )

    service_subparsers = parser.add_subparsers(
        dest="service_command", required=True
    )

    enable_parser = service_subparsers.add_parser(
        "enable",
        help="Start macintile at login, and now.",
        description=(
            "Build Macintile.app (needs swiftc, from the Xcode Command Line "
            "Tools), add the LaunchAgent and start macintile. It runs this "
            "Python's macintile, with --config if given. Run it again after "
            "moving or recreating this environment."
        ),
    )
    enable_parser.set_defaults(func=run)

    disable_parser = service_subparsers.add_parser(
        "disable",
        help="Stop macintile and no longer start it at login.",
        description="Stop it and remove Macintile.app and the LaunchAgent.",
    )
    disable_parser.set_defaults(func=run)

    restart_parser = service_subparsers.add_parser(
        "restart",
        help="Restart it, e.g. after an update; or start it.",
        description=(
            "Restart the login macintile, which puts its hidden windows "
            "back on the way out; start it if it isn't running. Use it "
            "after `pip install -U macintile`. (Config changes don't need "
            "it: mod+ctrl+r reloads the whole config.)"
        ),
    )
    restart_parser.set_defaults(func=run)

    status_parser = service_subparsers.add_parser(
        "status", help="Show whether it is enabled and running."
    )
    status_parser.set_defaults(func=run)


def _command(config: str | None) -> list[str]:
    """What the service runs: this Python's macintile."""
    command = [sys.executable, "-m", "macintile"]

    if config is not None:
        command += ["--config", str(Path(config).expanduser().resolve())]

    return [*command, "run"]


def run(args: argparse.Namespace) -> None:
    from macintile.native import autostart

    match args.service_command:
        case "enable":
            # a macintile holding the lock that launchd didn't start
            from_terminal = instance.is_running() and not autostart.is_loaded()

            command = _command(args.config)

            built = autostart.enable(command)

            print("Enabled: macintile starts at login.")
            print(f"  runs: {' '.join(command)}")
            print(f"  logs to: {paths.log_file()}")

            if built:
                print(
                    '\nGrant Accessibility to "Macintile" when macOS asks '
                    "(System Settings → Privacy & Security → "
                    "Accessibility); macintile starts within 10 seconds."
                )

            if from_terminal:
                print(
                    "\nA macintile runs in a terminal, so the service "
                    "waits: quit that one, then `macintile service restart`."
                )

        case "disable":
            autostart.disable()

            print("Disabled: macintile stopped, and won't start at login.")
            print(
                'You can remove "Macintile" from Accessibility in System '
                "Settings."
            )

        case "restart":
            autostart.restart()

            print("Restarted.")

        case "status":
            status = autostart.status()

            print(f"Enabled: {'yes' if status.enabled else 'no'}")

            if status.pid is not None:
                print(f"Running: yes (pid {status.pid})")
            elif status.loaded:
                print(
                    f"Running: no (last exit: {status.last_exit or '-'}; "
                    "launchd restarts it after a crash)"
                )
            else:
                print("Running: no")

            if status.command is not None:
                print(f"Runs: {' '.join(status.command)}")

            _print_running()

            print(f"Log file: {paths.log_file()}")

        case _:
            raise RuntimeError(f"Unknown command '{args.service_command}'.")


def _print_running() -> None:
    """Print the running macintile's version and start time.

    And whether the code on disk is newer: an upgrade, or an edit in a
    checkout.
    """
    running = instance.running()

    if running is None:
        if instance.is_running():  # started before macintile recorded it
            print(
                "Version: unknown (an older copy): run `macintile service "
                "restart` to use the code on disk."
            )
        return

    started = time.strftime("%Y-%m-%d %H:%M", time.localtime(running.started))

    print(f"Version: {running.version or '?'} (started {started})")

    on_disk = version()

    if running.version and running.version != on_disk:
        print(
            f"  The code on disk is {on_disk}: run `macintile service "
            "restart` to use it."
        )
    elif instance.code_changed_after(running.started):
        print(
            "  The code on disk changed since it started: run "
            "`macintile service restart` to use it."
        )
