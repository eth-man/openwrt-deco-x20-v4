#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Compare a local DTB to an independently supplied fixed-partitions specification."""
import argparse
import json
import subprocess
from pathlib import Path

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("dtb", "table", "fdtget"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    spec = json.loads(args.table.read_text())
    def read(*options):
        return subprocess.check_output([args.fdtget, *options], text=True).split()
    if read(args.dtb, "/", "compatible")[:2] != ["tplink,deco-x20-v4", "qcom,ipq5018"]:
        raise ValueError("board mismatch")
    parent = spec["node"]
    parts = spec["partitions"]
    children = read("-l", args.dtb, parent)
    if not parts or set(parts) != set(children):
        raise ValueError("partition inventory mismatch")
    for name, cells in parts.items():
        node = parent + "/" + name
        actual = [int(x, 16) for x in read("-t", "x", args.dtb, node, "reg")]
        if actual != cells or "read-only" not in read("-p", args.dtb, node):
            raise ValueError("partition range or protection mismatch")
    print("Board and read-only partition checks passed")

if __name__ == "__main__":
    main()
