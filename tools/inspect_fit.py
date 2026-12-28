#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Inspect a local FIT and emit only aggregate metadata."""
import argparse
import json
import subprocess

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fit", required=True)
    parser.add_argument("--fdtget", required=True)
    args = parser.parse_args()
    def read(*options):
        return subprocess.check_output([args.fdtget, *options], text=True).split()
    images = read("-l", args.fit, "/images")
    configs = read("-l", args.fit, "/configurations")
    selected = read(args.fit, "/configurations", "default")
    if len(selected) != 1 or selected[0] not in configs or not images:
        raise ValueError("incomplete FIT")
    for prop in ("kernel", "fdt"):
        link = read(args.fit, "/configurations/" + selected[0], prop)
        if len(link) != 1 or link[0] not in images:
            raise ValueError("invalid default configuration reference")
    print(json.dumps({"images": len(images), "configurations": len(configs)}))

if __name__ == "__main__":
    main()
