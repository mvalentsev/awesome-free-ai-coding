"""Select CI environments from the checked-out range, before installing dependencies."""
from __future__ import annotations

import json
import os
from pathlib import Path

from .git import changed_paths


def environments(versions: list[str], paths: list[str] | None) -> tuple[list[str], bool]:
    """Locked interpreters (writer first) and whether to exercise dependency floors."""
    if paths is None or any(
        path in {"pyproject.toml", "uv.lock", "src/freetier_radar/ci.py", "src/freetier_radar/git.py"}
        or path.startswith((".github/workflows/", ".github/actions/", ".githooks/"))
        for path in paths
    ):
        return versions, True
    if any(path.endswith((".py", ".pyi")) or path.startswith("tests/") for path in paths):
        return list(dict.fromkeys((versions[0], versions[-1]))), True
    return versions[:1], False


def main() -> None:
    versions = json.loads(os.environ["PYTHONS"])
    base = os.environ.get("CI_BASE")
    paths = None
    if base:
        try:
            paths = changed_paths(Path.cwd(), base, "HEAD")
        except ValueError:
            # A missing base cannot justify reducing coverage. The separate
            # history gate still checks the original range and reports errors.
            print("Cannot read the Git range. Running all supported environments.")
    selected, floors = environments(versions, paths)
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as out:
        print("pythons=" + json.dumps(selected), file=out)
        print("floors=" + json.dumps(floors), file=out)
        print("newest=" + versions[-1], file=out)


if __name__ == "__main__":
    main()
