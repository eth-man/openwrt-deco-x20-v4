# Deco X20 v4 hardware enablement

**Hardware bring-up draft.** The minimal X20 v4 device tree compiled and the host tools passed offline fixture tests. Full OpenWrt build and on-device qualification of these sources are pending.

## Status and tests

Document measured wired and radio behavior by exact candidate, boot path and board revision. Record retries and cold failures. Require redistributable source provenance, independent recovery and per-unit calibration handling before advertising installation.

## Build and inputs

Document the pinned public source, tool versions, license inventory and offline test entry point with the first source release. Keep owner-supplied radio inputs on the owner’s machine outside the checkout.

## Related project

[opendeco-stock-bridge](https://github.com/eth-man/opendeco-stock-bridge)

## License and contributions

The license for original contributions is GPL-2.0-only. Preserve existing licenses and notices on upstream files and patches.

## Hardware source drafts

The board and host tools are offline integration drafts. The DTS includes the upstream IPQ5018 SoC description and supplies board identity only. Ethernet wiring, flash partitions, RAM and radio setup still need independently sourced board definitions. Place the DTS in the qualcommax DTS directory and include the stanza in the ipq50xx image definitions for build review. The stanza selects the upstream FIT builder and leaves installable images disabled.

| Component | Inputs and result |
| --- | --- |
| board/02_network | X20 board.d fragment for a trusted caller. Set X20_SYSTEM_LIB and X20_UCI_LIB to the OpenWrt helper files and X20_LABEL_MAC_FILE to this unit’s six raw bytes. Sets two LAN ports and runtime MAC defaults on the matching board. |
| board/11-ath11k-caldata | Supply X20_SYSTEM_LIB, X20_FIRMWARE_DIR and the kernel FIRMWARE request. For each radio supply X20_SOC_CAL_FILE / X20_SOC_CAL_SHA256 or X20_PCI_CAL_FILE / X20_PCI_CAL_SHA256 from trusted local provisioning. Each private file must already be a validated, final 128 KiB calibration for the selected unit and radio, including required MAC-field preparation. Use a private, root-controlled runtime tree. The hook checks length and digest and installs once. BDF and runtime firmware provisioning are separate. |
| tools/verify_x20_port_dtb.py | Supply --dtb, --fdtget and --table. Table schema uses a node path and a partitions object mapping each exact child name to its integer reg cells. Checks board compatibility, the entire child set, ranges and read-only properties. A full board partition check requires a populated DTB. |
| tools/inspect_fit.py | Supply --fit and --fdtget. Checks that the default configuration names existing kernel and FDT image nodes and emits counts only. Signature verification is outside this inspector. |
| tools/build_x20_v4_initramfs_ubi.py | Supply --payload, --output, --ubinize, --peb, --min-io, --vid-offset and --max-bytes. Geometry and budget are in bytes. Use an independently built test payload and private output directory. Produces a single static volume named payload as an offline layout fixture. Boot compatibility and installation require separate work. |

Keep existing generic OpenWrt hooks for other boards. Merge only the X20 logic into board dispatch and arrange trusted provisioning of the variables before deployment. The drafts have been exercised with synthetic files and stub UCI helpers. Full OpenWrt build and hardware integration remain pending. See the [timing patch review](docs/timing-review.md).
