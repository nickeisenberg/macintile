"""The login service (``macintile service``): ``Macintile.app`` and a
LaunchAgent that start macintile at login.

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
import re
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass
from importlib import resources
from pathlib import Path

from macintile import paths
from macintile.errors import MacintileError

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


class ServiceError(MacintileError):
    pass


@dataclass(frozen=True)
class Status:
    enabled: bool  # starts at login
    loaded: bool  # launchd has the service (it runs, or will be restarted)
    pid: int | None  # the launcher's, while it runs
    last_exit: str | None  # launchd's "last exit code", if it ever exited
    command: list[str] | None  # what the launcher runs


def enable(command: list[str]) -> bool:
    """Start macintile at login, running ``command``, and start it now.
    Returns whether the app was (re)built, which means the Accessibility
    permission must be granted (again)."""
    built = build_app()
    paths.permission_asked_file().unlink(missing_ok=True)
    write_command(command)
    write_agent()
    reload_agent()
    return built


def disable() -> None:
    """Stop macintile and no longer start it at login."""
    _launchctl("bootout", _target(), check=False)
    AGENT.unlink(missing_ok=True)
    paths.launch_command_file().unlink(missing_ok=True)
    paths.permission_asked_file().unlink(missing_ok=True)
    shutil.rmtree(APP, ignore_errors=True)


def restart() -> None:
    """Restart the login macintile (it restores its windows on the way out),
    or start it if it isn't running."""
    if not is_enabled():
        raise ServiceError(
            "the service is not enabled; run `macintile service enable`"
        )
    if is_loaded():
        _launchctl("kickstart", "-k", _target(), check=True)
    else:
        reload_agent()


def is_service_process() -> bool:
    """Whether this process is the one launchd runs for the service."""
    return os.environ.get("XPC_SERVICE_NAME") == LABEL


def restart_from_service() -> None:
    """From the service's own process: have launchd restart it. Doesn't
    wait, since launchd stops this process (through the run loop) first."""
    subprocess.Popen(
        ["launchctl", "kickstart", "-k", _target()],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )


def status() -> Status:
    printed = _launchctl("print", _target(), check=False)
    loaded = printed.returncode == 0
    return Status(
        enabled=is_enabled(),
        loaded=loaded,
        pid=_pid(printed.stdout) if loaded else None,
        last_exit=_field(printed.stdout, "last exit code") if loaded else None,
        command=read_command(),
    )


def is_enabled() -> bool:
    return AGENT.exists() and EXECUTABLE.exists()


def is_loaded() -> bool:
    """Whether launchd has the LaunchAgent loaded (and so runs macintile)."""
    return _launchctl("print", _target(), check=False).returncode == 0


def _field(printed: str, name: str) -> str | None:
    """A ``name = value`` line of ``launchctl print``."""
    match = re.search(rf"^\s*{re.escape(name)} = (.+)$", printed, re.M)
    return match.group(1).strip() if match else None


def _pid(printed: str) -> int | None:
    pid = _field(printed, "pid")
    return int(pid) if pid and pid.isdigit() else None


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
        raise ServiceError(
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


def read_command() -> list[str] | None:
    try:
        text = paths.launch_command_file().read_text()
    except OSError:
        return None
    return [line for line in text.splitlines() if line]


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
        "PATH": service_path(
            os.environ.get("PATH", "/usr/bin:/bin:/usr/sbin:/sbin")
        ),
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


def service_path(path: str) -> str:
    """The PATH for the service: this shell's, without any Python venv and
    without repeated entries.

    Every app macintile starts inherits its PATH, so a venv left on it
    would follow into every terminal opened from a key, and from there
    into the next `service enable`. A shell adds back the venvs it wants
    when it starts."""
    kept: list[str] = []
    for entry in path.split(os.pathsep):
        if not entry or entry in kept or _is_venv_bin(entry):
            continue
        kept.append(entry)
    return os.pathsep.join(kept)


def _is_venv_bin(entry: str) -> bool:
    return (Path(entry).parent / "pyvenv.cfg").is_file()


def reload_agent() -> None:
    """(Re)load the LaunchAgent, which starts macintile."""
    _launchctl("bootout", _target(), check=False)
    error = ""
    for attempt in range(10):  # bootout finishes asynchronously
        done = _launchctl("bootstrap", _domain(), str(AGENT), check=False)
        if done.returncode == 0:
            return
        error = done.stderr.strip()
        time.sleep(0.3 * (attempt + 1))
    raise ServiceError(f"launchctl bootstrap failed: {error}")


def _domain() -> str:
    return f"gui/{os.getuid()}"


def _target() -> str:
    return f"{_domain()}/{LABEL}"


def _launchctl(*args: str, check: bool) -> subprocess.CompletedProcess:
    done = subprocess.run(
        ["launchctl", *args], capture_output=True, text=True, check=False
    )
    if check and done.returncode != 0:
        raise ServiceError(
            f"launchctl {args[0]} failed: {done.stderr.strip()}"
        )
    return done


def _run(cmd: list[str], what: str) -> None:
    done = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if done.returncode != 0:
        raise ServiceError(f"{what} failed:\n{done.stderr.strip()}")
