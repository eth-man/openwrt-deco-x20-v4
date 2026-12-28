#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Apply the protected X20 v4 initramfs sources to a clean OpenWrt checkout."""

import argparse
import fcntl
import hashlib
import os
from pathlib import Path
import stat
import subprocess
import tempfile


BASE = "03e16606c9cdfb02677352f8d66888ba474e25cd"
BASE_IMAGE_MK = "e8c451df191387538f9362de98c6ca7a556b4bec8a8cc97fcf4f4f01debb7287"
SOURCE = Path(__file__).resolve().parents[1] / "board"
TARGET = Path("target/linux/qualcommax")
IMAGE_MK = TARGET / "image/ipq50xx.mk"
BOARD_DTS = "ipq5018-deco-x20-v4.dts"
BOARD_IO = "ipq5018-deco-x20-v4-io.dtsi"
SOURCE_HASHES = {
    BOARD_DTS: "bb0f0ff1c21c795d41e82c919e11a3713c4f12f848bafe7cbc3c102315ddfc62",
    BOARD_IO: "8c9b9a6058b9dddec03a053a8616810c1826694bfeead3195d1b6632209362db",
    "ipq50xx.mk": "46cbf9dab12a7a6f9ac0e9a1a2014ec2311605d1e3b67e6b2856c3066f7cbb5a",
    "initramfs.config": "3bc8c04c26e8d34919015be441ec4c81b0ef2f5fe344652b68647ce035d30961",
}


def checked_read(path, expected):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"expected a regular file at {path}")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"unexpected contents at {path}")
    return data


def git(root, *args):
    return subprocess.check_output(["git", "--no-optional-locks", "-C", root, *args])


def apply(root):
    top = git(root, "rev-parse", "--show-toplevel").decode().rstrip("\n")
    if Path(top).resolve() != root or git(root, "rev-parse", "HEAD").strip().decode() != BASE:
        raise ValueError(f"use the root of an OpenWrt checkout at {BASE}")
    if git(root, "status", "--porcelain=v1", "-z", "--untracked-files=normal"):
        raise ValueError("use a clean OpenWrt checkout")

    originals = {name: checked_read(SOURCE / name, sha) for name, sha in SOURCE_HASHES.items()}
    new_files = {
        root / TARGET / "dts" / BOARD_DTS: originals[BOARD_DTS],
        root / TARGET / "dts" / BOARD_IO: originals[BOARD_IO],
        root / ".config": originals["initramfs.config"],
    }
    image = root / IMAGE_MK
    for path in (*new_files, image):
        if path.parent.resolve(strict=True) != path.parent:
            raise ValueError(f"refusing a symlinked output directory at {path.parent}")
    for path in new_files:
        if path.exists() or path.is_symlink():
            raise ValueError(f"refusing to overwrite {path}")

    baseline = checked_read(image, BASE_IMAGE_MK)
    mode = stat.S_IMODE(image.stat().st_mode)
    present = []
    with tempfile.TemporaryDirectory(prefix=".x20-source-", dir=root) as directory:
        stage = Path(directory)
        image_next = stage / "image-next.mk"
        image_next.write_bytes(baseline + b"\n" + originals["ipq50xx.mk"])
        image_next.chmod(mode)
        for index, data in enumerate(new_files.values()):
            candidate = stage / str(index)
            candidate.write_bytes(data)
            candidate.chmod(0o644)
        try:
            # Save the device entry last. New files use exclusive links so an
            # intervening creation cannot silently overwrite an existing file.
            for index, path in enumerate(new_files):
                candidate = stage / str(index)
                os.link(candidate, path)
                present.append((candidate, path))
            checked_read(image, BASE_IMAGE_MK)
            os.replace(image_next, image)
        finally:
            # The candidate still exists if replacement did not commit.
            if image_next.exists():
                for candidate, path in reversed(present):
                    if not path.is_symlink() and path.exists() and os.path.samefile(candidate, path):
                        path.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("openwrt_tree", type=Path, help="root of a separate clean OpenWrt checkout")
    args = parser.parse_args()
    try:
        root = args.openwrt_tree.resolve(strict=True)
        lock = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            apply(root)
        finally:
            os.close(lock)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"X20 source application refused: {error}\n")
    print("Applied X20 v4 device trees, protected initramfs profile and .config seed")


if __name__ == "__main__":
    main()
