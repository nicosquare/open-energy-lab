"""Read API credentials for the project that imports Open Energy Lab.

Library adapters take credentials as arguments and never look for them. A
calling project resolves them with :func:`read_credentials`: exported
environment values win per key, then a dotenv file in the caller's working
directory. Values are read literally (no interpolation) and never appear in
error messages.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
import os
from pathlib import Path


def read_credentials(
    keys: Sequence[str],
    *,
    env_file: Path | str = Path(".env"),
    environ: Mapping[str, str] | None = None,
) -> dict[str, str]:
    """Return a value for every key in ``keys`` or raise naming the missing ones.

    ``env_file`` may be absent when every key is exported. Lines for keys
    that were not requested are ignored, so a project's dotenv file can hold
    other settings.
    """

    requested = tuple(keys)
    if not requested or len(set(requested)) != len(requested):
        raise ValueError("credential keys must be non-empty and unique")
    environment = os.environ if environ is None else environ
    resolved = {key: environment.get(key, "").strip() for key in requested}
    path = Path(env_file)
    if not all(resolved.values()) and path.is_file():
        from_file = _read_dotenv(path, requested)
        resolved = {key: resolved[key] or from_file.get(key, "") for key in requested}
    missing = [key for key in requested if not resolved[key]]
    if missing:
        raise KeyError(
            f"missing credentials {', '.join(missing)}: export them or set them in {path}"
        )
    return resolved


def _read_dotenv(path: Path, requested: Sequence[str]) -> dict[str, str]:
    values: dict[str, str] = {}
    for number, raw_line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        key, separator, raw_value = line.removeprefix("export ").partition("=")
        key = key.strip()
        if not separator or key not in requested:
            continue
        if key in values:
            raise ValueError(f"{path} declares {key} more than once")
        value = raw_value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        elif value[:1] in ("'", '"') or value[-1:] in ("'", '"'):
            raise ValueError(f"{path} line {number}: unmatched quotes for {key}")
        values[key] = value.strip()
    return values


__all__ = ["read_credentials"]
