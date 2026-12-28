# Build the X20 v4 board DTB

Use OpenWrt revision `03e16606c9cdfb02677352f8d66888ba474e25cd`, target `qualcommax/ipq50xx`, with its prepared Linux 6.18.68 source tree. The prepared tree supplies OpenWrt's IPQ5018 DTS and kernel changes. The radio DTB inherits the public QCN6122 extension for firmware paths, Q6 user-domain wiring and interrupts. The board file adds the X20 memory range, oscillator settings, WCSS reservation, boot arguments and two radio bindings. The root uses `qcom,ipq5018-q6-mpd` with the inherited `sleep` and `interconnect` clocks. IPQ5018 uses PD1 and the first QCN6122 uses PD2. The second QCN6122 radio remains disabled.

## Offline build

Apply the source profile and prepare `target/linux` using the [checkout helper](../README.md#apply-the-source-profile). Set `OPENWRT` to the pinned checkout and `LINUX` to its prepared Linux 6.18.68 directory, normally under `build_dir/target-aarch64_cortex-a53_musl/linux-qualcommax_ipq50xx/`. Use Python 3.9 or later, `cpp`, `dtc` and `fdtget`. The output directory must already exist outside this repository.

```sh
python3 tools/build_x20_radio_dtb.py \
  --openwrt-tree "$OPENWRT" --linux-tree "$LINUX" --checkout-source \
  --output "$OUT/ipq5018-deco-x20-v4.dtb"
```

The tool verifies the SMEM, WCSS and TrustZone reservations, radio bindings and firmware names, the switch and fixed CPU link, and all 16 read-only NAND flags. It refuses an existing output file and prints SHA-256. Builds using DTC 1.7.2 yielded `6827d4f41f792a7d0c8debcb1ce7e0f5ff66b5773ea3e9ef356f23739867ee3d`. Three duplicate QFPROM unit-address warnings come from the base IPQ5018 include.

The pinned subtarget enables MPD, remoteproc, SMEM and SMP2P. The device stanza selects `kmod-dsa-rtl8365mb` and `kmod-ath11k-ahb`. Use matching kernel and module builds. The DTS maps the RTL8367S jacks to `lan1` and `lan2` and connects CPU port 6 to GMAC1 over a fixed 2.5 Gbit/s link. The profile keeps `IMAGES` empty.

## Inputs for an integrated board build

| Input | How it is used |
| --- | --- |
| Compatible Q6 and M3 firmware | Supply the matched split `q6_fw.mdt` and segment set plus `m3_fw.mdt` and segments for both hardware families under their `ath11k/*/hw1.0/` paths. The upstream `ath11k-firmware-ipq5018-qcn6122` package provides a candidate set under its existing license. Its firmware bytes differ from the private tested set. Hardware compatibility needs independent qualification. |
| Board data for both radios | The successful private root filesystem supplied a `board.bin` in each hardware-family directory. Provide compatible radio board data locally. The public firmware package comparison did not include those files. |
| Per-unit calibration | Supply the unit's own prepared 128 KiB calibration for each radio using the runtime contract below. The files serve a separate firmware request from `board.bin`. |
| Boot and wired access | The profile supplies the board's read-only flash map and Ethernet/DSA wiring. Build the initramfs and qualify wired forwarding before relying on it for a stock bridge. The private tested image includes downstream switch and PCS changes whose necessity remains unqualified on this source base. |

The generic base driver compiles without the private first-root classifier. Integrate no automatic reboot from PHY absence or a generic timeout. Leave stock peer services, commissioning credentials, stock applications and the household configuration to their separate integration boundary. [Q6 startup note](q6-startup.md)

## Prepare calibration from your backup

Use a complete 1 MiB software-visible ART backup and the raw six-byte label MAC from the same X20 v4. A trusted capture record must associate the files with the `mp03.3` layout and supply both SHA-256 digests. Keep that record private. The tool checks the files against the record. Same-unit identity depends on the capture provenance because valid ART records contain a common placeholder MAC. A digest list made later from unverified files gives no assurance that they came from one unit.

The private manifest is a JSON object with the following fields. Replace the placeholders with the lowercase SHA-256 digests from your trusted capture.

```json
{
  "board": "tplink,deco-x20-v4",
  "layout": "mp03.3",
  "art_sha256": "<ART digest from the capture record>",
  "label_mac_sha256": "<label-MAC digest from the capture record>"
}
```

```sh
python3 tools/prepare_x20_calibration.py \
  --manifest "$BACKUP_MANIFEST" --art "$LOCAL_ART" --label-mac "$LOCAL_LABEL_MAC" \
  --output "$PRIVATE_NEW_DIRECTORY"
```

The tool requires the verified raw sentinel, unset MAC flag and XOR checksum in both 128 KiB records. It applies the derived MACs, sets the flags and repairs the checksums in the output copies. The new directory is mode `0700` and its files are mode `0600`. Supply `IPQ5018.cal`, `QCN6122.cal` and `SHA256SUMS` using the runtime contract below. The `label-mac.bin` output is optional at runtime. Keep all output outside the source export and Git checkouts. Hardware tests of other layouts are pending.

## Calibration before the radio probe

The selected X20 single-device profile defers `ath11k_ahb` autoload. The `x20-radio` service runs after the network service and attempts to load the module only after publishing both checked files to their expected firmware paths. Keep the single-device profile when using this startup policy.

On the initramfs, supply a root-owned mode `0700` directory at `/tmp/x20-unit-data` with the following regular files. Complete the transfer before starting the service. The expected digests must come from your trusted preparation of this unit's data.

| File | Required content |
| --- | --- |
| `IPQ5018.cal` | Prepared 131,072-byte calibration for the integrated radio |
| `QCN6122.cal` | Prepared 131,072-byte calibration for the external radio |
| `SHA256SUMS` | Exactly two records, each with a lowercase 64-character SHA-256 digest followed by the corresponding filename above |
| `label-mac.bin` | Optional raw six-byte label MAC, used only if present and valid when OpenWrt generates board defaults |

If the files are supplied after the boot service held Wi-Fi, start it explicitly with `service x20-radio start` from wired management. The service verifies both files in private temporary storage before publishing either. It refuses a conflicting existing destination and preserves previous files. Once the service requests the probe, it records the attempt for that boot. Without provisioning the standard LAN still starts. Keep local firmware, board data, calibration and label data outside the source checkout and distributable artifacts.
