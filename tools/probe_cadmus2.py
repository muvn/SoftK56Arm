#!/usr/bin/env python3
"""
Cadmus2 (Conexant HSF USB 0572:1300) Hardware Probe & Firmware Loader
"""

import re
import sys
import time
import usb.core
import usb.util

VID = 0x0572
PID = 0x1300

# CD2REQUESTTYPE enum from usbhalos.h
CD2_GET_INFORMATION = 0
CD2_UPLOAD_FIRMWARE = 1
CD2_CONTROL_SCRIPT  = 2
CD2_READ_EEPROM     = 3
CD2_WRITE_EEPROM    = 4
CD2_RESET           = 5
CD2_WAKEONRING      = 6

def load_rom_image_from_header(path: str) -> bytes:
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        text = f.read()
    m = re.search(r"unsigned\s+char\s+ROM_IMAGE\s*\[\s*\]\s*=\s*\{(.*?)\};", text, re.S)
    if not m:
        raise ValueError(f"ROM_IMAGE[] not found in {path}")
    hex_bytes = re.findall(r"0x([0-9a-fA-F]{2})", m.group(1))
    return bytes(int(b, 16) for b in hex_bytes)

def get_info(dev, idx=0) -> bytes:
    # USB_TYPE_VENDOR | USB_DIR_IN | USB_RECIP_DEVICE = 0xC0
    data = dev.ctrl_transfer(0xC0, CD2_GET_INFORMATION, 0, idx, 5, timeout=1000)
    return bytes(data)

def main():
    fw_path = sys.argv[1] if len(sys.argv) > 1 else "/tmp/c2firmware.h"
    dev = usb.core.find(idVendor=VID, idProduct=PID)
    if dev is None:
        print(f"Device {VID:04x}:{PID:04x} not found!")
        sys.exit(1)

    print(f"Found device: {VID:04x}:{PID:04x} (bus={dev.bus}, addr={dev.address})")

    for cfg in dev:
        for intf in cfg:
            if dev.is_kernel_driver_active(intf.bInterfaceNumber):
                print(f"Detaching kernel driver from interface {intf.bInterfaceNumber}")
                dev.detach_kernel_driver(intf.bInterfaceNumber)

    try:
        cfg = dev.get_active_configuration()
        print(f"Active configuration: {cfg.bConfigurationValue}")
    except usb.core.USBError:
        dev.set_configuration(1)
    usb.util.claim_interface(dev, 0)
    usb.util.claim_interface(dev, 1)

    info = None
    for idx in range(3):
        for req_type in (0xC0, 0xC1):
            for length in (5, 4):
                try:
                    data = dev.ctrl_transfer(req_type, CD2_GET_INFORMATION, 0, idx, length, timeout=1000)
                    info = bytes(data)
                    print(f"CD2_GET_INFORMATION ok (req_type=0x{req_type:02x}, idx={idx}, len={len(info)}): {info.hex(' ')}")
                    break
                except usb.core.USBError as e:
                    print(f"CD2_GET_INFORMATION fail (req_type=0x{req_type:02x}, idx={idx}, len={length}): {e}")
            if info is not None:
                break
        if info is not None:
            break
    if info is None:
        print("All CD2_GET_INFORMATION attempts failed!")
        sys.exit(1)

    if info[2] == 0x01:
        if info[3] != 0x03:
            print(f"Unrecognized minor version: 0x{info[3]:02x}")
            sys.exit(1)
        fw = load_rom_image_from_header(fw_path)
        print(f"Loaded ROM_IMAGE: {len(fw)} bytes. Uploading...")

        # Per osusb.c: SET_CONFIGURATION(0), drain notify pipe, sleep 50ms
        try:
            dev.ctrl_transfer(0x00, 0x09, 0, 0, None, timeout=5000)
        except usb.core.USBError as e:
            print(f"SET_CONFIGURATION(0) note: {e}")

        try:
            dev.read(0x82, 64, timeout=50)
        except usb.core.USBError:
            pass

        time.sleep(0.05)

        fw_size = len(fw)
        offset = 0
        while offset < fw_size:
            chunk = fw[offset:offset + 64]
            # USB_TYPE_VENDOR | USB_RECIP_DEVICE | USB_DIR_OUT = 0x40
            sent = dev.ctrl_transfer(0x40, CD2_UPLOAD_FIRMWARE, fw_size, offset, chunk, timeout=10000)
            if sent != len(chunk):
                print(f"Short write at offset {offset}: {sent} != {len(chunk)}")
                sys.exit(1)
            offset += sent

        print("Firmware upload complete. Polling status...")
        for i in range(10):
            time.sleep(0.1)
            try:
                info = get_info(dev, i)
                print(f"After upload CD2_GET_INFORMATION[{i}]: {info.hex(' ')}")
                if info[2] == 0x03:
                    print("SUCCESS: HSF firmware is active (info[2] == 0x03)!")
                    break
            except usb.core.USBError as e:
                print(f"Poll {i} error: {e}")

        try:
            dev.ctrl_transfer(0x00, 0x09, 1, 0, None, timeout=5000)
        except usb.core.USBError as e:
            print(f"SET_CONFIGURATION(1) note: {e}")
    elif info[2] == 0x03:
        print("HSF firmware is ALREADY loaded!")
    else:
        print(f"Unknown firmware state: 0x{info[2]:02x}")

    # Try reading EEPROM
    try:
        eeprom = dev.ctrl_transfer(0xC0, CD2_READ_EEPROM, 0, 0, 64, timeout=1000)
        print(f"CD2_READ_EEPROM (64 bytes): {bytes(eeprom).hex(' ')}")
    except usb.core.USBError as e:
        print(f"CD2_READ_EEPROM failed: {e}")

    # Check EP 0x82 (Interrupt IN) and EP 0x81 (Bulk IN)
    for ep, name in [(0x82, "Interrupt IN 0x82"), (0x81, "Bulk IN 0x81")]:
        try:
            pkt = dev.read(ep, 64, timeout=300)
            print(f"{name} read {len(pkt)} bytes: {bytes(pkt).hex(' ')}")
        except usb.core.USBError as e:
            print(f"{name} timeout/err: {e}")

    usb.util.release_interface(dev, 0)
    usb.util.release_interface(dev, 1)

if __name__ == "__main__":
    main()
