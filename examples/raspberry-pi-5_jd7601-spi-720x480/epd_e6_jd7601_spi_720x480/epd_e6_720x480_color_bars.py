import os
import time
import spidev
from gpiozero import DigitalOutputDevice, DigitalInputDevice

# ================= 配置区 =================
# 物理硬件扫描分辨率：720(宽) x 480(高)
EPD_WIDTH = 720
EPD_HEIGHT = 480

# TODO: 对照 pin_map.h 与实际接线核对 BCM 引脚编号
PIN_RST = 17
PIN_DC = 25
PIN_BUSY = 24

# TODO: 若 BUSY 为高电平忙，请设为 True
BUSY_ACTIVE_HIGH = False

SPI_BUS = 0
SPI_DEVICE = 0
SPI_SPEED_HZ = 10_000_000
SPI_CHUNK_SIZE = 4096

# 常见 E6 色码: 黑=0x0, 白=0x1, 黄=0x2, 红=0x3, 蓝=0x5, 绿=0x6
BAR_BYTES = [0x00, 0x11, 0x22, 0x33, 0x55, 0x66]
# =========================================


class JD7601_EPD:
    def __init__(self):
        self.rst = DigitalOutputDevice(PIN_RST, initial_value=True)
        self.dc = DigitalOutputDevice(PIN_DC, initial_value=False)
        self.busy = DigitalInputDevice(PIN_BUSY, pull_up=False)

        self.spi = spidev.SpiDev()
        self.spi.open(SPI_BUS, SPI_DEVICE)
        self.spi.max_speed_hz = SPI_SPEED_HZ
        self.spi.mode = 0b00
        self._closed = False

    def reset(self):
        self.rst.on()
        time.sleep(0.02)
        self.rst.off()
        time.sleep(0.01)
        self.rst.on()
        time.sleep(0.02)

    def send_command(self, cmd: int):
        self.dc.off()
        self.spi.xfer2([cmd & 0xFF])

    def send_data(self, data):
        self.dc.on()
        if isinstance(data, int):
            self.spi.xfer2([data & 0xFF])
            return

        mv = memoryview(data if isinstance(data, (bytes, bytearray)) else bytes(data))
        for offset in range(0, len(mv), SPI_CHUNK_SIZE):
            self.spi.xfer2(list(mv[offset:offset + SPI_CHUNK_SIZE]))

    def is_busy(self) -> bool:
        val = bool(self.busy.value)
        return val if BUSY_ACTIVE_HIGH else (not val)

    def wait_until_idle(self, timeout=35.0):
        start = time.monotonic()
        time.sleep(0.05)
        while self.is_busy():
            if time.monotonic() - start > timeout:
                print(f"Warning: BUSY wait timeout after {timeout:.1f}s")
                break
            time.sleep(0.05)

    def init_display(self):
        """
        TODO: 将 screen_driver.c 中的初始化命令与参数填入此处
        """
        self.reset()
        self.wait_until_idle()

    def display_buffer(self, buf_4bpp: bytes):
        expected_len = (EPD_WIDTH * EPD_HEIGHT) // 2
        if len(buf_4bpp) != expected_len:
            raise ValueError(f"Buffer length must be {expected_len}, got {len(buf_4bpp)}")

        self.send_command(0x10)
        self.send_data(buf_4bpp)

        self.send_command(0x04)
        self.wait_until_idle()

        self.send_command(0x12)
        self.send_data(0x00)
        self.wait_until_idle(timeout=40.0)

        self.send_command(0x02)
        self.send_data(0x00)
        self.wait_until_idle()

    def sleep(self):
        self.send_command(0x07)
        self.send_data(0xA5)

    def close(self):
        if self._closed:
            return
        self._closed = True

        for dev in (self.rst, self.dc, self.busy):
            try:
                dev.close()
            except Exception:
                pass

        try:
            self.spi.close()
        except Exception:
            pass

        time.sleep(0.05)


def make_color_bars_4bpp() -> bytes:
    """生成 720x480 6 色横条测试显存 (每条高 80 像素, 共 172,800 字节)"""
    if EPD_HEIGHT % len(BAR_BYTES) != 0:
        raise ValueError(f"EPD_HEIGHT ({EPD_HEIGHT}) must be divisible by {len(BAR_BYTES)}")

    buf = bytearray()
    bytes_per_band = (EPD_WIDTH // 2) * (EPD_HEIGHT // len(BAR_BYTES))
    for b in BAR_BYTES:
        buf.extend([b] * bytes_per_band)
    return bytes(buf)


def main():
    epd = JD7601_EPD()
    exit_code = 0
    try:
        t0 = time.monotonic()
        print("[1/4] 初始化屏幕...")
        epd.init_display()

        print("[2/4] 生成并发送 720x480 6 色测试条...")
        epd.display_buffer(make_color_bars_4bpp())

        print("[3/4] 进入休眠...")
        epd.sleep()

        print(f"[4/4] 彩条测试完成，耗时 {time.monotonic() - t0:.2f}s", flush=True)
    except Exception as e:
        print(f"Error: {e}", flush=True)
        exit_code = 1
    finally:
        epd.close()

    os._exit(exit_code)


if __name__ == "__main__":
    main()
