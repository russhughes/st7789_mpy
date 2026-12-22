# Copyright (c) 2026 Russ Hughes
# SPDX-License-Identifier: MIT

"""TinyLander for small ST7789 displays.

Install your board's tft_config.py and tft_buttons.py from examples/configs.
Portrait (rotation 0) is the default. Use main(rotation=3) for landscape.
The minimum size is 128 by 80 pixels.

Use any button to leave the demo and start the game.
Rotate with left and right. Press the thrust button to fire the engine, 
or hold both directions on two-button boards.
"""

import math
import random
import st7789
import utime
import vga1_8x8 as font

HUD_HEIGHT = font.HEIGHT + 4
FRAME_MS = 60
BUTTON_POLL_MS = 20
DEMO_PAUSE_MS = 2000

# Reserve enough fuel for braking and descent on long approaches.
DEMO_MAX_CRUISE_TICKS = 200
DEMO_BRAKE_TICKS = 20
DEMO_PORTRAIT_BRAKE_TICKS = 14
DEMO_BRAKE_TILT = 6
DEMO_HOVER_DEPTH = 38  # Measured from the top in ticks of cruise travel.

# Fixed-point motion keeps ten fractional bits between pixels.
SCALE = 1024

# Launch position as fractions of screen width and height.
START_X = 0.13
START_Y = 0.24

# Acceleration in screen heights per tick squared.
GRAVITY = 0.0003
THRUST = 0.0008

# Speeds in screen heights per tick.
START_VX = 0.0074
MAX_SPEED = 0.0222
SAFE_VX = 1 / 300
SAFE_VY = 0.0052

HALF_TURN = 32
TURN = math.pi / HALF_TURN
SAFE_TILT = 2  # heading steps from upright
FUEL = 160
PAD_DROP = 4
PAD_BLEND = 10
PIXELS_PER_STAR = 720
FLAME_MIN = 11
FLAME_MAX = 14
SHIP_RADIUS = max(12, FLAME_MAX)
BURST_FRAMES = 20

AMBER = st7789.color565(255, 200, 0)
ORANGE = st7789.color565(255, 128, 0)
STAR = st7789.color565(64, 136, 144)
BURST_COLORS = (st7789.WHITE, st7789.YELLOW, ORANGE, st7789.RED)

# The first two paths are the footplates. All paths share the same pivot.
SHIP = (
    ((-9, 8), (-5, 8)),
    ((5, 8), (9, 8)),
    ((-7, 8), (-4, 2), (4, 2), (7, 8)),
    ((-5, 2), (-5, -4), (-2, -7), (2, -7), (5, -4), (5, 2), (-5, 2)),
    ((-2, 2), (-3, 5), (3, 5), (2, 2)),
    ((-2, -3), (2, -3)),
)


