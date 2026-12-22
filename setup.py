"""Only a build hook; the project is in pyproject.toml.

A wheel records the version it is built at (``macintile._version``), so an
install that is not a git checkout (``pip install .``, or from a git URL,
which pip builds in a clone) still says which commit it is.
"""

import importlib.util
from pathlib import Path

from setuptools import setup
from setuptools.command.build_py import build_py

HERE = Path(__file__).resolve().parent


def _version_module():
    """Load `macintile/_version.py` alone.

    Importing macintile would need its dependencies, which the build does not
    have.
    """
    path = HERE / "src" / "macintile" / "_version.py"
    spec = importlib.util.spec_from_file_location("_macintile_version", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class BuildPy(build_py):
    def run(self) -> None:
        super().run()
        if getattr(self, "editable_mode", False):
            return  # -e runs from the checkout: git is asked live
        version = _version_module()
        shown = version.from_git(self.distribution.get_version())
        if shown is None:
            return  # no git, or not a checkout: the plain version
        target = Path(self.build_lib) / "macintile" / version.BUILT
        target.write_text(shown + "\n", encoding="utf-8")


setup(cmdclass={"build_py": BuildPy})
