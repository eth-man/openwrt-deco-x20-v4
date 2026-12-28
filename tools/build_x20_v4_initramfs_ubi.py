#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Build a host-side single-volume UBI fixture from an explicit local payload."""
import argparse
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("payload", "output", "ubinize"):
        parser.add_argument("--" + name, required=True, type=Path)
    for name in ("peb", "min-io", "vid-offset", "max-bytes"):
        parser.add_argument("--" + name, required=True, type=int)
    args = parser.parse_args()
    size = args.payload.stat().st_size
    if not args.payload.is_file() or not 0 < size < args.max_bytes:
        parser.error("payload exceeds budget or is empty")
    if not 0 < args.min_io <= args.vid_offset < args.peb or args.peb % args.min_io:
        parser.error("invalid geometry")
    tool = args.ubinize.resolve(strict=True)
    with tempfile.TemporaryDirectory(dir=args.output.parent) as work:
        directory = Path(work)
        shutil.copyfile(args.payload, directory / "payload")
        (directory / "layout").write_text(
            "[payload]\nmode=ubi\nimage=payload\nvol_id=0\nvol_type=static\nvol_name=payload\n"
        )
        subprocess.run([tool, "-p", str(args.peb), "-m", str(args.min_io),
                        "-O", str(args.vid_offset), "-Q", "1", "-o", "result", "layout"],
                       cwd=directory, check=True)
        result = directory / "result"
        if result.stat().st_size > args.max_bytes:
            raise ValueError("packed image exceeds output budget")
        os.link(result, args.output)  # Atomic publication to a new local file only.

if __name__ == "__main__":
    main()
