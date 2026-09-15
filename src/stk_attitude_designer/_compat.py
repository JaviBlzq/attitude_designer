"""Small compatibility helpers for the supported Python versions."""

import builtins
from itertools import tee, zip_longest
from typing import Any, Iterable, Iterator, Tuple

_MISSING = object()


def strict_zip(*iterables: Iterable[Any]) -> Iterator[Tuple[Any, ...]]:
    """Provide the useful part of ``zip(strict=True)`` on Python 3.9."""
    for values in zip_longest(*iterables, fillvalue=_MISSING):
        if any(value is _MISSING for value in values):
            raise ValueError("strict_zip arguments have different lengths")
        yield values


def compat_zip(*iterables: Iterable[Any], strict: bool = False) -> Iterable[Tuple[Any, ...]]:
    """Backport the Python 3.10 ``zip(strict=...)`` interface."""
    if strict:
        return strict_zip(*iterables)
    return builtins.zip(*iterables)


def pairwise(iterable: Iterable[Any]) -> Iterable[Tuple[Any, Any]]:
    """Backport :func:`itertools.pairwise` from Python 3.10."""
    first, second = tee(iterable)
    next(second, None)
    return builtins.zip(first, second)
