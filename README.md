# Conexant HSF USB Softmodem Driver for ARM Linux (`0572:1300`)

Open-source userspace USB driver and voice/audio interface for the **Conexant Systems (Rockwell) SoftK56 Data Fax Voice CARP (`0572:1300`, Cadmus2)** on ARM64 / ARM Linux.

## Why Userspace + Open-Source?
The official Linuxant `hsfmodem` driver relies on closed-source x86/x86_64 binary DSP blobs (`hsfengine-*.O`, `hsfusbcd2-*.O`) and targets legacy Linux 2.4/2.6 kernels. On ARM/ARM64 Linux (e.g. Armbian with Linux 6.12+), those x86 binaries cannot run.

This project implements a clean, open-source userspace driver (using `libusb-1.0` / `pyusb`) with:
1. **Cadmus2 Firmware Loader** (`CD2_GET_INFROMATION`, `CD2_UPLOAD_FIRMWARE`)
2. **Voice & Line Control** (off-hook/on-hook, ring detection, DTMF, 8kHz/16kHz PCM audio TX/RX)
3. **ALSA / PipeWire / Virtual Audio & AT/TTY Bridge** (planned)

## Hardware Target
- **USB ID**: `0572:1300` (Conexant Systems, Inc. USB HSF Modem / Cadmus2)
- **Tested Host**: Armbian Linux 6.12.109 (`aarch64`)
