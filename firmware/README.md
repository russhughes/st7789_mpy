# ST7789 firmware

These 20 images were built locally with MicroPython v1.29.0 and ESP-IDF
v5.5.2 for ESP targets. All images include the native `st7789` module with
detailed JPEG errors in `jpg()` and `jpg_decode()`.

## Targets

The frozen count covers project modules in addition to MicroPython's
standard frozen modules. Each target name links to its firmware image.

| Target | MicroPython board and variant | ESP flash offset | Project modules | Details |
| --- | --- | --- | ---: | --- |
| [ESP32_BOX_LITE](ESP32_BOX_LITE/firmware.bin) | `ESP32_GENERIC_S3` | `0x0000` | 40 | ESP32-S3-BOX-Lite base image using the generic ESP32-S3 board. |
| [GENERIC-7789](GENERIC-7789/firmware.bin) | `ESP32_GENERIC` | `0x1000` | 40 | Classic ESP32 general purpose build. |
| [GENERIC_C3](GENERIC_C3/firmware.bin) | `ESP32_GENERIC_C3` | `0x0000` | 40 | ESP32-C3 with native USB Serial/JTAG. |
| [GENERIC_C3_USB](GENERIC_C3_USB/firmware.bin) | `ESP32_GENERIC_C3` | `0x0000` | 40 | Same ESP32-C3 board configuration as GENERIC_C3. |
| [GENERIC_S2](GENERIC_S2/firmware.bin) | `ESP32_GENERIC_S2` | `0x1000` | 40 | ESP32-S2 general purpose build. |
| [GENERIC_S3_7789](GENERIC_S3_7789/firmware.bin) | `ESP32_GENERIC_S3` | `0x0000` | 40 | ESP32-S3 general purpose build with quad PSRAM detection. |
| [GENERIC_S3_SPIRAM](GENERIC_S3_SPIRAM/firmware.bin) | `ESP32_GENERIC_S3` | `0x0000` | 40 | Same ESP32-S3 board configuration as GENERIC_S3_7789. |
| [GENERIC_S3_SPIRAM_OCT](GENERIC_S3_SPIRAM_OCT/firmware.bin) | `ESP32_GENERIC_S3` + `SPIRAM_OCT` | `0x0000` | 40 | ESP32-S3 for boards with octal PSRAM. |
| [GENERIC_SPIRAM-7789](GENERIC_SPIRAM-7789/firmware.bin) | `ESP32_GENERIC` + `SPIRAM` | `0x1000` | 40 | Classic ESP32 with PSRAM enabled. |
| [LOLIN_S2_MINI](LOLIN_S2_MINI/firmware.bin) | `LOLIN_S2_MINI` | `0x1000` | 40 | LOLIN S2 Mini using its upstream board definition. |
| [M5CORE](M5CORE/firmware.bin) | `ESP32_GENERIC` | `0x1000` | 40 | M5Stack Core base image using the generic ESP32 board. |
| [M5CORE2](M5CORE2/firmware.bin) | `ESP32_GENERIC` | `0x1000` | 40 | M5Stack Core2 base image using the generic ESP32 board. |
| [PYBV11](PYBV11/firmware.dfu) | `PYBV11` | — | 40 | Pyboard v1.1 using its standard board configuration. |
| [RP2](RP2/firmware.uf2) | `RPI_PICO` | — | 40 | Raspberry Pi Pico (RP2040). |
| [RP2W](RP2W/firmware.uf2) | `RPI_PICO_W` | — | 40 | Raspberry Pi Pico W (RP2040) with wireless support. |
| [T-DISPLAY-ESP32](T-DISPLAY-ESP32/firmware.bin) | `ESP32_GENERIC` | `0x1000` | 40 | Original 135 × 240 TTGO T-Display ESP32. Install the display and button modules separately if your examples use them. |
| [T-DISPLAY-RP2040](T-DISPLAY-RP2040/firmware.uf2) | `RPI_PICO` | — | 40 | T-Display RP2040 base image using the Pico board definition. |
| [T-DONGLE-S3](T-DONGLE-S3/firmware.bin) | `ESP32_GENERIC_S3` | `0x0000` | 40 | T-Dongle S3 base image using the generic ESP32-S3 board. |
| [TWATCH-2020](TWATCH-2020/firmware.bin) | `ESP32_GENERIC` + `SPIRAM` | `0x1000` | 40 | T-Watch 2020 base image using the generic ESP32 SPIRAM variant. |
| [WIO_TERMINAL](WIO_TERMINAL/firmware.uf2) | `SEEED_WIO_TERMINAL` | — | 14 | Seeed Wio Terminal with a reduced frozen module set to fit flash. |

The device profiles that use generic board definitions may require separate
display, touch, button, or power configuration. They still need hardware
validation. The original TTGO T-Display ESP32 ran the hello demo with an
earlier build of the same driver.

## Frozen Python modules

Nineteen targets include all 40 Python files from the project's `modules/` directory,
which contains fonts and drivers. For T-Display ESP32 examples that import
`tft_config` or `tft_buttons`, copy the files from the
[T-Display ESP32 example configuration](../examples/configs/tdisplay_esp32/)
to the device filesystem.

The full set exceeds the Wio Terminal's 432 KiB firmware flash region, so
it includes these 14 modules:

- `axp202c`, `focaltouch`, `sdcard`
- `df`, `mf`, `marker`, `meteo`
- `vga1_8x8`, `vga1_8x16`, `vga1_16x16`, `vga1_16x32`
- `vga2_8x8`, `vga2_8x16`, `vga2_bold_16x32`

## Installing an image

- **ESP32 (.bin)**. Put the board in its serial bootloader mode and use
  esptool with the offset in the table. Each file combines the bootloader,
  partition table, and application. For example, for a classic T-Display
  connected on Linux:

  ```sh
  esptool.py --chip esp32 --port /dev/ttyUSB0 write_flash 0x1000 T-DISPLAY-ESP32/firmware.bin
  ```

- **RP2040 (.uf2)**. Enter BOOTSEL mode and copy the image to the
  bootloader drive.
- **Wio Terminal (.uf2)**. Enter the UF2 bootloader and copy the image to
  its bootloader drive.
- **Pyboard (.dfu)**. Enter USB DFU mode and upload the image with a DFU
  tool.

Run `sha256sum -c SHA256SUMS` from this directory to verify all 20 images.
