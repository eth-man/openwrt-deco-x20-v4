# Build the X20 v4 radio DTB

Use OpenWrt revision `03e16606c9cdfb02677352f8d66888ba474e25cd`, target `qualcommax/ipq50xx`, with its prepared Linux 6.18.68 source tree. The prepared tree supplies OpenWrt's IPQ5018 DTS and kernel changes. The radio DTB inherits the public QCN6122 extension for firmware paths, Q6 user-domain wiring and interrupts. The board file adds the X20 memory range, oscillator settings, WCSS reservation, boot arguments and two radio bindings. The root uses `qcom,ipq5018-q6-mpd` with the inherited `sleep` and `interconnect` clocks. IPQ5018 uses PD1 and the first QCN6122 uses PD2. The second QCN6122 radio remains disabled.

## Offline build

Set `OPENWRT` to the pinned checkout and `LINUX` to the prepared Linux source directory from that checkout's qualcommax/ipq50xx build. Prepare `target/linux` in the checkout before running the command. Use Python 3.9 or later, `cpp`, `dtc` and `fdtget`. The output directory must already exist outside this repository.

```sh
python3 tools/build_x20_radio_dtb.py \
  --openwrt-tree "$OPENWRT" --linux-tree "$LINUX" \
  --output "$OUT/ipq5018-deco-x20-v4.dtb"
```

The tool verifies the SMEM and WCSS reservations, root and radio properties, distinct PD1/PD2 phandles and firmware names. It refuses an existing output file and prints the resulting SHA-256. Two builds using DTC `1.7.2-g52f07dcc` yielded `b6ca9dfecb8dab956406e1e33ca2df64dbf16edcc60a505c157fd7889eb03dc4`. The base IPQ5018 include emitted three duplicate unit-address warnings for QFPROM subnodes. The board file does not define those subnodes.

For source integration, place `board/ipq5018-deco-x20-v4.dts` next to `ipq5018-qcn6122.dtsi` in `target/linux/qualcommax/dts/` and merge the device stanza into `target/linux/qualcommax/image/ipq50xx.mk`. The pinned subtarget enables the MPD driver, remoteproc, SMEM and SMP2P. The device stanza selects `kmod-ath11k-ahb`, whose OpenWrt dependencies select ath11k, mac80211, QMI helpers and QRTR/SMD. Use matching kernel and module builds. The board stanza leaves `IMAGES` empty.

## Inputs for an integrated board build

| Input | How it is used |
| --- | --- |
| Compatible Q6 and M3 firmware | Supply the matched split `q6_fw.mdt` and segment set plus `m3_fw.mdt` and segments for both hardware families under their `ath11k/*/hw1.0/` paths. The upstream `ath11k-firmware-ipq5018-qcn6122` package provides a candidate set under its existing license. Its firmware bytes differ from the private tested set. Hardware compatibility needs independent qualification. |
| Board data for both radios | The successful private root filesystem supplied a `board.bin` in each hardware-family directory. Provide compatible radio board data locally. The public firmware package comparison did not include those files. |
| Per-unit calibration | Supply the unit's own 128 KiB calibration for each radio. The existing digest-checked `11-ath11k-caldata` helper stages a caller-supplied file for the specific `cal-ahb` request. This is a separate path from `board.bin`. Coordinate data provisioning with module load in the integrated system. |
| Boot and wired access | Integrate a reviewed board flash map, boot image, and Ethernet/DSA port before deploying or using a bridge dependent on wired access. Those are outside this radio slice. |

The generic base driver compiles without the private first-root classifier. Integrate no automatic reboot from PHY absence or a generic timeout. Leave stock peer services, commissioning credentials, stock applications and the household configuration to their separate integration boundary. [Q6 startup note](q6-startup.md)
