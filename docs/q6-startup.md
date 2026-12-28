# X20 v4 Q6 radio startup and recovery

**Status:** observed on one privately tested Deco X20 v4 port. This is a board and image qualification issue; it is not evidence that every Qualcomm radio driver or X20 v4 unit fails this way. The source draft in this repository does not include the tested kernel changes, a complete image, or an installable recovery service.

## Tested stack

The observed private image used an OpenWrt qualcommax tree based on [commit `03e16606`](https://github.com/openwrt/openwrt/commit/03e16606c9cdfb02677352f8d66888ba474e25cd), Linux **6.18.68**, and an OpenWrt GCC 15.3.0 toolchain. Its wireless modules reported a backports base of `v7.2-0-g8d3ae59288f1`. The image also contained downstream board, remote-processor and radio changes absent from this repository. These version numbers identify the tested stack, not a claim that upstream OpenWrt at that commit ships a working X20 v4 image or that the failure reproduces on another kernel.

## Observed failure

Intermittent first-root failures were recorded on both cold and warm boots. The Wi-Fi remote processor's firmware load and protected start returned success, but its ready wait timed out (`-110`). The root remote processor stayed offline and neither Wi-Fi PHY appeared. Wired management could still return. The same verified image subsequently reached a healthy root and both radio user domains after a bounded warm reboot. Other cold boots have succeeded on their first attempt. The reason for the intermittent no-progress start is still unknown.

This distinction matters when testing an ath11k or Q6 change: an Ethernet link, a successful firmware-load return, or a shell exit code alone does not establish radio health. Record the first cold attempt and any warm retry as separate boots.

## What the bench recovery does

The private test image has a recovery service invoked after one radio module probe. It accepts a failure only when the image, board, stock fallback and boot helper match their locally verified identities; the kernel's classified `no_progress` result is affirmative; the root remote processor is offline; and both PHYs are absent. Unknown, partial and mismatched states are left running for inspection. It saves a boot record, increments a persistent retry counter, re-arms a verified one-shot OpenWrt boot and requests a warm reboot. The budget is three retries; a healthy dual-PHY boot clears the counter. The one-shot boot helper restores the stock boot selection **before** it loads the test image.

That recovery has succeeded in attended warm and cold failure trials. The three-retry cap was exercised in an offline fixture, not by deliberately exhausting retries on hardware. The policy is a mitigation, not a Q6 root-cause fix or a measured cold-boot success rate. It does not cover failures before Linux starts, a damaged boot environment, power loss during an environment write, or an unverified image. A plain `reboot` is not an equivalent retry when the normal boot selection points back to stock.

## Requirement for a public image

Any image that relies on this warm retry must ship a reviewed, bounded recovery service **with** its exact kernel failure classifier and a separately verified boot/fallback contract. The current private service has hard pins to one test image, flash layout and one-shot helper; copying it into this source draft would not make another build safe. Until those pieces are public and integrated, there is no supported recovery script or installation procedure in this repository.

The public implementation must:

1. Classify a no-progress first-root failure from fresh, valid kernel state; never reboot solely because a PHY is slow to appear.
2. Verify the running board, active image, recovery slot and one-shot boot helper before changing persistent boot state.
3. Serialize checks and state changes, reject duplicate handling of the same boot ID, bound retries across reboots, preserve a failed-boot log, stop on a partial or unknown state, and clear the budget only after both expected PHYs and the root are healthy.
4. Prove that an interrupted retry and an exhausted budget leave a usable fallback, then exercise first-attempt cold boots and both Ethernet jacks with the radio service enabled.

For now, treat first-attempt cold radio reliability as **unqualified**. Do not advertise a driver patch, a reboot loop, or this repository's board drafts as a complete fix.

## What OpenWrt reviewers still need

* A reproducible, source-only X20 v4 board series: independently reviewed flash layout, switch/CPU-port wiring, network defaults, firmware/calibration provisioning and an image recipe. Keep unit-specific inputs outside the source tree.
* The exact Q6/root and radio driver delta split from board policy, with matched cold and warm boot logs showing the ready deadline, failure cleanup, remote-processor state and both PHYs. A proven kernel fix would be preferable to a userspace retry. Do not carry a board-wide delay or reboot rule based on one successful retry.
* If the no-progress failure remains, a separate opt-in OpenWrt recovery service with the classifier, boot backend, fallback and retry gates above. Its service must be tested against interrupted state writes, duplicate invocation, exhausted budget and unrelated radio failures before it is enabled by default.
* Repeat first-attempt power-off boots and warm boots with both Ethernet jacks and both radios under traffic. Report first-try results separately from recoveries and include the exact kernel, OpenWrt base, board revision, radio firmware provenance and failure logs without device secrets.
