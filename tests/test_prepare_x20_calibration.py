"""Synthetic tests for the owner-local calibration preparer."""

import functools
import hashlib
import json
import operator
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory


SCRIPT = Path(__file__).resolve().parents[1] / "tools/prepare_x20_calibration.py"
BASE = bytes.fromhex("021234fffffe")
POSITIONS = {10, 11, 14, 15, 16, 17, 18, 19, 62, 63}
RECORDS = (("IPQ5018.cal", 0x1000, 2), ("QCN6122.cal", 0x26800, 3))


def xor(data):
    return functools.reduce(operator.xor, struct.unpack("<65536H", data))


def fixture():
    art = bytearray(0x100000)
    for _, offset, delta in RECORDS:
        record = bytearray(bytes([delta]) * 0x20000)
        record[14:20] = bytes.fromhex("00037f123456")
        record[62:64] = b"\0\0"
        struct.pack_into("<H", record, 10, xor(record) ^ int.from_bytes(record[10:12], "little") ^ 0xFFFF)
        assert xor(record) == 0xFFFF
        art[offset:offset + 0x20000] = record
    return bytes(art)


def manifest(art, mac):
    return {
        "board": "tplink,deco-x20-v4",
        "layout": "mp03.3",
        "art_sha256": hashlib.sha256(art).hexdigest(),
        "label_mac_sha256": hashlib.sha256(mac).hexdigest(),
    }


def check(root):
    art_file, mac_file, sidecar = (root / name for name in ("ART.bin", "label.bin", "manifest.json"))
    art = fixture()

    def put(art_data, mac_data, meta=None):
        art_file.write_bytes(art_data)
        mac_file.write_bytes(mac_data)
        sidecar.write_text(json.dumps(manifest(art_data, mac_data) if meta is None else meta))

    def invoke(name, ok=False, supplied_art=art_file, supplied_manifest=sidecar):
        output = root / name
        job = subprocess.run([
            sys.executable, SCRIPT, "--manifest", supplied_manifest, "--art", supplied_art,
            "--label-mac", mac_file, "--output", output,
        ], text=True, capture_output=True)
        assert (job.returncode == 0) == ok, (name, job.stderr)
        if not ok:
            assert not output.exists(), name
        return output

    put(art, BASE)
    output = invoke("prepared", True)
    assert (output.stat().st_mode & 0o777) == 0o700
    assert all((f.stat().st_mode & 0o777) == 0o600 for f in output.iterdir())
    assert (output / "label-mac.bin").read_bytes() == BASE
    for name, offset, delta in RECORDS:
        old = art[offset:offset + 0x20000]
        new = (output / name).read_bytes()
        assert len(new) == len(old) and xor(old) == xor(new) == 0xFFFF
        assert new[14:20] == (int.from_bytes(BASE, "big") + delta).to_bytes(6, "big")
        assert new[62:64] == b"\x01\0"
        assert {i for i, (a, b) in enumerate(zip(old, new)) if a != b} <= POSITIONS
    subprocess.run(["sha256sum", "-c", "SHA256SUMS"], cwd=output, check=True, capture_output=True)
    assert art_file.read_bytes() == art and mac_file.read_bytes() == BASE
    first = {f.name: f.read_bytes() for f in output.iterdir()}
    repeat = subprocess.run([
        sys.executable, SCRIPT, "--manifest", sidecar, "--art", art_file,
        "--label-mac", mac_file, "--output", output,
    ], capture_output=True)
    assert repeat.returncode != 0 and {f.name: f.read_bytes() for f in output.iterdir()} == first

    for name, offset, _ in RECORDS:
        corrupt = bytearray(art)
        corrupt[offset + 100] ^= 1
        put(corrupt, BASE)
        invoke("bad-" + name)
        for field in (14, 62):
            altered = bytearray(art)
            # Two byte toggles in the same word lane preserve the record XOR.
            altered[offset + field] ^= 2
            altered[offset + 10] ^= 2
            assert xor(altered[offset:offset + 0x20000]) == 0xFFFF
            put(altered, BASE)
            invoke(f"wrong-raw-format-{name}-{field}")
    for name, data in (("short-art", art[:-1]), ("long-art", art + b"\0")):
        put(data, BASE)
        invoke(name)
    for idx, mac in enumerate((bytes(6), bytes.fromhex("010000000000"), bytes.fromhex("fefffffffffe"), b"12345")):
        put(art, mac)
        invoke(f"mac-{idx}")

    info = manifest(art, BASE)
    changed_art = bytearray(art)
    changed_art[-1] ^= 1
    put(changed_art, BASE, info)
    invoke("wrong-dump")
    put(art, bytes.fromhex("021234fffffd"), info)
    invoke("wrong-label")
    put(art, BASE, {**info, "board": "tplink,deco-x20-v3"})
    invoke("wrong-board")
    put(art, BASE, {**info, "layout": "other"})
    invoke("wrong-layout")
    put(art, BASE)
    invoke("missing-manifest", supplied_manifest=root / "missing.json")
    link = root / "art-link"
    link.symlink_to(art_file)
    invoke("symlink-input", supplied_art=link)
    sidecar.write_text(sidecar.read_text().rstrip("}") + ', "layout": "mp03.3"}')
    invoke("duplicate-field")
    put(art, BASE)
    invoke(SCRIPT.parents[1] / ".test-private-output-refused")
    repo = root / "repo-fixture"
    (repo / ".git").mkdir(parents=True)
    invoke(repo / "private-data")


if __name__ == "__main__":
    with TemporaryDirectory(prefix="x20-cal-fixture-") as tmp:
        check(Path(tmp))
    print("PASS prepared bytes, permissions, digest manifest, input immutability and refusal cases")
