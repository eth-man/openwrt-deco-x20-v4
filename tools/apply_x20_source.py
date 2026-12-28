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
BASE_ATH_MK = "8e080f3466b0ea599ab4f110a11b83f1973d6d60932a0aeeec48c87a3e1492e5"
SOURCE = Path(__file__).resolve().parents[1] / "board"
TARGET = Path("target/linux/qualcommax")
IMAGE_MK = TARGET / "image/ipq50xx.mk"
ATH_MK = Path("package/kernel/mac80211/ath.mk")
BASE_FILES = TARGET / "ipq50xx/base-files"
BOARD_DTS = "ipq5018-deco-x20-v4.dts"
BOARD_IO = "ipq5018-deco-x20-v4-io.dtsi"
SOURCE_HASHES = {
    BOARD_DTS: "bb0f0ff1c21c795d41e82c919e11a3713c4f12f848bafe7cbc3c102315ddfc62",
    BOARD_IO: "8c9b9a6058b9dddec03a053a8616810c1826694bfeead3195d1b6632209362db",
    "ipq50xx.mk": "46cbf9dab12a7a6f9ac0e9a1a2014ec2311605d1e3b67e6b2856c3066f7cbb5a",
    "initramfs.config": "3bc8c04c26e8d34919015be441ec4c81b0ef2f5fe344652b68647ce035d30961",
    "02_network": "390c87346498fc8ff7cec832fda8153a1059504be5edf01daa9495c61a52985e",
    "11-ath11k-caldata": "4c213a0a182d06d7a108bad4e510aa5aa820651035057511103f6283e5979063",
    "x20-radio.init": "ddc21f48ace412bc6f607de96f8b78c05d05dc5f93f7d594a8ea14977ee0b3a0",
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


def apply_files(root, new_files, replacements):
    with tempfile.TemporaryDirectory(prefix=".x20-source-", dir=root) as directory:
        stage = Path(directory)
        pending = []
        for number, (path, (data, mode)) in enumerate({**new_files, **replacements}.items()):
            new = stage / f"{number}.new"
            new.write_bytes(data)
            new.chmod(mode)
            backup = None
            if path in replacements:
                backup = stage / f"{number}.original"
                os.link(path, backup)
            pending.append((path, new, backup, new.stat()))

        applied = []
        try:
            for path, new, backup, identity in pending:
                applied.append((path, backup, identity))
                if backup is None:
                    os.link(new, path)
                elif not path.is_symlink() and os.path.samefile(path, backup):
                    os.replace(new, path)
                else:
                    raise ValueError(f"destination changed during application: {path}")
        except BaseException:
            for path, backup, identity in reversed(applied):
                if path.is_symlink() or not path.exists() or not os.path.samestat(path.stat(), identity):
                    continue
                if backup is None:
                    path.unlink()
                else:
                    os.replace(backup, path)
            raise


def apply(root):
    top = git(root, "rev-parse", "--show-toplevel").decode().rstrip("\n")
    if Path(top).resolve() != root or git(root, "rev-parse", "HEAD").strip().decode() != BASE:
        raise ValueError(f"use the root of an OpenWrt checkout at {BASE}")
    if git(root, "status", "--porcelain=v1", "-z", "--untracked-files=normal"):
        raise ValueError("use a clean OpenWrt checkout")

    originals = {name: checked_read(SOURCE / name, sha) for name, sha in SOURCE_HASHES.items()}
    new_files = {
        root / TARGET / "dts" / BOARD_DTS: (originals[BOARD_DTS], 0o644),
        root / TARGET / "dts" / BOARD_IO: (originals[BOARD_IO], 0o644),
        root / ".config": (originals["initramfs.config"], 0o644),
        root / BASE_FILES / "etc/board.d/05_x20_network": (originals["02_network"], 0o755),
        root / BASE_FILES / "lib/functions/x20-caldata.sh": (originals["11-ath11k-caldata"], 0o644),
        root / BASE_FILES / "etc/init.d/x20-radio": (originals["x20-radio.init"], 0o755),
    }
    image = root / IMAGE_MK
    ath = root / ATH_MK
    for path in (*new_files, image, ath):
        if path.parent.resolve(strict=True) != path.parent:
            raise ValueError(f"refusing a symlinked output directory at {path.parent}")
    for path in new_files:
        if path.exists() or path.is_symlink():
            raise ValueError(f"refusing to overwrite {path}")

    baseline = checked_read(image, BASE_IMAGE_MK)
    ath_base = checked_read(ath, BASE_ATH_MK)
    autoload = b"  AUTOLOAD:=$(call AutoProbe,ath11k_ahb)\n"
    if ath_base.count(autoload) != 1:
        raise ValueError("expected a single pinned ath11k AHB autoload entry")
    opt_out = (
        b"  AUTOLOAD:=$(if $(filter y,$(CONFIG_TARGET_qualcommax_ipq50xx_DEVICE_tplink_deco-x20-v4)),,"
        b"$(call AutoProbe,ath11k_ahb))\n"
    )
    apply_files(root, new_files, {
        ath: (ath_base.replace(autoload, opt_out, 1), stat.S_IMODE(ath.stat().st_mode)),
        image: (baseline + b"\n" + originals["ipq50xx.mk"], stat.S_IMODE(image.stat().st_mode)),
    })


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
    print("Applied X20 v4 protected initramfs profile, LAN defaults and gated AHB startup")


if __name__ == "__main__":
    main()
