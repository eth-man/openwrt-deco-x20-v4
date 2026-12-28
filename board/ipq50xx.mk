# SPDX-License-Identifier: GPL-2.0-only
# Initramfs integration candidate. Keep factory and sysupgrade images disabled.
define Device/tplink_deco-x20-v4
	$(call Device/FitImage)
	DEVICE_VENDOR := TP-Link
	DEVICE_MODEL := Deco X20
	DEVICE_VARIANT := v4
	SOC := ipq5018
	DEVICE_DTS := ipq5018-deco-x20-v4
	DEVICE_DTS_CONFIG := config@mp03.3
	DEVICE_PACKAGES := kmod-dsa-rtl8365mb kmod-ath11k-ahb
	IMAGES :=
endef
TARGET_DEVICES += tplink_deco-x20-v4
