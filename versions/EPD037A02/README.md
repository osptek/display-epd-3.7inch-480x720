<p align="left"><img alt="OSPTEK" src="../../images/logo.png" width="200" /></p>

<h1 align="center">OSPTEK 3.7″ EPD 显示屏 480×720（EPD037A02）</h1>

<p align="center"><b>EPD 模组 · SPI</b></p>

<p align="center"><a href="./README_EN.md">English</a> | 简体中文 · <a href="../../README.md">规格族索引</a></p>

<p align="center">
  <img alt="Interface: SPI" src="https://img.shields.io/badge/Interface-SPI-27AE60?style=flat-square" />
</p>

<p align="center"><img alt="OSPTEK 3.7 寸 480×720 EPD 模组宣传图" src="./images/PNG-1.png" width="640" /></p>

## 目录

- [规格参数](#规格参数)
- [相关资料](#相关资料)
- [仓库结构](#仓库结构)
- [购买链接](#购买链接)
- [技术支持](#技术支持)

---

## 规格参数

| 项目 | 规格 |
| ---- | ---- |
| 尺寸 | 3.7 英寸 |
| 类型 | EPD |
| 分辨率 | 480×720 |
| 外形尺寸 | 58 x 85.64 x 0.9 mm |
| 有效显示区域 | — |
| 接口 | SPI |
| 驱动 IC | — |
| 触摸驱动 | — |

> 完整外形尺寸、FPC 定义、供电与时序以产品规格书 / 驱动手册为准。

## 相关资料

| 分类 | 文件 |
| ---- | ---- |
| 规格文档 | [`EPD037A02.pdf`](./datasheets/EPD037A02.pdf) |
| CAD 图纸 | [`3.7inch-C5-V1.stl`](./cad/3.7inch-C5-V1.stl) |
| CAD 图纸 | [`3.7inch-C5-V8.STEP`](./cad/3.7inch-C5-V8.STEP) |
| CAD 图纸 | [`3D_3.7E6EINK_MODULE.step`](./cad/3D_3.7E6EINK_MODULE.step) |
| CAD 图纸 | [`T037A02.SLDASM`](./cad/T037A02.SLDASM) |
| CAD 图纸 | [`T037A02.STEP`](./cad/T037A02.STEP) |
| 转接板资料 | [`3.7寸6色墨水屏模组_适配树莓派5原理图.pdf`](./adapter/3.7%E5%AF%B86%E8%89%B2%E5%A2%A8%E6%B0%B4%E5%B1%8F%E6%A8%A1%E7%BB%84_%E9%80%82%E9%85%8D%E6%A0%91%E8%8E%93%E6%B4%BE5%E5%8E%9F%E7%90%86%E5%9B%BE.pdf) |
| 转接板资料 | [`3.7寸E6墨水屏底板原理图.pdf`](./adapter/3.7%E5%AF%B8E6%E5%A2%A8%E6%B0%B4%E5%B1%8F%E5%BA%95%E6%9D%BF%E5%8E%9F%E7%90%86%E5%9B%BE.pdf) |
| 转接板资料 | [`3.7寸墨水屏模组_适配树莓派.pdf`](./adapter/3.7%E5%AF%B8%E5%A2%A8%E6%B0%B4%E5%B1%8F%E6%A8%A1%E7%BB%84_%E9%80%82%E9%85%8D%E6%A0%91%E8%8E%93%E6%B4%BE.pdf) |

## 仓库结构

```text
display-epd-3.7inch-480x720/ # 仓库根（导航见 ../../README.md，示例工程见根目录 examples/）
└── versions/
    └── EPD037A02/        # 本料号完整资料
        ├── README.md
        ├── README_EN.md
        ├── osptek.yml
        ├── images/
        ├── datasheets/       # 产品规格书 + 驱动/触摸 IC 数据手册
        ├── cad/              # 外形/盖板 CAD
        └── adapter/          # 转接板资料 + 转接板图片
```

## 购买链接

见[仓库首页](../../README.md#购买链接)。

## 技术支持

见[仓库首页](../../README.md#技术支持)。

---

<p align="center"><sub>© 2026 OSPTEK 鱼鹰光电 · 本仓库资料采用 CC BY 4.0 许可</sub></p>
