"""Move JSON files from each subfolder into a mirrored folder structure.

This script searches all direct subdirectories inside the provided base
directory and moves every ``.json`` file it finds into ``<base>/json/<subdir>``.
It is intended to be executed from PowerShell on Windows, but it also works on
other platforms.

Usage (PowerShell):
    python move_json_files.py --base "D:\\Access_database\\anterior completo"

If no ``--base`` argument is supplied, the script uses the example path above
as the default base directory.
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path


def move_json_files(base_dir: Path) -> None:
    """Move ``.json`` files from each subdirectory into ``base_dir / "json"``.

    Parameters
    ----------
    base_dir:
        The directory that contains the source subdirectories (``avc``, ``cucu``,
        ``pdy``) and the destination ``json`` folder.
    """

    if not base_dir.exists():
        raise FileNotFoundError(f"Base directory does not exist: {base_dir}")

    destination_root = base_dir / "json"
    destination_root.mkdir(parents=True, exist_ok=True)

    for entry in base_dir.iterdir():
        if not entry.is_dir() or entry.name.lower() == "json":
            continue

        json_files = list(entry.glob("*.json"))
        if not json_files:
            continue

        destination_dir = destination_root / entry.name
        destination_dir.mkdir(parents=True, exist_ok=True)

        for json_file in json_files:
            target = destination_dir / json_file.name
            print(f"Moving {json_file} -> {target}")
            shutil.move(str(json_file), str(target))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--base",
        type=Path,
        default=Path(r"D:\\Access_database\\anterior completo"),
        help="Base directory that contains the subfolders with JSON files.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    move_json_files(args.base)


if __name__ == "__main__":
    main()