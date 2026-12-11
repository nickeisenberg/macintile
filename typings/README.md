# typings: type stubs for the pyobjc names macintile uses

pyobjc creates its modules when the program runs, so type checkers see
nearly empty modules. These stubs declare just the names `native/` uses,
with real types, so pyright checks `native/` like the rest of macintile.
pyright reads this folder by default (`stubPath = "typings"`).

They are hand-written. `tests/test_native_names.py` keeps them honest:
every name and method declared here must exist in the installed pyobjc,
and every pyobjc name `native/` uses must be declared here. A new name in
`native/` therefore needs a line here, or that test fails.
