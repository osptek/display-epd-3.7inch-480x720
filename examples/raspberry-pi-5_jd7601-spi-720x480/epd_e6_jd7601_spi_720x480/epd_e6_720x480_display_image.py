import os
import sys
import time
import spidev
from gpiozero import DigitalOutputDevice, DigitalInputDevice
from PIL import Image, ImageOps

# ================= 配置区 =================
# 物理硬件扫描分辨率：720(宽) x 480(高)
EPD_WIDTH = 720
EPD_HEIGHT = 480

# 根据输入图片方向自动设置的【顺时针】旋转角度 (可选: 0, 90, 180, 270)
# 竖屏图 (height > width) 默认顺时针旋转 90°；若倒立可改 270°
PORTRAIT_ROTATE = 90
# 横屏图 (width >= height) 默认顺时针旋转 0°；若倒立可改 180°
LANDSCAPE_ROTATE = 0

# 缩放适配模式:
#   "fill"    -> 等比缩放并居中裁切填满 720x480
#   "fit"     -> 等比缩放并居中放入 720x480，空白处填白
#   "stretch" -> 直接拉伸至 720x480
FIT_MODE = "fill"

# 抖动模式:
#   Image.Dither.NONE           -> 无抖动，适合线条、文字、UI、海报、价格标签
#   Image.Dither.FLOYDSTEINBERG -> 误差扩散抖动，适合照片、渐变图
DITHER_MODE = Image.Dither.NONE

# 是否保存量化后的本地预览图
SAVE_PREVIEW_PNG = True
PREVIEW_PNG_PATH = "display_image_720x480_preview.png"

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

# E6 六色色码定义
E6_BLACK  = 0x0
E6_WHITE  = 0x1
E6_YELLOW = 0x2
E6_RED    = 0x3
E6_BLUE   = 0x5
E6_GREEN  = 0x6

# 调色板索引与 RGB 映射
PALETTE_MAP = {
    0: (E6_BLACK,  (0, 0, 0)),        # 黑
    1: (E6_WHITE,  (255, 255, 255)),  # 白
    2: (E6_YELLOW, (255, 230, 0)),    # 黄
    3: (E6_RED,    (220, 20, 20)),    # 红
    4: (E6_BLUE,   (20, 80, 220)),    # 蓝
    5: (E6_GREEN,  (20, 160, 60)),    # 绿
}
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


def build_e6_palette_image() -> Image.Image:
    """构造仅包含 6 种 E6 颜色的调色板参考图"""
    pal_img = Image.new("P", (1, 1))
    palette = []
    for i in range(6):
        palette.extend(PALETTE_MAP[i][1])
    palette.extend(list(PALETTE_MAP[1][1]) * (256 - 6))
    pal_img.putpalette(palette)
    return pal_img


def rotate_clockwise(img: Image.Image, cw_angle: int) -> Image.Image:
    """按顺时针角度 (0, 90, 180, 270) 旋转图像"""
    cw_angle = cw_angle % 360
    if cw_angle == 0:
        return img
    if cw_angle in (90, 180, 270):
        ccw_angle = (360 - cw_angle) % 360
        return img.rotate(ccw_angle, expand=True)
    raise ValueError(f"不支持的顺时针旋转角度: {cw_angle} (仅支持 0, 90, 180, 270)")


def prepare_rgb_canvas(image_path: str) -> Image.Image:
    """按输入图片为竖屏或横屏自动顺时针旋转，并调整为 720x480 RGB 画布"""
    if not os.path.exists(image_path):
        raise FileNotFoundError(f"找不到图片文件: {image_path}")

    with Image.open(image_path) as raw:
        src = ImageOps.exif_transpose(raw)
        if src.mode in ("RGBA", "LA") or ("transparency" in src.info):
            rgba = src.convert("RGBA")
            bg = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
            rgb = Image.alpha_composite(bg, rgba).convert("RGB")
        else:
            rgb = src.convert("RGB")

    w, h = rgb.size
    if h > w:
        orientation = "竖屏"
        cw_angle = PORTRAIT_ROTATE
    else:
        orientation = "横屏"
        cw_angle = LANDSCAPE_ROTATE

    print(f"检测到输入图片为 {orientation} ({w}x{h})，顺时针旋转 {cw_angle}°")
    rotated = rotate_clockwise(rgb, cw_angle)

    target_size = (EPD_WIDTH, EPD_HEIGHT)
    if FIT_MODE == "fit":
        canvas = ImageOps.pad(rotated, target_size, method=Image.Resampling.LANCZOS, color=(255, 255, 255))
    elif FIT_MODE == "fill":
        canvas = ImageOps.fit(rotated, target_size, method=Image.Resampling.LANCZOS)
    elif FIT_MODE == "stretch":
        canvas = rotated.resize(target_size, resample=Image.Resampling.LANCZOS)
    else:
        raise ValueError(f"不支持的 FIT_MODE: {FIT_MODE} (可选: fit, fill, stretch)")

    return canvas


def image_to_e6_4bpp(image_path: str) -> bytes:
    """将图片转换为 720x480 E6 4bpp 显存字节流"""
    rgb_canvas = prepare_rgb_canvas(image_path)
    pal_template = build_e6_palette_image()

    pal_6 = Image.new("P", (6, 1))
    pal_6.putpalette(pal_template.getpalette())
    q_img = rgb_canvas.quantize(palette=pal_6, dither=DITHER_MODE)

    if SAVE_PREVIEW_PNG:
        q_img.convert("RGB").save(PREVIEW_PNG_PATH)
        print(f"已保存量化预览图: {PREVIEW_PNG_PATH}")

    raw_indices = q_img.tobytes()
    lut = [PALETTE_MAP[i][0] for i in range(6)]
    buf = bytearray((EPD_WIDTH * EPD_HEIGHT) // 2)

    for i in range(0, len(raw_indices), 2):
        idx_hi = min(raw_indices[i], 5)
        idx_lo = min(raw_indices[i + 1], 5)
        buf[i // 2] = (lut[idx_hi] << 4) | lut[idx_lo]

    return bytes(buf)


def main():
    if len(sys.argv) < 2 or not sys.argv[1].strip():
        print(f"用法: python3 {os.path.basename(sys.argv[0])} <图片路径>")
        os._exit(1)

    img_path = sys.argv[1]
    print(f"加载图片: {img_path} (模式: {FIT_MODE})")
    buf_4bpp = image_to_e6_4bpp(img_path)

    epd = JD7601_EPD()
    exit_code = 0
    try:
        t0 = time.monotonic()
        print("[1/4] 初始化屏幕...")
        epd.init_display()

        print("[2/4] 发送图片显存到屏幕...")
        epd.display_buffer(buf_4bpp)

        print("[3/4] 进入休眠...")
        epd.sleep()

        print(f"[4/4] 图片显示完成，耗时 {time.monotonic() - t0:.2f}s", flush=True)
    except Exception as e:
        print(f"Error: {e}", flush=True)
        exit_code = 1
    finally:
        epd.close()

    os._exit(exit_code)


if __name__ == "__main__":
    main()
