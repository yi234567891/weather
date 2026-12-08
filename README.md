# AI 智能天气识别与预警系统

一个可直接本地运行的天气识别与预警原型，支持四种输入能力：

- 城市样例数据
- 手动录入天气参数
- 串口硬件实时上传
- 天空 / 现场图片视觉识别

后端只用 Python 标准库 `http.server`，前端是原生 HTML / CSS / JavaScript，不依赖前端构建工具。

## 目录结构

```text
weather/
├── app.py                      # 启动入口
├── requirements.txt            # 基础运行依赖
├── requirements-vision.txt     # 视觉识别额外依赖（可选）
├── static/                     # 前端页面
├── examples/
│   └── arduino_serial_sender/  # 示例硬件发送程序
└── weather_ai/
    ├── config.py               # 配置（路径 / 端口，支持环境变量覆盖）
    ├── server.py               # HTTP 服务与路由
    ├── analysis.py             # 预警规则引擎
    ├── data.py                 # 城市样例数据
    ├── serial_service.py       # 串口接收
    ├── vision.py               # 图像识别与像素指标
    └── best.pt                 # YOLOv5 分类权重（随仓库提供）
```

## 快速开始

环境要求：Python 3.10+。

```bash
git clone https://github.com/yi234567891/weather.git
cd weather
python -m pip install -r requirements.txt
python app.py
```

然后访问 <http://127.0.0.1:8000>。

城市样例、手动录入、串口模拟这三类功能开箱即用；**图片视觉识别需要额外准备 YOLOv5 源码和推理依赖**，见下方「视觉识别」章节。缺少依赖时接口会返回明确错误，不会静默退回像素规则分类。

## 配置项

全部通过环境变量设置，未设置时使用默认值。默认值中的路径都相对本仓库根目录，不含任何机器专属路径。

| 环境变量 | 默认值 | 说明 |
| --- | --- | --- |
| `WEATHER_HOST` | `127.0.0.1` | 服务监听地址，改成 `0.0.0.0` 可供局域网访问 |
| `WEATHER_PORT` | `8000` | 服务端口 |
| `WEATHER_MODEL_PATH` | `<仓库>/weather_ai/best.pt` | 分类权重路径 |
| `WEATHER_YOLOV5_DIR` | `<仓库>/yolov5` | YOLOv5 源码目录 |

PowerShell 示例：

```powershell
$env:WEATHER_PORT = "8080"
$env:WEATHER_YOLOV5_DIR = "D:\libs\yolov5"
python app.py
```

bash / macOS / Linux 示例：

```bash
WEATHER_PORT=8080 WEATHER_YOLOV5_DIR=/opt/yolov5 python app.py
```

## 视觉识别（可选）

权重文件 `weather_ai/best.pt` 已随仓库提供，当前训练类别为 `cloudy`、`foggy`、`rainy`、`sunrise`、`tornado`。但推理时还需要 **YOLOv5 源码**（代码用其中的 `models.experimental.attempt_load` 加载权重），这部分第三方源码不在本仓库内。

准备步骤：

```bash
# 1) 把 YOLOv5 源码放到默认约定位置（也可改用 WEATHER_YOLOV5_DIR 指向别处）
git clone https://github.com/ultralytics/yolov5.git yolov5

# 2) 安装推理依赖
python -m pip install -r requirements-vision.txt
python -m pip install -r yolov5/requirements.txt
```

> GPU 用户请先到 <https://pytorch.org> 选择与本机 CUDA 版本匹配的 `torch` / `torchvision` 安装命令，再装其余依赖。`yolov5/` 已加入 `.gitignore`，不会被提交。

启动后访问 `/api/vision/status` 可查看模型是否加载成功、使用的设备（CPU / CUDA）、类别列表，以及失败时的具体原因。

分类模型输出类别、Softmax 概率和置信度；低于 50% 时显示「无法确定」。模型只负责整图类别判断。系统仍会额外计算以下像素特征，作为解释和估算指标的辅助信息：

- 蓝天占比
- 灰云占比
- 亮云占比
- 暗区占比
- 雾霾特征
- 图像反差

像素特征会用于估算并融合以下指标：

- `cloud_cover`
- `visibility`
- `aqi`
- `rainfall`
- `lightning_risk`

最终把模型识别类别、像素估算指标和当前表单 / 传感器数据一起送入预警引擎，得到一份「视觉融合」的天气研判结果。像素估算的降雨、AQI、能见度和雷电风险**不是模型直接测量值**，应以实体传感器为准。

## 串口模式说明

串口模式推荐使用 `ESP32`、`Arduino`、`STM32` 等控制器，通过 `USB / 串口` 向电脑连续发送一行一条的数据。页面上的串口号可自行修改：Windows 一般是 `COM3`，Linux 常见 `/dev/ttyUSB0`，macOS 常见 `/dev/cu.usbmodem*`。

系统当前支持两种串口数据格式：

### 1. JSON 一行一条

```text
{"device_id":"station-001","city":"校园站点","temperature":29.6,"humidity":83,"wind_speed":7.2,"rainfall":12,"pressure":1006,"visibility":4800,"aqi":58,"lightning_risk":45,"cloud_cover":76}
```

### 2. `key=value` 一行一条

```text
device_id=station-001,city=校园站点,temperature=29.6,humidity=83,wind_speed=7.2,rainfall=12,pressure=1006,visibility=4800,aqi=58,lightning_risk=45,cloud_cover=76
```

没有硬件时可用 `POST /api/serial/mock` 注入一条模拟数据来体验完整链路。

## API 一览

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/` | 前端页面 |
| GET | `/api/cities` | 可用城市列表 |
| GET | `/api/weather?city=北京` | 城市样例分析结果 |
| GET | `/api/latest` | 最新一条串口数据的分析结果 |
| GET | `/api/serial/status` | 串口连接状态 |
| GET | `/api/vision/status` | 视觉模型状态与错误原因 |
| POST | `/api/analyze` | 手动录入天气参数并分析 |
| POST | `/api/vision/analyze` | 图片识别（`image_data`、`metrics`） |
| POST | `/api/serial/connect` | 连接串口（`port`、`baudrate`） |
| POST | `/api/serial/disconnect` | 断开串口 |
| POST | `/api/serial/mock` | 注入模拟串口数据 |

## 示例硬件发送程序

- [examples/arduino_serial_sender/arduino_serial_sender.ino](examples/arduino_serial_sender/arduino_serial_sender.ino)

## 常见问题

- **视觉识别不可用**：先看 `/api/vision/status` 返回的 `error`，按提示补齐权重、YOLOv5 源码或推理依赖。
- **端口被占用**：用 `WEATHER_PORT` 换一个端口。
- **串口功能禁用**：说明未安装 `pyserial`，执行 `python -m pip install pyserial`。
- **模型加载失败**：多为 `best.pt` 与 YOLOv5 / PyTorch 版本不兼容，请保持权重与源码版本匹配。

## 后续可扩展方向

1. 接入摄像头实时视频流，而不是手动上传图片
2. 保存历史图像与气象数据，做趋势对比
3. 增加多摄像头、多站点联动识别
4. 接入短信、企业微信、钉钉等预警推送
