from machine import Pin, SPI, ADC
import ili9341
import dht
import time
import random

WHITE  = ili9341.color565(255, 255, 255)
YELLOW = ili9341.color565(255, 255, 0)
CYAN   = ili9341.color565(0, 255, 255)
GREEN  = ili9341.color565(0, 255, 0)
GRAY   = ili9341.color565(128, 128, 128)
BLACK  = ili9341.color565(0, 0, 0)
RED    = ili9341.color565(255, 0, 0)
BLUE   = ili9341.color565(0, 0, 255)
PURPLE = ili9341.color565(255, 0, 255)

# ===== MQ2 PPM 校正 =====
# 使用 Task 2 教學中的非線性功率模型，比單純線性換算更接近 MQ 系列感測器特性。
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
# ========================

# SPI + ILI9341（沿用 Task 1）
spi = SPI(2, baudrate=40_000_000, sck=Pin(18), mosi=Pin(23))
cs = Pin(5, Pin.OUT)
dc = Pin(17, Pin.OUT)
display = ili9341.ILI9341(spi, cs=cs, dc=dc)

# DHT22（沿用 Task 1）
dht22 = dht.DHT22(Pin(4))

# === TODO 1: MQ2 ADC 初始化 ===
gas_adc = ADC(Pin(34))
gas_adc.atten(ADC.ATTN_11DB)    # 0~3.3V 範圍
# ===============================

# === TODO 2: 按鈕初始化 ===
btn = Pin(32, Pin.IN, Pin.PULL_UP)   # 按下 = LOW
# ===========================


def draw_static():
    display.fill(BLACK)
    display.text((240 - 16 * 8) // 2, 10, "Week 15 Monitor", WHITE)
    display.text(20, 90, "Temperature", GRAY)
    display.text(140, 90, "Humidity", GRAY)
    display.hline(10, 125, 220, GRAY)
    display.text(20, 150, "GAS: ---- ppm", RED)
    display.text(20, 200, "[BUTTON] -> Fireworks!", GRAY)


draw_static()


def launch_fireworks():
    # TODO 6: 煙火動畫（升空 + 爆炸）
    colors = [RED, GREEN, BLUE, YELLOW, PURPLE, CYAN, WHITE]

    # 1. 升空：只擦掉舊點，不整面清除，避免閃爍與速度太慢。
    x0 = 120
    for y in range(300, 100, -2):
        display.fill_circle(x0, y + 2, 4, BLACK)
        display.fill_circle(x0, y, 4, WHITE)
        time.sleep_ms(5)
    display.fill_circle(x0, 100, 4, BLACK)

    # 2. 爆炸：70 個彩色粒子隨機散射。
    particles = []
    for _ in range(70):
        x = x0 + random.randint(-90, 90)
        y = 100 + random.randint(-80, 80)
        size = random.randint(2, 7)
        color = random.choice(colors)
        particles.append((x, y, size))
        display.fill_circle(x, y, size, color)

    time.sleep_ms(450)

    # 3. 擦掉粒子，讓下一次 draw_static() 可以恢復畫面。
    for x, y, size in particles:
        display.fill_circle(x, y, size, BLACK)

    # 防止按住按鈕時連續觸發
    while btn.value() == 0:
        time.sleep_ms(20)


while True:
    try:
        dht22.measure()
        t = dht22.temperature()
        h = dht22.humidity()

        # === TODO 3: 讀取氣體濃度 ===
        raw = gas_adc.read()
        ppm = raw_to_ppm(raw)
        # =============================

        print("[DEBUG] t={:.1f}C h={:.1f}% raw={} gas={}ppm".format(t, h, raw, ppm))

        # 更新溫度（左）
        display.fill_rect(20, 60, 72, 8, BLACK)
        display.text(20, 60, "{:.1f} C".format(t), YELLOW)

        # 更新濕度（右）
        display.fill_rect(140, 60, 72, 8, BLACK)
        display.text(140, 60, "{:.1f} %".format(h), CYAN)

        # === TODO 4: 顯示氣體數值 ===
        display.fill_rect(20, 150, 150, 8, BLACK)
        display.text(20, 150, "GAS: {} ppm".format(ppm), RED)

        # 每 50ms 檢查按鈕，同時維持 2 秒更新週期
        for _ in range(40):
            # === TODO 5: 按鈕觸發煙火 ===
            if btn.value() == 0:    # 按下 = LOW
                launch_fireworks()
                draw_static()
                break
            time.sleep_ms(50)

    except Exception as e:
        print("[ERROR]", e)
        time.sleep(2)
