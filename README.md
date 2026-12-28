# Deco X20 v4 OpenWrt hardware enablement

Source drafts and host-side checks for the TP-Link Deco X20 v4 (IPQ5018). Build the [radio DTB](docs/radio-source.md) against the pinned OpenWrt base. The device definition sets `IMAGES :=` and produces no flashable image.

The X20 v4 port has also been tested privately on a spare unit, including Ethernet, both radios and a household AP. That image used a downstream OpenWrt tree based on [commit `03e16606`](https://github.com/openwrt/openwrt/commit/03e16606c9cdfb02677352f8d66888ba474e25cd) with Linux **6.18.68**. Those tests depend on board-specific work and per-unit inputs that are not in this repository. They do not qualify these public drafts as a complete build or installation procedure.

## What is here

| Path | Purpose | Limit |
| --- | --- | --- |
| `board/ipq5018-deco-x20-v4.dts` | Board memory, Q6 Multi-PD, and the two ath11k radios | Flash and Ethernet integration remain separate |
| `board/ipq50xx.mk` | Draft qualcommax device entry with `kmod-ath11k-ahb` | Installable images disabled |
| `board/02_network` | X20-only board defaults for two LAN ports and a caller-supplied six-byte label MAC | Requires integration with OpenWrt's board helpers |
| `board/11-ath11k-caldata` | Installs one caller-supplied, digest-checked 128 KiB radio calibration file into a private runtime tree | Does not create calibration, supply firmware or choose a BDF |
| `tools/verify_x20_port_dtb.py` | Compares a DTB's board identity and complete read-only partition inventory with an independent JSON specification | Requires a populated DTB and trusted board specification |
| `tools/build_x20_radio_dtb.py` | Compiles and checks the radio DTB with a prepared OpenWrt kernel tree | Produces a DTB for offline review |
| `tools/inspect_fit.py` | Checks that a FIT's default configuration references existing kernel and FDT nodes | Does not verify signatures or bootability |
| `tools/build_x20_v4_initramfs_ubi.py` | Packs an explicit local payload into a one-volume UBI layout fixture | Is not a device image builder or flash command |
| `docs/timing-review.md` | Evidence required before considering switch reset or SerDes timing changes | No timing patch is included |
| `docs/q6-startup.md` | Measured Q6 cold-start failure and bounded recovery requirements | The private retry implementation is not a portable public install script |

## Try the host tools

Use Python 3 and your own local inputs. `fdtget` comes from `dtc`; `ubinize` comes from `mtd-utils`. Keep board specifications, radio calibration and generated images outside the checkout.

```sh
python3 tools/verify_x20_port_dtb.py --help
python3 tools/build_x20_radio_dtb.py --help
python3 tools/inspect_fit.py --help
python3 tools/build_x20_v4_initramfs_ubi.py --help
sh -n board/02_network
sh -n board/11-ath11k-caldata
```

The DTB checker expects `--table` to name a JSON object with `node` (the fixed-partitions node path) and `partitions` (every child name mapped to its integer `reg` cells). It rejects a missing or extra child, a changed range, or a child without `read-only`. Supply the exact table for the board being checked:

```sh
python3 tools/verify_x20_port_dtb.py \
  --dtb "$LOCAL_DTB" --fdtget "$(command -v fdtget)" --table "$LOCAL_PARTITION_TABLE"
python3 tools/inspect_fit.py --fit "$LOCAL_FIT" --fdtget "$(command -v fdtget)"
```

The UBI tool requires `--payload`, a new `--output` path, `--ubinize`, and explicit `--peb`, `--min-io`, `--vid-offset` and `--max-bytes` values. Use independently verified geometry. Its result is an offline layout fixture and must not be written to a device.

The board fragments are integration inputs, not standalone setup scripts. `02_network` needs `X20_SYSTEM_LIB`, `X20_UCI_LIB` and `X20_LABEL_MAC_FILE`; the last points to this unit's raw six-byte MAC. `11-ath11k-caldata` needs the matching `FIRMWARE` request, `X20_FIRMWARE_DIR` and one radio's `X20_*_CAL_FILE` and `X20_*_CAL_SHA256`. Missing or mismatched inputs fail closed. Do not commit those inputs or generated outputs.

## Status and release boundary

The radio DTB compiled against the pinned IPQ5018 source tree, and the host tools and board fragments passed synthetic fixture checks. Hardware qualification still requires an integrated OpenWrt build, a working boot and Ethernet path, and compatible local firmware, board data and calibration for both radios. An intermittent first-start failure has required a guarded warm retry on the private test image. [Q6 startup note](docs/q6-startup.md)

Before an installable release, the board description, switch/CPU link, flash layout, radios, firmware and calibration flow need reviewed source provenance and integration. The complete build then needs repeated cold and warm tests, traffic through both Ethernet jacks, both Wi-Fi radios, and a recovery path independent of the new image. Record failures and retries alongside passes.

Stock Deco compatibility is a separate project: [opendeco-stock-bridge](https://github.com/eth-man/opendeco-stock-bridge). That repository currently publishes diagnostics, not a stock mesh implementation.

## License

Original contributions are licensed under GPL-2.0-only; see [LICENSE](LICENSE). Preserve the licenses and attribution of upstream files when integrating a board port. No vendor firmware, calibration data, keys or device backup is included.
