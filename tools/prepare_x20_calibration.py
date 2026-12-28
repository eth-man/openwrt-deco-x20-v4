#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Prepare private IPQ5018 and QCN6122 calibration files from an owned ART dump."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import struct


ART_BYTES = 0x100000
BOARD = "tplink,deco-x20-v4"
LAYOUT = "mp03.3"
RECORD_BYTES = 0x20000
CHECKSUM_OFFSET = 0x0A
MAC_OFFSET = 0x0E
MAC_FLAG_OFFSET = 0x3E
RECORDS = (("IPQ5018.cal", 0x1000, 2), ("QCN6122.cal", 0x26800, 3))
PLACEHOLDER = bytes.fromhex("00037f123456")


def read_input(path, limit):
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    with os.fdopen(os.open(path, flags), "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > limit:
            raise ValueError(f"input must be a regular file of at most {limit} bytes")
        data = stream.read(limit + 1)
    if len(data) != info.st_size:
        raise ValueError("input size changed during read")
    return data


def unique_fields(entries):
    fields = dict(entries)
    if len(fields) != len(entries):
        raise ValueError("duplicate field in same-unit backup manifest")
    return fields


def verify_backup(manifest, art, mac):
    expected = {
        "board": BOARD,
        "layout": LAYOUT,
        "art_sha256": hashlib.sha256(art).hexdigest(),
        "label_mac_sha256": hashlib.sha256(mac).hexdigest(),
    }
    if json.loads(manifest, object_pairs_hook=unique_fields) != expected:
        raise ValueError("inputs must match the trusted X20 v4 mp03.3 same-unit backup manifest")


def check_address(mac):
    if not any(mac) or mac[0] & 1 or mac == PLACEHOLDER:
        raise ValueError("label and derived addresses must be nonzero unicast addresses")


def word_xor(record):
    value = 0
    for (word,) in struct.iter_unpack("<H", record):
        value ^= word
    return value


def prepare(art, mac):
    if len(art) != ART_BYTES or len(mac) != 6:
        raise ValueError("expected a full 1 MiB ART dump and a raw six-byte label MAC")
    check_address(mac)
    base = int.from_bytes(mac, "big")
    prepared = {}
    for name, offset, delta in RECORDS:
        data = bytearray(art[offset:offset + RECORD_BYTES])
        if len(data) != RECORD_BYTES or word_xor(data) != 0xFFFF:
            raise ValueError(f"{name} source record failed its length or XOR check")
        if data[MAC_OFFSET:MAC_OFFSET + 6] != PLACEHOLDER or data[MAC_FLAG_OFFSET:MAC_FLAG_OFFSET + 2] != b"\0\0":
            raise ValueError(f"{name} source record does not match the verified raw format")
        address = (base + delta).to_bytes(6, "big")
        check_address(address)
        data[MAC_OFFSET:MAC_OFFSET + 6] = address
        data[MAC_FLAG_OFFSET:MAC_FLAG_OFFSET + 2] = b"\x01\x00"
        struct.pack_into("<H", data, CHECKSUM_OFFSET, 0)
        struct.pack_into("<H", data, CHECKSUM_OFFSET, word_xor(data) ^ 0xFFFF)
        if word_xor(data) != 0xFFFF:
            raise ValueError(f"{name} prepared record failed its XOR check")
        prepared[name] = bytes(data)

    manifest = "".join(f"{hashlib.sha256(data).hexdigest()}  {name}\n" for name, data in prepared.items())
    return {**prepared, "label-mac.bin": mac, "SHA256SUMS": manifest.encode("ascii")}


def write_private(output, files):
    parent = output.parent.resolve(strict=True)
    source = Path(__file__).resolve().parents[1]
    if parent.is_relative_to(source) or any(
        (path / ".git").exists() for path in (parent, *parent.parents)
    ):
        raise ValueError("select an output directory outside the source checkout")
    destination = parent / output.name
    destination.mkdir(mode=0o700)
    created = []
    try:
        destination.chmod(0o700)
        for name, data in files.items():
            path = destination / name
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "wb") as stream:
                created.append(path)
                os.fchmod(stream.fileno(), 0o600)
                stream.write(data)
    except BaseException:
        for path in reversed(created):
            path.unlink()
        destination.rmdir()
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path, help="trusted same-unit X20 v4 mp03.3 backup manifest")
    parser.add_argument("--art", required=True, type=Path, help="local 1 MiB software-visible ART dump")
    parser.add_argument("--label-mac", required=True, type=Path, help="local six-byte base MAC from the same unit")
    parser.add_argument("--output", required=True, type=Path, help="new private directory outside any source checkout")
    args = parser.parse_args()
    try:
        art = read_input(args.art, ART_BYTES)
        mac = read_input(args.label_mac, 6)
        verify_backup(read_input(args.manifest, 4096), art, mac)
        files = prepare(art, mac)
        write_private(args.output, files)
    except (OSError, ValueError, OverflowError) as error:
        parser.exit(1, f"Calibration preparation refused: {error}\n")
    print("Prepared and verified two private radio calibration files and SHA256SUMS")


if __name__ == "__main__":
    main()