# Juan Gallostra's 2016 article inspired the terrain generator.
# This version uses recursive midpoint displacement and adds a landing pad.
# https://bitesofcode.wordpress.com/2016/12/23/landscape-generation-using-midpoint-displacement/
# https://github.com/juangallostra/Landscape-generator
def make_terrain(width, height, pad_width):
    """Return the ground height at each column and the pad's left edge."""
    # A portrait display may have more rows than a byte can hold.
    ground = bytearray(width + 1) if height <= 256 else [0] * (width + 1)
    # Leave room below the HUD for a full rotation, including the flame.
    first_ground_row = hud_height(width) + 2 * SHIP_RADIUS + 1
    ridge_top = max(50, first_ground_row, round(height * 0.47))
    ground[0] = ground[width] = round(height * 0.74)

    def displace(left, right, spread):
        """Split each span at a random height, reducing the spread each time."""
        if right - left <= 1:
            return
        mid = (left + right) // 2
        y = (ground[left] + ground[right]) // 2
        y += random.randint(-spread, spread)
        ground[mid] = max(ridge_top, min(height - 4, y))
        displace(left, mid, max(1, spread * 3 // 5))
        displace(mid, right, max(1, spread * 3 // 5))

    displace(0, width, round(height * 0.29))
    pad = random.randint(round(width * 0.27), width - pad_width - PAD_BLEND)
    # Slope away from both ends so level ground cannot extend the pad.
    level = min(ground[pad + pad_width // 2], height - 1 - PAD_DROP)
    for edge, direction in ((pad, -1), (pad + pad_width - 1, 1)):
        for i in range(1, PAD_DROP + 1):
            ground[edge + direction * i] = level + i

        # Blend the foot of the slope back into the original terrain.
        foot = edge + direction * PAD_DROP
        span = PAD_BLEND - PAD_DROP
        rise = ground[foot + direction * span] - ground[foot]
        for i in range(1, span):
            ground[foot + direction * i] = ground[foot] + rise * i // span
    for x in range(pad, pad + pad_width):
        ground[x] = level
    return ground, pad


def pixel(value):
    """Round a fixed-point distance to the nearest display pixel."""
    return (value + SCALE // 2) // SCALE


# Each pair represents a unit vector scaled to fixed-point coordinates.
DIRECTIONS = [(round(math.cos(i * TURN) * SCALE),
               round(math.sin(i * TURN) * SCALE))
              for i in range(2 * HALF_TURN)]


def rotate(path, heading):
    """Rotate pixel coordinates using a precomputed direction."""
    cosine, sine = DIRECTIONS[heading % len(DIRECTIONS)]
    return [(pixel(x * cosine - y * sine), pixel(x * sine + y * cosine))
            for x, y in path]


def outline(tft, x, y, path, color):
    """Connect the points of a path relative to the screen position (x, y)."""
    points = iter(path)
    a, b = next(points)
    for c, d in points:
        tft.line(x + a, y + b, x + c, y + d, color)
        a, b = c, d


def hull_profile(shape):
    """Return the lowest pixel in each ship column for collision checks."""
    bottom = {}
    for path in shape:
        for (x, y), (end_x, end_y) in zip(path, path[1:]):
            # Step along the longer axis, just as ST7789.line does.
            steep = abs(end_y - y) > abs(end_x - x)
            if steep:
                x, y, end_x, end_y = y, x, end_y, end_x
            if x > end_x:
                x, y, end_x, end_y = end_x, end_y, x, y

            width = end_x - x
            rise = abs(end_y - y)
            step = 1 if y < end_y else -1
            error = width // 2
            for column in range(x, end_x + 1):
                dx, dy = (y, column) if steep else (column, y)
                bottom[dx] = max(bottom.get(dx, dy), dy)
                error -= rise
                if error < 0:
                    y += step
                    error += width
    return list(bottom.items())


def ship_views():
    """Build each outline and collision profile once for all flights."""
    # Many rotations share the same pixel coordinates. Keep one tuple per
    # point so the lookup table fits comfortably in the microcontroller heap.
    points = {}
    views = []
    for heading in range(len(DIRECTIONS)):
        shape = [rotate(path, heading) for path in SHIP]
        profile = hull_profile(shape)
        for path in shape + [profile]:
            for i, point in enumerate(path):
                path[i] = points.setdefault(point, point)
        views.append((shape, profile))
    return views


VIEWS = ship_views()


class Flight:
    """Track the terrain, ship motion and outcome of one landing attempt."""

    def __init__(self, width=240, height=135):
        """Convert the flight settings to screen pixels once per game."""
        if width < 128 or height < 80:
            raise ValueError("TinyLander needs at least 128 columns and 80 rows")
        self.width = width
        self.height = height
        # Leave room for both feet and a little drift on narrow displays.
        self.pad_width = max(30, width // 6)

        self.wrap = width * SCALE
        self.ceiling = (hud_height(width) + SHIP_RADIUS) * SCALE
        self.start_x = round(width * START_X) * SCALE
        self.start_y = max(self.ceiling, round(height * START_Y) * SCALE)

        # Scale both axes by height so thrust stays aligned with the nose.
        units = height * SCALE
        self.gravity = round(units * GRAVITY)
        self.start_vx = round(units * START_VX)
        self.max_speed = round(units * MAX_SPEED)
        self.safe_vx = round(units * SAFE_VX)
        self.safe_vy = round(units * SAFE_VY)
        thrust = height * THRUST
        self.burns = [(round(sine * thrust), -round(cosine * thrust))
                      for cosine, sine in DIRECTIONS]
        self.reset()

    def reset(self):
        """Launch with full fuel over fresh terrain using the same settings."""
        self.ground, self.pad = make_terrain(
            self.width, self.height, self.pad_width)
        self.x = self.start_x
        self.y = self.start_y
        self.vx = self.start_vx
        self.vy = 0
        self.set_heading(0)
        self.fuel = FUEL
        self.burning = False
        self.state = 'flying'
        self.burst = 0
        self.altitude = self.clearance()

    def prepare_demo(self):
        """Start closer to distant pads so the pilot can finish on one tank."""
        target = (self.pad + self.pad_width // 2) * SCALE
        reach = DEMO_MAX_CRUISE_TICKS * self.start_vx
        self.x = max(self.start_x, target - reach)
        self.altitude = self.clearance()

    def set_heading(self, heading):
        """Rotate the ship and its collision profile in steps from upright."""
        # Count turns as integers so returning upright is exact.
        self.heading = (heading + HALF_TURN) % (2 * HALF_TURN) - HALF_TURN
        self.shape, self.profile = VIEWS[self.heading]
        self.ax, self.ay = self.burns[self.heading]
        self.nozzle = rotate(((-2, 6), (2, 6)), self.heading)

    def clearance(self):
        """Return the smallest vertical gap in pixels, with zero at contact."""
        x = pixel(self.x)
        y = pixel(self.y)
        gap = self.height
        for dx, dy in self.profile:
            gap = min(gap, self.ground[(x + dx) % self.width] - y - dy)
        # Adjacent pixels touch. Count only empty rows between them.
        return gap - 1

    def safe_horizontal_speed(self):
        """Limit drift in either direction at touchdown."""
        return abs(self.vx) <= self.safe_vx

    def safe_vertical_speed(self):
        """A touchdown must be level or descending at a safe speed."""
        return 0 <= self.vy <= self.safe_vy

    def safe_landing(self):
        """Check speed, tilt and the position of both feet at touchdown."""
        if not self.safe_horizontal_speed() or not self.safe_vertical_speed():
            return False
        if abs(self.heading) > SAFE_TILT:
            return False

        pad_end = self.pad + self.pad_width
        lowest = 0
        for foot in self.shape[:2]:
            for dx, dy in foot:
                if not self.pad <= pixel(self.x) + dx < pad_end:
                    return False
                lowest = max(lowest, dy)
        return pixel(self.y) + lowest >= self.ground[self.pad] - 1

    def step(self, left, right, thrust=None):
        """Advance one tick. With no thrust button, both directions fire."""
        if self.state != 'flying':
            return

        self.update_velocity(left, right, thrust)
        self.move()
        if self.altitude <= 0:
            self.touchdown()

    def update_velocity(self, left, right, thrust):
        """Turn first so a simultaneous burn uses the new heading."""
        turn = int(right) - int(left)
        if turn:
            self.set_heading(self.heading + turn)

        if thrust is None:
            thrust = left and right
        self.burning = thrust and self.fuel > 0
        self.vy += self.gravity
        if self.burning:
            self.fuel -= 1
            self.vx += self.ax
            self.vy += self.ay
        self.vx = max(-self.max_speed, min(self.max_speed, self.vx))
        self.vy = max(-self.max_speed, min(self.max_speed, self.vy))

    def move(self):
        """Advance to the first ground contact or the end of this tick."""
        # Sample at most one pixel apart. Measuring from the start keeps
        # integer division from losing part of the last step.
        speed = max(abs(self.vx), abs(self.vy))
        steps = max(1, (speed + SCALE - 1) // SCALE)
        x, y, dy = self.x, self.y, self.vy
        for i in range(1, steps + 1):
            self.x = (x + self.vx * i // steps) % self.wrap
            self.y = y + dy * i // steps
            if self.y < self.ceiling:
                self.y = self.ceiling
                self.vy = 0
            self.altitude = self.clearance()
            if self.altitude <= 0:
                return

    def touchdown(self):
        """Stop the engine and settle the feet after a safe landing."""
        self.burning = False
        if not self.safe_landing():
            self.state = 'crashed'
            return

        self.state = 'landed'
        self.set_heading(0)
        self.y = (pixel(self.y) + self.clearance()) * SCALE
        self.altitude = 0


def draw_ship(tft, x, y, flight):
    """Draw the lander and its exhaust or the current explosion frame."""
    if flight.state == 'crashed':
        age = flight.burst
        color = BURST_COLORS[age * len(BURST_COLORS) // BURST_FRAMES]
        top = hud_height(flight.width)
        for i in range(8):
            heading = i * len(DIRECTIONS) // 8
            cosine, sine = DIRECTIONS[heading]
            dx = pixel(cosine * (age + 1))
            dy = pixel(sine * (age + 1))
            spin = (heading + age * 4) % len(DIRECTIONS)
            cosine, sine = DIRECTIONS[spin]
            sx, sy = pixel(2 * cosine), pixel(2 * sine)
            if y + dy - abs(sy) >= top:
                tft.line(x + dx - sx, y + dy - sy, x + dx + sx, y + dy + sy,
                         color)
        return

    if flight.burning:
        length = FLAME_MIN + flight.fuel % (FLAME_MAX - FLAME_MIN + 1)
        cosine, sine = DIRECTIONS[flight.heading]
        tip_x = x + pixel(-length * sine)
        tip_y = y + pixel(length * cosine)
        color = ORANGE if length % 2 else st7789.YELLOW
        for dx, dy in flight.nozzle:
            tft.line(x + dx, y + dy, tip_x, tip_y, color)
    for path in flight.shape:
        outline(tft, x, y, path, st7789.WHITE)


def hud_height(width):
    """Use two rows when the four instruments cannot fit side by side."""
    return HUD_HEIGHT if width >= 20 * font.WIDTH else 2 * HUD_HEIGHT


class Display:
    """Draw the game directly on the ST7789 and track what needs updating."""

    def __init__(self, tft):
        """Use an initialized ST7789 display for drawing."""
        self.tft = tft
        self.width = tft.width()
        self.height = tft.height()

        self.demo = False
        self.hud_height = hud_height(self.width)
        if self.hud_height == HUD_HEIGHT:
            gap = (self.width - 20 * font.WIDTH) // 4
            fuel = gap // 2
            altitude = fuel + 4 * font.WIDTH + gap
            vx = altitude + 4 * font.WIDTH + gap
            vy = vx + 6 * font.WIDTH + gap
            self.positions = ((fuel, 2), (altitude, 2), (vx, 2), (vy, 2))
        else:
            gap = (self.width - 12 * font.WIDTH) // 3
            right = 2 * gap + 6 * font.WIDTH
            self.positions = ((gap, 2), (right, 2),
                              (gap, HUD_HEIGHT + 2), (right, HUD_HEIGHT + 2))

    def start(self, flight, demo=False):
        """Generate a star field and draw the first frame of a new flight."""
        self.demo = demo
        self.demo_frame = 0
        self.tft.fill(st7789.BLACK)
        self.previous = None
        self.fields = {}
        self.stars = []
        for i in range(self.width * self.height // PIXELS_PER_STAR):
            x = random.randrange(self.width)
            y = random.randint(self.hud_height, flight.ground[x] - 5)
            self.stars.append((x, y, st7789.WHITE if i % 6 == 0 else STAR))
        self.background(flight, 0, self.width, self.hud_height, self.height)
        self.update(flight)

    def countdown(self, flight):
        """Draw three large vector digits before the first player flight."""
        size = min(self.width, self.height) // 10
        x = self.width // 2 - size // 2
        y = (self.height + self.hud_height) // 2 - size
        # Trace each digit on a grid one unit wide and two units tall.
        digits = (
            ((0, 0), (1, 0), (1, 1), (0, 1), (1, 1), (1, 2), (0, 2)),
            ((0, 0), (1, 0), (1, 1), (0, 1), (0, 2), (1, 2)),
            ((0, 1), (1, 0), (1, 2)),
        )
        for digit in digits:
            self.tft.fill_rect(x, y, size + 1, 2 * size + 1, st7789.BLACK)
            for (a, b), (c, d) in zip(digit, digit[1:]):
                self.tft.line(x + a * size, y + b * size,
                              x + c * size, y + d * size, AMBER)
            utime.sleep_ms(1000)
        self.tft.fill_rect(x, y, size + 1, 2 * size + 1, st7789.BLACK)
        self.background(flight, x, x + size + 1, y, y + 2 * size + 1)

    def background(self, flight, left, right, top, bottom):
        """Restore the stars, terrain and pad around a cleared area."""
        for x, y, color in self.stars:
            if left <= x < right and top <= y < bottom:
                self.tft.pixel(x, y, color)

        ground = flight.ground
        pad = flight.pad
        for x in range(left, right):
            y = ground[x]
            if y < bottom and not pad <= x < pad + flight.pad_width:
                end = max(ground[(x - 1) % self.width], ground[x + 1], y)
                self.tft.vline(x, y, end - y + 1, st7789.CYAN)

        level = ground[pad]
        if left < pad + flight.pad_width and right > pad and bottom > level:
            self.tft.hline(pad, level, flight.pad_width, st7789.GREEN)
            for x in (pad, pad + flight.pad_width - 1):
                self.tft.vline(x, level, PAD_DROP, st7789.GREEN)

    def erase(self, flight):
        """Remove the previous ship or explosion and restore the scenery."""
        x, y, radius = self.previous
        top = max(self.hud_height, y - radius)
        bottom = min(self.height, y + radius + 1)
        # A ship crossing the seam occupies two separate screen rectangles.
        for center in (x, x - self.width, x + self.width):
            left = max(0, center - radius)
            right = min(self.width, center + radius + 1)
            if left < right:
                self.tft.fill_rect(left, top, right - left, bottom - top,
                                   st7789.BLACK)
                self.background(flight, left, right, top, bottom)

    def text(self, position, message, color):
        """Redraw a field only when its value or color changes."""
        previous = self.fields.get(position)
        if previous and previous[0] == message and previous[1] == color:
            return
        x, y = position
        self.tft.text(font, message, x, y, color, st7789.BLACK)
        self.fields[position] = (message, color)

    def speed(self, position, label, speed, limit, safe):
        """Fit the signed speed into six characters at either precision."""
        sign = '-' if speed < 0 else '+'
        hundredths = pixel(abs(speed) * 100)
        if abs(speed) > limit:
            # Keep the first overspeed reading distinct from the safe limit.
            hundredths = max(hundredths, pixel(limit * 100) + 1)
        elif not safe:
            hundredths = max(1, hundredths)

        if hundredths < 1000:
            number = '%d.%02d' % (hundredths // 100, hundredths % 100)
        else:
            tenths = pixel(abs(speed) * 10)
            number = '%d.%d' % (tenths // 10, tenths % 10)
        self.text(position, label + sign + number,
                  st7789.GREEN if safe else st7789.RED)

    def banner(self, message, color):
        """Replace the instrument strip with a centered message."""
        self.tft.fill_rect(0, 0, self.width, self.hud_height, st7789.BLACK)
        self.fields.clear()
        if message:
            x = (self.width - len(message) * font.WIDTH) // 2
            self.text((x, 2), message, color)

    def instruments(self, flight):
        """Show the start prompt, flight instruments or touchdown result."""
        if flight.state == 'flying':
            if self.demo:
                # Show the prompt for two seconds out of every five.
                phase = self.demo_frame
                self.demo_frame = (phase + 1) % (5000 // FRAME_MS)
                if phase == 0:
                    prompt = 'PRESS TO START'
                    if self.width >= 20 * font.WIDTH:
                        prompt = 'DEMO  ' + prompt
                    self.banner(prompt, AMBER)
                if phase < 2000 // FRAME_MS:
                    return
                if phase == 2000 // FRAME_MS:
                    self.banner('', AMBER)

            fuel, altitude, vx, vy = self.positions
            percent = flight.fuel * 100 // FUEL
            if flight.fuel and not percent:
                percent = 1
            self.text(fuel, 'F%3d' % percent, AMBER)
            self.text(altitude, 'A%3d' % flight.altitude, AMBER)
            self.speed(vx, 'X', flight.vx, flight.safe_vx,
                       flight.safe_horizontal_speed())
            self.speed(vy, 'Y', flight.vy, flight.safe_vy,
                       flight.safe_vertical_speed())
        elif flight.state == 'landed':
            self.banner('PRESS TO START' if self.demo else 'PRESS TO RETRY',
                        st7789.GREEN)
            message = 'LANDED'
            x = (self.width - len(message) * font.WIDTH) // 2
            y = HUD_HEIGHT + 2
            self.tft.text(font, message, x, y, st7789.GREEN, st7789.BLACK)
        elif flight.burst in (0, BURST_FRAMES - 1):
            message = 'CRASH'
            if flight.burst == BURST_FRAMES - 1:
                action = 'START' if self.demo else 'RETRY'
                prompt = '  PRESS TO ' + action
                if (len(message) + len(prompt)) * font.WIDTH > self.width:
                    prompt = '  ' + action
                message += prompt
            self.banner(message, st7789.RED)

    def update(self, flight):
        """Redraw the ship across screen edges and refresh the instruments."""
        if self.previous:
            self.erase(flight)
        x, y = pixel(flight.x), pixel(flight.y)
        radius = flight.burst + 3 if flight.state == 'crashed' else SHIP_RADIUS
        draw_ship(self.tft, x, y, flight)
        if x < radius:
            draw_ship(self.tft, x + self.width, y, flight)
        elif x + radius >= self.width:
            draw_ship(self.tft, x - self.width, y, flight)
        self.previous = (x, y, radius)
        self.instruments(flight)


def demo_step(flight):
    """Fly toward the pad using the same two inputs as a player."""
    target = (flight.pad + flight.pad_width // 2) * SCALE
    distance = target - flight.x
    drop = flight.ground[flight.pad] * SCALE - flight.y
    cruise = flight.start_vx
    portrait = flight.height > flight.width

    # On a short portrait approach there is less time to drift after braking.
    brake = DEMO_BRAKE_TICKS * cruise
    if portrait:
        brake = DEMO_PORTRAIT_BRAKE_TICKS * cruise + drop // 13
    if distance > brake and flight.vx == cruise:
        burn = flight.y > DEMO_HOVER_DEPTH * cruise and flight.vy > 0
        flight.step(burn, burn)
    elif flight.vx > cruise // 20:
        # Tilt left, then hold both buttons to brake.
        flight.step(True, flight.heading <= -DEMO_BRAKE_TILT)
    elif flight.heading < 0:
        # Correct excess drift just before leveling off.
        ticks = 2 * drop // cruise + 12
        trim = (portrait and flight.heading == -1
                and flight.vx * ticks > distance + cruise)
        flight.step(trim, True)
    else:
        burn = flight.vy > cruise // 2
        flight.step(burn, burn)


def play(display, left, right, thrust=None):
    """Show demo flights until a button starts the first player flight."""
    def pressed():
        """Check all configured active-low buttons."""
        return (not left.value() or not right.value()
                or (thrust is not None and not thrust.value()))

    def fly(demo):
        """Run one flight and return early on a demo start request."""
        while flight.state == 'flying':
            start = utime.ticks_ms()
            if demo:
                if pressed():
                    return True
                demo_step(flight)
            else:
                burn = None if thrust is None else not thrust.value()
                flight.step(not left.value(), not right.value(), burn)
            display.update(flight)
            elapsed = utime.ticks_diff(utime.ticks_ms(), start)
            utime.sleep_ms(max(0, FRAME_MS - elapsed))

        if flight.state == 'crashed':
            for age in range(1, BURST_FRAMES):
                if demo and pressed():
                    return True
                flight.burst = age
                display.update(flight)
                utime.sleep_ms(FRAME_MS)

        if demo:
            for _ in range(DEMO_PAUSE_MS // BUTTON_POLL_MS):
                if pressed():
                    return True
                utime.sleep_ms(BUTTON_POLL_MS)
        return False

    flight = Flight(display.width, display.height)
    while not pressed():
        flight.prepare_demo()
        display.start(flight, demo=True)
        if fly(True):
            break
        flight.reset()

    first_game = True
    while True:
        flight.reset()
        display.start(flight)
        # Consume the start or retry press before accepting flight controls.
        while pressed():
            utime.sleep_ms(BUTTON_POLL_MS)
        if first_game:
            display.countdown(flight)
            first_game = False
        fly(False)

        # Thrust at impact must not skip the result screen.
        while pressed():
            utime.sleep_ms(BUTTON_POLL_MS)
        while not pressed():
            utime.sleep_ms(BUTTON_POLL_MS)


def controls():
    """Read the board's controls, including older example configurations."""
    import tft_buttons

    buttons = tft_buttons.Buttons()
    name = getattr(buttons, 'name', '')
    thrust = getattr(buttons, 'thrust', None)
    if thrust is not None:
        return buttons.left, buttons.right, thrust

    # Pick two keys that can be held together on boards with joysticks.
    if name == 'm5stack_core':
        return buttons.button_a, buttons.button_c, buttons.button_b
    if name == 'ws_pico_13':
        return buttons.y, buttons.a
    if name == 'wio_terminal':
        return buttons.center, buttons.button1
    if name == 'ws_pico_2':
        return buttons.key2, buttons.key1
    if name == 'ws_pico_114':
        return buttons.key3, buttons.key2
    return getattr(buttons, 'left', None), getattr(buttons, 'right', None)


def validate_buttons(buttons):
    """Require distinct inputs for steering and optional thrust."""
    if len(buttons) not in (2, 3):
        raise ValueError("Supply left, right and optionally thrust")
    for i, pin in enumerate(buttons):
        if not callable(getattr(pin, 'value', None)) or pin in buttons[:i]:
            raise ValueError("Use distinct active-low button inputs")


def main(rotation=0, buttons=None):
    """Use the board configuration or supply two or three active-low pins."""
    import tft_config

    if buttons is None:
        buttons = controls()
    validate_buttons(buttons)
    tft = tft_config.config(rotation=rotation)
    tft.init()
    play(Display(tft), *buttons)


if __name__ == '__main__':
    main()
