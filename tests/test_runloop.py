import signal
from types import SimpleNamespace

from macintile.native import runloop


def test_closing_its_terminal_quits_cleanly(monkeypatch):
    handlers = {}
    quits = []
    app = SimpleNamespace(
        setActivationPolicy_=lambda policy: None,
        setDelegate_=lambda delegate: None,
        terminate_=lambda sender: quits.append(sender),
    )
    monkeypatch.setattr(
        runloop,
        "NSApplication",
        SimpleNamespace(sharedApplication=lambda: app),
    )
    monkeypatch.setattr(
        runloop.MachSignals,
        "signal",
        lambda sig, handler: handlers.__setitem__(sig, handler),
    )
    monkeypatch.setattr(runloop, "_delegate", None)

    runloop.init(on_quit=lambda: None)

    assert set(handlers) == {signal.SIGINT, signal.SIGTERM, signal.SIGHUP}
    handlers[signal.SIGHUP](signal.SIGHUP)
    assert quits == [None]  # the app terminates: on_quit restores windows
