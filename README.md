# Deco X20 v4 OpenWrt hardware enablement

Source and host-side checks for the TP-Link Deco X20 v4 (IPQ5018). Apply the protected initramfs profile to the pinned OpenWrt base and build the board DTB for review. The profile supplies the Ethernet and radio device descriptions, marks all NAND partitions read-only, and disables factory and sysupgrade image recipes.

The private household OpenWrt image was restored and running on the spare after the 2026-12-29 trial; the newer clean-source split diagnostic failed its physical wired boot check. The working image had previously shown Ethernet, both radios and a household AP. It used a downstream OpenWrt tree based on [commit `03e16606`](https://github.com/openwrt/openwrt/commit/03e16606c9cdfb02677352f8d66888ba474e25cd) with Linux **6.18.68**. That image depends on board-specific work and per-unit inputs that are not in this repository. Its success does not qualify these public drafts as a complete build or installation procedure.

## What is here

| Path | Purpose | Limit |
| --- | --- | --- |
| `board/ipq5018-deco-x20-v4.dts` and `board/ipq5018-deco-x20-v4-io.dtsi` | Board memory, Q6 Multi-PD, both radios, DSA switch, console and read-only NAND map | Hardware qualification pending |
| `board/ipq50xx.mk` and `board/initramfs.config` | X20 initramfs profile with the DSA and ath11k AHB modules | Factory and sysupgrade recipes disabled |
| `tools/apply_x20_source.py` | Applies the device profile, LAN defaults, radio gate and config seed to a clean pinned OpenWrt checkout | Requires an unused `.config` location and the single-device profile |
| `board/02_network` | Puts both jacks on LAN with an optional caller-supplied six-byte label MAC | Uses the kernel-assigned MAC when no valid label is available |
| `board/11-ath11k-caldata` and `board/x20-radio.init` | Stage both digest-checked 128 KiB calibration files and then permit one AHB probe | Missing calibration leaves LAN startup enabled. Wired forwarding still needs a hardware test. |
| `tools/prepare_x20_calibration.py` | Prepares the two radio records from a trusted same-unit backup in a private directory | Supports the verified X20 v4 `mp03.3` layout |
| `tools/verify_x20_port_dtb.py` | Compares a DTB's board identity and complete read-only partition inventory with an independent JSON specification | Requires a populated DTB and trusted board specification |
| `tools/build_x20_radio_dtb.py` | Compiles and checks the radio DTB with a prepared OpenWrt kernel tree | Produces a DTB for offline review |
| `tools/inspect_fit.py` | Checks that a FIT's default configuration references existing kernel and FDT nodes | Does not verify signatures or bootability |
| `tools/build_x20_v4_initramfs_ubi.py` | Packs an explicit local payload into a one-volume UBI layout fixture | Is not a device image builder or flash command |
| `docs/timing-review.md` | Evidence required before considering switch reset or SerDes timing changes | No timing patch is included |
| `docs/q6-startup.md` | Measured Q6 cold-start failure and bounded recovery requirements | The private retry implementation is not a portable public install script |

## Apply the source profile

Use a separate, clean OpenWrt checkout at `03e16606c9cdfb02677352f8d66888ba474e25cd` before configuring it. From this repository run the helper with Python 3.9 or later on Linux. Set `OPENWRT` to the root of that checkout.

```sh
python3 tools/apply_x20_source.py "$OPENWRT"
make -C "$OPENWRT" defconfig
make -C "$OPENWRT" target/linux/prepare
```

The helper installs the board sources, LAN defaults and radio startup service, adds the device entry and creates the initramfs `.config` seed. It checks the exact upstream revision and makefile contents. It refuses local checkout changes, existing destination files or an existing `.config`. Use a dedicated checkout and retain the selected X20 single-device profile. [Build the DTB and prepare local radio inputs](docs/radio-source.md)

## Other host tools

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

### First startup

Both jacks join the normal OpenWrt LAN. The X20 radio service runs after network startup and requires both calibration files to pass size and digest checks before it requests the AHB module. With missing or invalid calibration, it holds Wi-Fi and leaves the wired configuration available. Supply compatible firmware and board data through your private provisioning. [Calibration input contract](docs/radio-source.md#calibration-before-the-radio-probe)

Use the [owner-local preparer](docs/radio-source.md#prepare-calibration-from-your-backup) if you already have a verified ART and label-MAC backup for the same X20 v4. The preparer test generates its own fixtures. Run `python3 -B tests/test_prepare_x20_calibration.py` from this repository on a Linux host.

## Status and release boundary

Source application, `defconfig`, and DTB compilation passed on the pinned checkout. The LAN defaults and radio gate passed tests with synthetic inputs and a mock module probe. Hardware qualification still requires a complete image with compatible local firmware, board data and calibration for both radios, followed by successful physical tests. An intermittent first-start failure has required a guarded warm retry on the private working image. [Q6 startup note](docs/q6-startup.md)

An attended test of a separate private clean-source split diagnostic did not reach wired management during its five-minute observation window. Its failure stage is unknown. The spare returned to stock after a power cycle; the saved working image was then restored with readback and booted. This does not qualify the split image or this public source profile. [Physical boot trial](docs/physical-boot-trial-2026-12-29.md)

Before an installable release, qualify the full build with repeated cold and warm starts, traffic through both Ethernet jacks and both radios, and a recovery path independent of the new image. Record failures and retries alongside passes.

The separate stock-compatibility project provides local AP client observation and source-only IEEE 1905 encoders for base topology, AP BSS inventory and associated clients. Live stock mesh service remains pending. [OpenDeco stock bridge](https://github.com/eth-man/opendeco-stock-bridge)

## License

Original contributions are licensed under GPL-2.0-only; see [LICENSE](LICENSE). Preserve the licenses and attribution of upstream files when integrating a board port. No vendor firmware, calibration data, keys or device backup is included.
