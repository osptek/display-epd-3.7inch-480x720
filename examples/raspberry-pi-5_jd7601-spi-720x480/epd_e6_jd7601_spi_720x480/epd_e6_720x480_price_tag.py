import os
import subprocess
import time
import spidev
from gpiozero import DigitalOutputDevice, DigitalInputDevice
from PIL import Image, ImageDraw, ImageFont

# ================= 配置区 =================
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

# E6 六色色码定义
E6_BLACK  = 0x0
E6_WHITE  = 0x1
E6_YELLOW = 0x2
E6_RED    = 0x3
E6_BLUE   = 0x5
E6_GREEN  = 0x6

PALETTE_MAP = {
    0: (E6_BLACK,  (0, 0, 0)),        # 黑
    1: (E6_WHITE,  (255, 255, 255)),  # 白
    2: (E6_YELLOW, (255, 230, 0)),    # 黄
    3: (E6_RED,    (220, 20, 20)),    # 红
    4: (E6_BLUE,   (20, 80, 220)),    # 蓝
    5: (E6_GREEN,  (20, 160, 60)),    # 绿
}

# 如需调整实拍画面朝向，可设为 0, 90, 180, 270
HW_ROTATE = 0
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


_CACHED_ZH_FONT_PATH = None
_CACHED_EN_FONT_PATH = None


def find_zh_font() -> str | None:
    global _CACHED_ZH_FONT_PATH
    if _CACHED_ZH_FONT_PATH is not None:
        return _CACHED_ZH_FONT_PATH or None

    candidates = [
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
        "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
        "/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf",
    ]
    for p in candidates:
        if os.path.exists(p):
            _CACHED_ZH_FONT_PATH = p
            return p

    try:
        out = subprocess.check_output(
            ["fc-list", ":lang=zh", "file"], stderr=subprocess.DEVNULL, text=True
        )
        for line in out.splitlines():
            p = line.split(":")[0].strip()
            if p and os.path.exists(p):
                _CACHED_ZH_FONT_PATH = p
                return p
    except Exception:
        pass

    print("警告: 未在系统中找到中文字体！请运行: sudo apt install fonts-wqy-zenhei")
    _CACHED_ZH_FONT_PATH = ""
    return None


def find_en_font() -> str | None:
    global _CACHED_EN_FONT_PATH
    if _CACHED_EN_FONT_PATH is not None:
        return _CACHED_EN_FONT_PATH or None

    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]
    for p in candidates:
        if os.path.exists(p):
            _CACHED_EN_FONT_PATH = p
            return p

    _CACHED_EN_FONT_PATH = ""
    return None


def get_font(size: int, prefer_en: bool = False):
    zh_path = find_zh_font()
    en_path = find_en_font()

    if prefer_en and en_path:
        return ImageFont.truetype(en_path, size)
    if zh_path:
        return ImageFont.truetype(zh_path, size)
    if en_path:
        return ImageFont.truetype(en_path, size)
    return ImageFont.load_default()


def is_ascii_char(ch: str) -> bool:
    return ord(ch) < 128


def measure_mixed_text(draw: ImageDraw.ImageDraw, text: str, zh_font, en_font):
    w = 0
    max_ascent = 0
    max_descent = 0
    for ch in text:
        f = en_font if is_ascii_char(ch) else zh_font
        bbox = draw.textbbox((0, 0), ch, font=f)
        w += (bbox[2] - bbox[0])
        max_ascent = max(max_ascent, -bbox[1])
        max_descent = max(max_descent, bbox[3])
    return w, max_ascent + max_descent, max_ascent


def draw_mixed_text(
    draw: ImageDraw.ImageDraw,
    xy: tuple[int, int],
    text: str,
    fill: int,
    zh_font,
    en_font,
    anchor: str = "lt",
):
    total_w, total_h, ascent = measure_mixed_text(draw, text, zh_font, en_font)
    x, y = xy

    if len(anchor) >= 2:
        ax, ay = anchor[0], anchor[1]
        if ax == "m":
            x -= total_w // 2
        elif ax == "r":
            x -= total_w

        if ay == "m":
            y -= total_h // 2
        elif ay == "b":
            y -= total_h

    cur_x = x
    for ch in text:
        f = en_font if is_ascii_char(ch) else zh_font
        bbox = draw.textbbox((0, 0), ch, font=f)
        ch_ascent = -bbox[1]
        ch_y = y + (ascent - ch_ascent)
        draw.text((cur_x, ch_y), ch, fill=fill, font=f)
        cur_x += (bbox[2] - bbox[0])

    return (x, y, x + total_w, y + total_h)


