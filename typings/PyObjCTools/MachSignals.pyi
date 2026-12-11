from collections.abc import Callable
from typing import Any

def signal(signum: int, handler: Callable[[int], Any]) -> Any: ...
