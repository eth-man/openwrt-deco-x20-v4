#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Compile and check the protected X20 v4 board DTB without packaging an image."""

import argparse
import hashlib
from pathlib import Path
import subprocess
import tempfile


SOURCE = Path(__file__).resolve().parents[1] / "board/ipq5018-deco-x20-v4.dts"
DTS_DIR = Path("arch/arm64/boot/dts/qcom")
OPENWRT_DTS = Path("target/linux/qualcommax/dts")


def output(*argv):
    return subprocess.check_output(argv, text=True).strip()


def verify(dtb, fdtget):
    def get(node, name, kind="s"):
        return output(fdtget, "-t", kind, dtb, node, name).split()

    def symbol(name):
        node, = get("/__symbols__", name)
        return node

    root = symbol("q6v5_wcss")
    wcss = symbol("q6_region")
    smem = "/reserved-memory/smem@4ab00000"
    switch = symbol("mdio1") + "/switch@1d"
    cpu_port = switch + "/ports/port@6"
    expected = {
        ("/", "compatible", "s"): ["tplink,deco-x20-v4", "qcom,ipq5018"],
        ("/memory@40000000", "reg", "x"): ["0", "40000000", "0", "20000000"],
        (smem, "reg", "x"): ["0", "4ab00000", "0", "100000"],
        (smem, "no-map", "x"): [],
        (wcss, "reg", "x"): ["0", "4b000000", "0", "3900000"],
        (wcss, "no-map", "x"): [],
        (symbol("tz_region"), "reg", "x"): ["0", "4ac00000", "0", "400000"],
        (root, "compatible", "s"): ["qcom,ipq5018-q6-mpd"],
        (root, "status", "s"): ["okay"],
        (root, "memory-region", "x"): get(wcss, "phandle", "x"),
        (root, "boot-args", "x"): ["1", "4", "2", "f", "0", "0"],
        (root, "firmware-name", "s"): [
            "ath11k/IPQ5018/hw1.0/q6_fw.mdt",
            "ath11k/IPQ5018/hw1.0/m3_fw.mdt",
            "ath11k/QCN6122/hw1.0/m3_fw.mdt",
        ],
        (root, "clock-names", "s"): ["sleep", "interconnect"],
        (symbol("sleep_clk"), "clock-frequency", "u"): ["32000"],
        (symbol("xo_board_clk"), "clock-div", "u"): ["4"],
        (symbol("xo_board_clk"), "clock-mult", "u"): ["1"],
        (symbol("wifi1"), "qcom,m3-dump-addr", "x"): ["4e200000"],
        (symbol("wifi2"), "status", "s"): ["disabled"],
        (switch, "reg", "x"): ["1d"],
        (switch, "reset-gpios", "x"): get(symbol("tlmm"), "phandle", "x") + ["27", "1"],
        (switch + "/ports/port@0", "label", "s"): ["lan1"],
        (switch + "/ports/port@1", "label", "s"): ["lan2"],
        (cpu_port, "ethernet", "x"): get(symbol("gmac1"), "phandle", "x"),
        (cpu_port, "phy-mode", "s"): ["2500base-x"],
        (cpu_port + "/fixed-link", "speed", "u"): ["2500"],
    }
    for label, domain, bdf in (("wifi", 1, "4c000000"), ("wifi1", 2, "4d200000")):
        wifi = symbol(label)
        pd = symbol(f"q6_wcss_pd{domain}")
        if pd != f"{root}/pd-{domain}":
            raise ValueError(f"unexpected power domain for {label}")
        expected[wifi, "status", "s"] = ["okay"]
        expected[wifi, "qcom,rproc", "x"] = get(pd, "phandle", "x")
        expected[wifi, "qcom,ath11k-fw-memory-mode", "u"] = ["1"]
        expected[wifi, "qcom,bdf-addr", "x"] = [bdf]

    for (node, name, kind), value in expected.items():
        if get(node, name, kind) != value:
            raise ValueError(f"unexpected {node} {name}")

    parts = symbol("qpic_nand") + "/nand@0/partitions"
    children = output(fdtget, "-l", dtb, parts).split()
    if len(children) != 16:
        raise ValueError("unexpected NAND partition count")
    for name in children:
        props = output(fdtget, "-p", dtb, parts + "/" + name).split()
        if "read-only" not in props:
            raise ValueError(f"NAND partition {name} is writable")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--openwrt-tree", type=Path, required=True, help="pinned OpenWrt source checkout")
    parser.add_argument("--linux-tree", type=Path, required=True, help="prepared qualcommax Linux source")
    parser.add_argument("--checkout-source", action="store_true", help="use the board source installed in OpenWrt")
    parser.add_argument("--output", type=Path, required=True, help="new .dtb path outside the repository")
    parser.add_argument("--cpp", default="cpp")
    parser.add_argument("--dtc", default="dtc")
    parser.add_argument("--fdtget", default="fdtget")
    args = parser.parse_args()
    if args.output.suffix != ".dtb" or args.output.exists():
        parser.error("output must be a new .dtb file")
    if args.output.resolve().is_relative_to(SOURCE.parents[1]):
        parser.error("put the build result outside this repository")
    source = args.openwrt_tree / OPENWRT_DTS / SOURCE.name if args.checkout_source else SOURCE

    try:
        with tempfile.TemporaryDirectory(prefix="x20-radio-dtb-") as tmp:
            dts = Path(tmp) / "radio.dts"
            dtb = dts.with_suffix(".dtb")
            subprocess.run([
                args.cpp, "-nostdinc", "-undef", "-D__DTS__", "-x", "assembler-with-cpp",
                "-I", args.linux_tree / "include", "-I", args.linux_tree / DTS_DIR,
                "-I", args.openwrt_tree / OPENWRT_DTS, source, "-o", dts,
            ], check=True)
            subprocess.run([args.dtc, "-@", "-I", "dts", "-O", "dtb", "-o", dtb, dts], check=True)
            verify(dtb, args.fdtget)
            data = dtb.read_bytes()
        with args.output.open("xb") as stream:
            stream.write(data)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"radio DTB build failed: {error}\n")
    print(f"{hashlib.sha256(data).hexdigest()}  {args.output}")


if __name__ == "__main__":
    main()
