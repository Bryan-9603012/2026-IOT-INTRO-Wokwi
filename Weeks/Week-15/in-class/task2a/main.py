from machine import Pin, SPI, ADC
import ili9341
import dht
import time
import random
import gc

# ===== Colors =====
WHITE  = ili9341.color565(255, 255, 255)
YELLOW = ili9341.color565(255, 255, 0)
CYAN   = ili9341.color565(0, 255, 255)
GREEN  = ili9341.color565(0, 255, 0)
GRAY   = ili9341.color565(128, 128, 128)
BLACK  = ili9341.color565(0, 0, 0)
RED    = ili9341.color565(255, 0, 0)
BLUE   = ili9341.color565(0, 0, 255)
PURPLE = ili9341.color565(255, 0, 255)

# ===== MQ2 nonlinear calibration =====
# PPM = K * (v / (1-v)) ** P
K = 2.60
P = 2.467

def raw_to_ppm(raw):
    v = raw / 4095.0
    if v >= 1.0:
        v = 0.999
    if v <= 0.0:
        return 0
    ratio = v / (1.0 - v)
    return int(K * (ratio ** P))

# ===== Hardware init =====
spi = SPI(2, baudrate=40_000_000, sck=Pin(18), mosi=Pin(23))
cs = Pin(5, Pin.OUT)
dc = Pin(17, Pin.OUT)
display = ili9341.ILI9341(spi, cs=cs, dc=dc)

dht22 = dht.DHT22(Pin(4))

gas_adc = ADC(Pin(34))
gas_adc.atten(ADC.ATTN_11DB)  # 0~3.3V range

btn = Pin(32, Pin.IN, Pin.PULL_UP)  # pressed = LOW

# ===== 16x16 dot-matrix Chinese glyphs =====
# 1 = foreground pixel, 0 = background pixel.
# Each glyph is rendered into an RGB565 buffer and blitted once.
CHARS = {
    "花": [
        "0000010010000000",
        "0000010010000000",
        "0111111111110000",
        "0000010010000000",
        "0000010010000000",
        "0011111111100000",
        "0010001000100000",
        "0010001000100000",
        "0010011110100000",
        "0010101000100000",
        "0011001000100000",
        "0010001000100000",
        "0010001000110000",
        "0010001111100000",
        "0000000000000000",
        "0000000000000000",
    ],
    "火": [
        "0000001000000000",
        "0000001000000000",
        "0001001000100000",
        "0000101001000000",
        "0000011010000000",
        "0000001000000000",
        "0000001000000000",
        "0000010100000000",
        "0000010100000000",
        "0000100010000000",
        "0001000001000000",
        "0010000000100000",
        "0100000000010000",
        "1000000000001000",
        "0000000000000000",
        "0000000000000000",
    ],
    # Better 16x16 bitmap for traditional Chinese "節".
    # Top: bamboo radical; bottom: 即-like structure.
    "節": [
        "0010010010010000",
        "0100100100100000",
        "1111111111111000",
        "0001000100000000",
        "0111111111100000",
        "0100000000100000",
        "0111111111100000",
        "0100001000000000",
        "0111111111001000",
        "0100001001001000",
        "0111111001001000",
        "0100000001001000",
        "0101110001001000",
        "0100010001001000",
        "0111110001110000",
        "0000000000000000",
    ],
}


def _put_color(buf, index, color):
    # ILI9341 expects big-endian RGB565.
    buf[index] = (color >> 8) & 0xFF
    buf[index + 1] = color & 0xFF


def draw_char(disp, char, x, y, color, scale=2, bg=BLACK):
    pattern = CHARS.get(char)
    if pattern is None:
        return

    h = len(pattern)
    w = len(pattern[0])
    out_w = w * scale
    out_h = h * scale

    # Safe buffer size: 16x16 at scale 2 = 32x32x2 = 2048 bytes.
    buf = bytearray(out_w * out_h * 2)

    # Fill background.
    for i in range(0, len(buf), 2):
        _put_color(buf, i, bg)

    # Render foreground into buffer.
    for sy in range(h):
        row = pattern[sy]
        for sx in range(w):
            if row[sx] == "1":
                for dy in range(scale):
                    py = sy * scale + dy
                    for dx in range(scale):
                        px = sx * scale + dx
                        index = (py * out_w + px) * 2
                        _put_color(buf, index, color)

    # One SPI transaction for the whole glyph area.
    disp._window_and_data(x, y, x + out_w - 1, y + out_h - 1, buf)

    del buf
    gc.collect()


def draw_chinese_banner():
    # MicroPython has no random.shuffle(); use randint + pop.
    pool = [YELLOW, CYAN, GREEN, PURPLE, WHITE]
    x = 62
    y = 226
    for ch in "花火節":
        color = pool.pop(random.randint(0, len(pool) - 1))
        draw_char(display, ch, x, y, color, scale=2)
        x += 38


def draw_static():
    display.fill(BLACK)
    display.text((240 - 16 * 8) // 2, 10, "Week 15 Monitor", WHITE)

    display.text(20, 90, "Temperature", GRAY)
    display.text(140, 90, "Humidity", GRAY)
    display.hline(10, 125, 220, GRAY)

    display.text(20, 150, "GAS: ---- ppm", RED)
    display.text(20, 196, "[BUTTON] -> Fireworks!", GRAY)
    draw_chinese_banner()


def launch_fireworks():
    colors = [RED, GREEN, BLUE, YELLOW, CYAN, PURPLE, WHITE]

    # Launch phase: erase old dot + draw new dot only.
    x = 120
    old_y = 300
    display.fill_circle(x, old_y, 4, WHITE)
    for y in range(298, 100, -2):
        display.fill_circle(x, old_y, 4, BLACK)
        display.fill_circle(x, y, 4, WHITE)
        old_y = y
        time.sleep_ms(5)
    display.fill_circle(x, old_y, 4, BLACK)

    # Explosion phase: keep particle count moderate to avoid slow pixel drawing.
    for _ in range(40):
        px = x + random.randint(-90, 90)
        py = 100 + random.randint(-80, 80)
        size = random.randint(2, 6)
        color = colors[random.randint(0, len(colors) - 1)]
        if 0 <= px < 240 and 0 <= py < 320:
            display.fill_circle(px, py, size, color)
        time.sleep_ms(8)

    time.sleep_ms(500)


draw_static()

while True:
    try:
        dht22.measure()
        t = dht22.temperature()
        h = dht22.humidity()

        raw = gas_adc.read()
        ppm = raw_to_ppm(raw)

        print("[DEBUG] t={:.1f}C h={:.1f}% raw={} gas={}ppm".format(t, h, raw, ppm))

        # Update only small dynamic regions.
        display.fill_rect(20, 60, 78, 10, BLACK)
        display.text(20, 60, "{:.1f} C".format(t), YELLOW)

        display.fill_rect(140, 60, 78, 10, BLACK)
        display.text(140, 60, "{:.1f} %".format(h), CYAN)

        display.fill_rect(20, 150, 150, 10, BLACK)
        display.text(20, 150, "GAS: {} ppm".format(ppm), RED)

        # Keep a 2-second refresh cycle, but poll the button every 50 ms.
        for _ in range(40):
            if btn.value() == 0:
                launch_fireworks()
                draw_static()
                # Basic debounce: wait until released.
                while btn.value() == 0:
                    time.sleep_ms(20)
                break
            time.sleep_ms(50)

    except Exception as e:
        print("[ERROR]", e)
        time.sleep(2)