def make_price_tag_4bpp(
    title="精品红富士苹果",
    subtitle="烟台核心产区 / 脆甜多汁 / 单果约250g",
    promo_banner="* 限时生鲜特惠 / 每日直采 *",
    badge_green="绿色认证",
    badge_blue="冷链直达",
    price_int="12",
    price_dec=".80",
    unit="元 / 500g",
    orig_price="原价: 18.50元",
    member_price="会员专享 10.90元",
    origin="产地: 山东烟台",
    grade="等级: 优等品",
    sku="6921168593012",
    shelf_code="货架 A03-02",
    save_preview_png=True,
) -> bytes:
    img = Image.new("P", (EPD_WIDTH, EPD_HEIGHT), color=1)

    palette = []
    for i in range(6):
        palette.extend(PALETTE_MAP[i][1])
    palette.extend([0, 0, 0] * (256 - 6))
    img.putpalette(palette)

    draw = ImageDraw.Draw(img)
    draw.fontmode = "1"

    C_BLK, C_WHT, C_YEL, C_RED, C_BLU, C_GRN = 0, 1, 2, 3, 4, 5

    left_x1, left_x2 = 12, 444
    right_x1, right_x2 = 452, 708

    # 1. 外边框
    draw.rectangle([8, 8, EPD_WIDTH - 9, EPD_HEIGHT - 9], outline=C_BLK, width=4)

    # 2. 左侧顶部红色促销横幅
    draw.rectangle([left_x1, 12, left_x2, 66], fill=C_RED)
    draw_mixed_text(
        draw,
        ((left_x1 + left_x2) // 2, 39),
        promo_banner,
        fill=C_YEL,
        zh_font=get_font(25, False),
        en_font=get_font(25, True),
        anchor="mm",
    )

    # 3. 左侧商品主标题与副标题
    draw_mixed_text(
        draw, (24, 84), title, fill=C_BLK,
        zh_font=get_font(46, False), en_font=get_font(46, True)
    )
    draw_mixed_text(
        draw, (24, 144), subtitle, fill=C_BLK,
        zh_font=get_font(21, False), en_font=get_font(21, True)
    )

    # 4. 左侧卖点徽章
    draw.rounded_rectangle([24, 180, 154, 218], radius=8, fill=C_GRN)
    draw_mixed_text(
        draw, (89, 199), badge_green, fill=C_WHT,
        zh_font=get_font(20, False), en_font=get_font(20, True), anchor="mm"
    )

    draw.rounded_rectangle([168, 180, 298, 218], radius=8, fill=C_BLU)
    draw_mixed_text(
        draw, (233, 199), badge_blue, fill=C_WHT,
        zh_font=get_font(20, False), en_font=get_font(20, True), anchor="mm"
    )

    # 5. 左侧产地/等级明细
    draw.line([20, 238, left_x2 - 4, 238], fill=C_BLK, width=2)
    draw_mixed_text(
        draw, (24, 252), origin, fill=C_BLK,
        zh_font=get_font(22, False), en_font=get_font(22, True)
    )
    draw_mixed_text(
        draw, (230, 252), grade, fill=C_BLK,
        zh_font=get_font(22, False), en_font=get_font(22, True)
    )
    draw.line([20, 290, left_x2 - 4, 290], fill=C_BLK, width=2)

    # 6. 左侧底部条形码与 SKU
    bar_x = 24
    bar_y1, bar_y2 = 310, 412
    pattern = [2, 1, 3, 1, 2, 4, 1, 1, 3, 2, 1, 2, 3, 1, 1, 2, 4, 1, 2, 1, 3, 2, 1, 2, 1, 3, 2, 2, 1, 3]
    for idx, w in enumerate(pattern * 2):
        if idx % 2 == 0:
            draw.rectangle([bar_x, bar_y1, bar_x + w - 1, bar_y2], fill=C_BLK)
        bar_x += w + 1
        if bar_x > left_x2 - 12:
            break

    draw.text((24, 424), sku, fill=C_BLK, font=get_font(22, True))

    # 7. 右侧核心价格高亮卡片
    card_y1, card_y2 = 12, 388
    draw.rectangle([right_x1, card_y1, right_x2, card_y2], fill=C_YEL, outline=C_BLK, width=3)
    draw.rectangle([right_x1, card_y1, right_x1 + 12, card_y2], fill=C_RED)

    en_pint_font = get_font(92, True)
    en_pdec_font = get_font(40, True)

    pint_x, pint_y = right_x1 + 22, 48
    draw.text((pint_x, pint_y), price_int, fill=C_RED, font=en_pint_font)
    pint_bbox = draw.textbbox((pint_x, pint_y), price_int, font=en_pint_font)

    dec_x = pint_bbox[2] + 2
    draw.text((dec_x, 58), price_dec, fill=C_RED, font=en_pdec_font)

    # 单位
    draw_mixed_text(
        draw, (right_x1 + 22, 174), unit, fill=C_BLK,
        zh_font=get_font(22, False), en_font=get_font(22, True)
    )

    # 原价与删除线
    orig_box = draw_mixed_text(
        draw, (right_x1 + 22, 218), orig_price, fill=C_BLK,
        zh_font=get_font(20, False), en_font=get_font(20, True)
    )
    mid_y = (orig_box[1] + orig_box[3]) // 2 + 3
    draw.line([orig_box[0] - 2, mid_y, orig_box[2] + 2, mid_y], fill=C_RED, width=3)

    # 会员专享标签
    mem_box = [right_x1 + 20, 272, right_x2 - 12, 368]
    draw.rounded_rectangle(mem_box, radius=8, fill=C_RED)
    draw_mixed_text(
        draw, ((mem_box[0] + mem_box[2]) // 2, 320), member_price, fill=C_YEL,
        zh_font=get_font(20, False), en_font=get_font(20, True), anchor="mm"
    )

    # 8. 右侧底部蓝色货架号块
    draw.rectangle([right_x1, 400, right_x2, 460], fill=C_BLU)
    draw_mixed_text(
        draw, ((right_x1 + right_x2) // 2, 430), shelf_code, fill=C_WHT,
        zh_font=get_font(22, False), en_font=get_font(22, True), anchor="mm"
    )

    if save_preview_png:
        img.convert("RGB").save("price_tag_720x480_preview.png")
        print("已保存本地预览图: price_tag_720x480_preview.png")

    out_img = img.rotate(HW_ROTATE, expand=True) if HW_ROTATE in (90, 180, 270) else img

    raw_indices = out_img.tobytes()
    lut = [PALETTE_MAP[i][0] for i in range(6)]
    buf = bytearray((EPD_WIDTH * EPD_HEIGHT) // 2)

    for i in range(0, len(raw_indices), 2):
        hi = lut[raw_indices[i]]
        lo = lut[raw_indices[i + 1]]
        buf[i // 2] = (hi << 4) | lo

    return bytes(buf)


def main():
    buf_4bpp = make_price_tag_4bpp(save_preview_png=True)

    epd = JD7601_EPD()
    exit_code = 0
    try:
        t0 = time.monotonic()
        print("[1/4] 初始化屏幕...")
        epd.init_display()

        print("[2/4] 发送 720x480 六色超市价格标签显存...")
        epd.display_buffer(buf_4bpp)

        print("[3/4] 进入休眠...")
        epd.sleep()

        print(f"[4/4] 价格标签刷新完成，耗时 {time.monotonic() - t0:.2f}s", flush=True)
    except Exception as e:
        print(f"Error: {e}", flush=True)
        exit_code = 1
    finally:
        epd.close()

    os._exit(exit_code)


if __name__ == "__main__":
    main()
