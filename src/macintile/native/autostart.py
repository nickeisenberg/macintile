"""Starting macintile at login: ``Macintile.app`` and a LaunchAgent.

* ``~/Applications/Macintile.app`` holds a compiled launcher
  (``launcher.swift``) that runs the command in
  ``paths.launch_command_file()`` as its child, so the Accessibility
  permission belongs to "Macintile" rather than to Python. The app is only
  rebuilt when the launcher's source changes: a changed app is a new app to
  macOS, which forgets its permission.
* ``~/Library/LaunchAgents/local.macintile.plist`` starts the launcher at
  login and again after a crash, but not after a quit.
"""

from __future__ import annotations

import hashlib
import os
import plistlib
import shutil
import subprocess
import tempfile
import time
from importlib import resources
from pathlib import Path

from .. import paths

LABEL = "local.macintile"
APP = Path.home() / "Applications" / "Macintile.app"
AGENT = Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"
EXECUTABLE = APP / "Contents" / "MacOS" / "Macintile"
STAMP = APP / "Contents" / "Resources" / "launcher.sha256"

# Fixed, not the macintile version: a new version string would change the
# app and lose its permission. Bump only with the launcher itself.
APP_VERSION = "1"

# Set for macintile when the LaunchAgent starts it.
AT_LOGIN_ENV = "MACINTILE_AT_LOGIN"


class InstallError(Exception):
    pass


def install(command: list[str], start: bool = True) -> bool:
    """Set macintile up to start at login, running ``command``; start it now
    too with ``start``. Returns whether the app was (re)built, which means
    the Accessibility permission must be granted (again)."""
    built = build_app()
    paths.permission_asked_file().unlink(missing_ok=True)
    write_command(command)
    write_agent()
    if start:
        restart_agent()
    return built


def uninstall() -> None:
    _launchctl("bootout", f"{_domain()}/{LABEL}", check=False)
    AGENT.unlink(missing_ok=True)
    paths.launch_command_file().unlink(missing_ok=True)
    paths.permission_asked_file().unlink(missing_ok=True)
    shutil.rmtree(APP, ignore_errors=True)


def is_installed() -> bool:
    return AGENT.exists() and EXECUTABLE.exists()


def is_loaded() -> bool:
    """Whether launchd has the LaunchAgent loaded (and so runs macintile)."""
    target = f"{_domain()}/{LABEL}"
    return _launchctl("print", target, check=False).returncode == 0


# -- the app ----------------------------------------------------------------


def _launcher_source() -> bytes:
    return (
        resources.files("macintile.native")
        .joinpath("launcher.swift")
        .read_bytes()
    )


def build_app() -> bool:
    """Build Macintile.app unless it is already built from this launcher."""
    source = _launcher_source()
    digest = hashlib.sha256(source).hexdigest()
    if EXECUTABLE.exists() and STAMP.exists() and STAMP.read_text() == digest:
        return False
    if shutil.which("swiftc") is None:
        raise InstallError(
            "swiftc not found; install the Xcode Command Line Tools "
            "(xcode-select --install)"
        )
    with tempfile.TemporaryDirectory() as tmp:
        app = Path(tmp) / APP.name
        _assemble(app, source, digest)
        APP.parent.mkdir(parents=True, exist_ok=True)
        shutil.rmtree(APP, ignore_errors=True)
        shutil.move(str(app), APP)
    return True


def _assemble(app: Path, source: bytes, digest: str) -> None:
    """Write, compile and sign the bundle at ``app``."""
    contents = app / "Contents"
    (contents / "MacOS").mkdir(parents=True)
    (contents / "Resources").mkdir()
    with open(contents / "Info.plist", "wb") as f:
        plistlib.dump(_info_plist(), f)
    swift = app.parent / "launcher.swift"
    swift.write_bytes(source)
    exe = contents / "MacOS" / "Macintile"
    _run(
        ["swiftc", "-O", "-o", str(exe), str(swift)], "compiling the launcher"
    )
    (contents / "Resources" / "launcher.sha256").write_text(digest)
    # Ad-hoc signature: a stable identity for the permission, no account.
    _run(
        [
            "codesign",
            "--force",
            "--sign",
            "-",
            "--identifier",
            LABEL,
            str(app),
        ],
        "signing the app",
    )


def _info_plist() -> dict:
    return {
        "CFBundleIdentifier": LABEL,
        "CFBundleName": "Macintile",
        "CFBundleDisplayName": "Macintile",
        "CFBundleExecutable": "Macintile",
        "CFBundlePackageType": "APPL",
        "CFBundleShortVersionString": APP_VERSION,
        "CFBundleVersion": APP_VERSION,
        "LSUIElement": True,  # no Dock icon
        "LSMinimumSystemVersion": "13.0",
    }


def write_command(command: list[str]) -> None:
    path = paths.launch_command_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(command) + "\n")


# -- the LaunchAgent --------------------------------------------------------


def write_agent() -> None:
    state = paths.state_dir()
    state.mkdir(parents=True, exist_ok=True)
    AGENT.parent.mkdir(parents=True, exist_ok=True)
    with open(AGENT, "wb") as f:
        plistlib.dump(_agent_plist(state), f)


def _agent_plist(state: Path) -> dict:
    # launchd starts with a bare environment: pass on what the config's
    # spawn commands and the launcher's paths depend on.
    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin:/usr/sbin:/sbin"),
        AT_LOGIN_ENV: "1",
    }
    for var in ("XDG_CONFIG_HOME", "XDG_STATE_HOME"):
        if os.environ.get(var):
            env[var] = os.environ[var]
    return {
        "Label": LABEL,
        "ProgramArguments": [str(EXECUTABLE)],
        "RunAtLoad": True,
        "KeepAlive": {"SuccessfulExit": False},  # after a crash, not a quit
        "ThrottleInterval": 10,
        "ProcessType": "Interactive",
        "LimitLoadToSessionType": "Aqua",
        "EnvironmentVariables": env,
        # Only what fails before logging starts; the log is macintile.log.
        "StandardOutPath": str(state / "launchd.log"),
        "StandardErrorPath": str(state / "launchd.log"),
    }


def restart_agent() -> None:
    """(Re)load the LaunchAgent, which starts macintile."""
    target = f"{_domain()}/{LABEL}"
    _launchctl("bootout", target, check=False)
    error = ""
    for attempt in range(10):  # bootout finishes asynchronously
        done = _launchctl("bootstrap", _domain(), str(AGENT), check=False)
        if done.returncode == 0:
            return
        error = done.stderr.strip()
        time.sleep(0.3 * (attempt + 1))
    raise InstallError(f"launchctl bootstrap failed: {error}")


def _domain() -> str:
    return f"gui/{os.getuid()}"


def _launchctl(*args: str, check: bool) -> subprocess.CompletedProcess:
    done = subprocess.run(
        ["launchctl", *args], capture_output=True, text=True, check=False
    )
    if check and done.returncode != 0:
        raise InstallError(f"launchctl {args[0]} failed: {done.stderr}")
    return done


def _run(cmd: list[str], what: str) -> None:
    done = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if done.returncode != 0:
        raise InstallError(f"{what} failed:\n{done.stderr.strip()}")
