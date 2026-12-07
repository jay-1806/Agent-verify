"""Importing this module registers every database table."""

from .audit import log as _audit  # noqa: F401
from .incidents import store as _incidents  # noqa: F401
from .memory import wiki as _wiki  # noqa: F401
from .review import store as _review  # noqa: F401
from .activity import store as _activity  # noqa: F401
