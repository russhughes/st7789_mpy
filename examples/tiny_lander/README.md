# TinyLander

![TinyLander mid-flight on 135 × 240, 240 × 240, and 320 × 240 displays](tinylander.png)

A color vector landing game for MicroPython and small ST7789 displays.

Watch the demo flights or press and release any button to start. A 3, 2, 1
countdown precedes your first flight. Retries start immediately.
On wide screens the demo may launch closer to a distant pad to conserve
fuel. Player flights always start at the usual position.

Land on the green pad with both feet inside its ends. Release all buttons
after touchdown, then press any button to try again.

## Run with the ST7789 examples

1. Use MicroPython with the `st7789` C driver. Copy your board's
   `tft_config.py` and `tft_buttons.py` from the driver's `examples/configs`
   directory to the device. For the ESP32 TTGO T-Display use the
   `tdisplay_esp32` configuration, which assigns GPIO 0 and 35.
   You can omit `tft_buttons.py` if you pass the pins to `main()` yourself.
2. If `import vga1_8x8` fails on the device, install the supplied font with
   `mpremote cp vga1_8x8.py :vga1_8x8.py`. This is the 8×8 VGA module from
   the ST7789 driver's `modules` directory.
3. Run `mpremote run tinylander.py` from this directory to try the game from RAM.
4. For automatic startup, put `tinylander.py` on the device and call
   `tinylander.main()` after `import tinylander` in your startup script.
   The included `main.py` does this.

The game reads the display dimensions after initialization. It needs at
least 128 columns and 80 rows. Below 160 columns the HUD uses two rows.
The game starts in portrait mode (rotation 0). For landscape, call
`tinylander.main(rotation=3)`.

## Controls

Use active-low inputs in `tft_buttons.Buttons()`. With `left` and `right`,
hold either button to rotate or both to fire the engine. Define a third
input named `thrust` to control the engine independently. You can then
turn and fire at the same time. Only the thrust button fires the engine
in this mode. Omit `thrust` or set it to `None` for two-button play.

For the T-Display RP2040, check the two config files together before
running. [LilyGO's pin table](https://github.com/Xinyuan-LilyGO/LILYGO-T-display-RP2040)
assigns GPIO 0 to display reset and GPIO 6 and 7 to the buttons. Some
configurations also assign reset to GPIO 6. Correct that line to
`reset=Pin(0, Pin.OUT)` for the board shown in the pin table.

On the M5Stack Core, A and C steer and B fires. To override the board
configuration, pass initialized pins in left, right, thrust order.

```python
import tinylander

tinylander.main(buttons=(left_pin, right_pin, thrust_pin))
```

Leave out the third pin to use two-button controls.

## Instruments

- **F** shows remaining fuel as a percentage. Only an empty tank reads 0%.
- **A** shows the smallest gap between the ship and ground in screen pixels.
- **X** and **Y** show speed in screen pixels per tick. Positive values
  mean right and down. The game targets 60 ms per tick. A speed just
  over the limit displays at least one hundredth above the last green
  reading. Speeds of 10 or more use one decimal place to fit the display.
  Landing checks use the full fixed-point speed.

Keep both speeds green as you descend. Upward motion turns **Y** red
because the ship must be level or descending at touchdown. Both feet must be over the pad
and the ship must be within two rotation steps (11.25 degrees) of upright.

## Tuning the flight

Set `GRAVITY` and `THRUST` in screen heights per tick squared. Set
`START_VX`, `MAX_SPEED`, `SAFE_VX` and `SAFE_VY` in screen heights per tick.
The game multiplies each value by the display height once at startup.
Using the same scale on both axes keeps thrust aligned with the ship.

Each pixel contains 1,024 fixed-point units. At startup the game rounds
the settings to whole units and prepares all 64 ship orientations, their
collision profiles and thrust vectors. On a 135-pixel-high screen, gravity
adds 41 units to downward speed each tick. Upright thrust subtracts 111.
The game rounds positions to pixels for collision checks and drawing.

## License and credits

Copyright (c) 2026 Russ Hughes. The game code and documentation are
available under the [MIT License](LICENSE).

Juan Gallostra’s [midpoint displacement article](https://bitesofcode.wordpress.com/2016/12/23/landscape-generation-using-midpoint-displacement/)
inspired the terrain generator.

The bundled `vga1_8x8.py` comes from [st7789_mpy](https://github.com/russhughes/st7789_mpy).
