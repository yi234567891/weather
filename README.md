# AI 智能天气识别与预警系统

这是一个可直接本地运行的天气识别与预警原型，支持四种输入能力：

- 城市样例数据
- 手动录入天气参数
- 串口硬件实时上传
- 天空 / 现场图片视觉识别

## 启动方式

在项目根目录执行：

```powershell
python app.py
```

然后访问：

[http://127.0.0.1:8000](http://127.0.0.1:8000)

## 当前能力

- 后端：Python 标准库 `http.server`
- 图像识别：YOLOv5 分类模型（PyTorch），并使用 `Pillow + numpy` 计算辅助视觉指标
- 串口接入：`pyserial`
- 前端：原生 HTML / CSS / JavaScript
- 智能分析：基于天气要素的可扩展规则引擎

## 视觉识别说明

图片识别使用 YOLOv5 分类权重 `C:\Users\chen\Desktop\best.pt`，当前训练类别为 `cloudy`、`foggy`、`rainy`、`sunrise`、`tornado`。后端启动时会尝试加载模型；模型文件或推理依赖不可用时，视觉识别接口会显示具体错误，不会静默退回像素规则分类。

默认还需要 YOLOv5 源码目录 `C:\Users\chen\Desktop\yolov5\yolov5-master`，以及兼容该权重的 PyTorch、torchvision、OpenCV 和 Ultralytics 依赖。可在运行应用的同一个 PowerShell 会话中安装 YOLOv5 仓库对应依赖，再启动应用：

```powershell
python -m pip install -r C:\Users\chen\Desktop\yolov5\yolov5-master\requirements.txt
```

也可以通过环境变量 `WEATHER_MODEL_PATH` 和 `WEATHER_YOLOV5_DIR` 指定模型与源码目录。

分类模型输出类别、Softmax 概率和置信度；低于 50% 时显示“无法确定”。模型只负责整图类别判断。系统仍会额外计算以下像素特征，作为解释和估算指标的辅助信息：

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

最终把模型识别类别、像素估算指标和当前表单/传感器数据一起送入预警引擎，得到一份“视觉融合”的天气研判结果。像素估算的降雨、AQI、能见度和雷电风险不是模型直接测量值，应以实体传感器为准。

## 串口模式说明

串口模式推荐使用 `ESP32`、`Arduino`、`STM32` 等控制器，通过 `USB/串口` 向电脑连续发送一行一条的数据。

系统当前支持两种串口数据格式：

### 1. JSON 一行一条

```text
{"device_id":"station-001","city":"校园站点","temperature":29.6,"humidity":83,"wind_speed":7.2,"rainfall":12,"pressure":1006,"visibility":4800,"aqi":58,"lightning_risk":45,"cloud_cover":76}
```

### 2. `key=value` 一行一条

```text
device_id=station-001,city=校园站点,temperature=29.6,humidity=83,wind_speed=7.2,rainfall=12,pressure=1006,visibility=4800,aqi=58,lightning_risk=45,cloud_cover=76
```

## 示例硬件发送程序

- [examples/arduino_serial_sender/arduino_serial_sender.ino](/C:/Users/chen/Documents/weather/examples/arduino_serial_sender/arduino_serial_sender.ino)

## 安装依赖

如果当前环境还没有串口和视觉库，可执行：

```powershell
python -m pip install pyserial pillow numpy
```

## 后续可扩展方向

1. 接入摄像头实时视频流，而不是手动上传图片
2. 保存历史图像与气象数据，做趋势对比
3. 增加多摄像头、多站点联动识别
4. 接入短信、企业微信、钉钉等预警推送
