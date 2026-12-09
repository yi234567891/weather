# AI 智能天气识别与预警系统

一个可直接本地运行的天气识别与预警原型，支持四种输入能力：

- 城市样例数据
- 手动录入天气参数
- 串口硬件实时上传
- 天空 / 现场图片视觉识别

后端只用 Python 标准库 `http.server`，前端是原生 HTML / CSS / JavaScript，不依赖前端构建工具。研判结果会落库到 SQLite，预警阈值可通过 JSON 配置热更新，API 可按需开启令牌鉴权。

## 目录结构

```text
weather/
├── app.py                      # 启动入口（等价于 python -m weather_ai）
├── pyproject.toml              # 项目元数据、依赖、ruff / pytest 配置
├── requirements.txt            # 基础运行依赖（部署环境用）
├── requirements-vision.txt     # 视觉识别额外依赖（可选）
├── .github/workflows/ci.yml    # CI：多版本测试 + 接口冒烟
├── .pre-commit-config.yaml     # 提交前检查（可选启用）
├── static/                     # 前端页面
├── examples/
│   └── arduino_serial_sender/  # 示例硬件发送程序
├── tests/
│   └── test_analysis.py        # 单元测试（标准库 unittest）
├── weather_ai/
│   ├── __main__.py             # python -m weather_ai 入口
│   ├── config.py               # 配置（路径 / 端口 / 鉴权，支持环境变量覆盖）
│   ├── server.py               # HTTP 服务与路由（含鉴权、请求体限流）
│   ├── analysis.py             # 预警规则引擎（配置驱动）
│   ├── thresholds.py           # 阈值配置加载、校验与热更新
│   ├── thresholds.json         # 可编辑的预警阈值配置
│   ├── storage.py              # SQLite 历史研判记录
│   ├── data.py                 # 城市样例数据
│   ├── models.py               # Alert 数据类
│   ├── utils.py                # 通用工具
│   ├── serial_service.py       # 串口接收
│   ├── vision.py               # 图像识别与像素指标
│   └── best.pt                 # YOLOv5 分类权重（随仓库提供）
└── data/                       # 运行时生成的 SQLite 数据库（已加入 .gitignore）
```

## 快速开始

环境要求：Python 3.10+。

```bash
git clone https://github.com/yi234567891/weather.git
cd weather
python -m pip install -r requirements.txt
python -m weather_ai        # 等价于 python app.py
```

然后访问 <http://127.0.0.1:8000>。

城市样例、手动录入、串口模拟这三类功能开箱即用；**图片视觉识别需要额外准备 YOLOv5 源码和推理依赖**，见下方「视觉识别」章节。缺少依赖时接口会返回明确错误，不会静默退回像素规则分类。

运行单元测试（无需额外依赖）：

```bash
python -m unittest discover -s tests -v
```

## 配置项

全部通过环境变量设置，未设置时使用默认值。默认值中的路径都相对本仓库根目录，不含任何机器专属路径。

| 环境变量 | 默认值 | 说明 |
| --- | --- | --- |
| `WEATHER_HOST` | `127.0.0.1` | 服务监听地址，改成 `0.0.0.0` 可供局域网访问 |
| `WEATHER_PORT` | `8000` | 服务端口 |
| `WEATHER_MODEL_PATH` | `<仓库>/weather_ai/best.pt` | 分类权重路径 |
| `WEATHER_YOLOV5_DIR` | `<仓库>/yolov5` | YOLOv5 源码目录 |
| `WEATHER_API_TOKEN` | 空（不鉴权） | 设置后所有 `/api/*` 请求需带 `Authorization: Bearer <token>` |
| `WEATHER_DB_PATH` | `<仓库>/data/weather.db` | 历史研判记录的 SQLite 文件 |
| `WEATHER_THRESHOLDS_FILE` | `<仓库>/weather_ai/thresholds.json` | 预警阈值配置文件 |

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

## API 鉴权

默认为了本地演示方便不启用鉴权，启动时会在控制台打印安全警告。需要对外提供服务时，设置 `WEATHER_API_TOKEN`：

```bash
WEATHER_API_TOKEN="your-long-random-token" python app.py
```

启用后：

- 所有 `/api/*` 请求必须带 `Authorization: Bearer <token>`，否则返回 `401`；令牌比较使用 `hmac.compare_digest`，避免时序侧信道。
- 静态页面（`/`、`/app.js`、`/styles.css` 等）无需令牌，方便先打开页面。
- 页面右下角提供「API Token」输入框，填入后保存在浏览器 `localStorage`（键名 `weather_api_token`），后续请求自动携带请求头；清空并保存即可取消。

> 这是原型级的访问控制，没有用户体系、过期与刷新机制。生产环境应改用 HTTPS + 正规会话 / OAuth，并避免把长期令牌放在前端本地存储中。

## 预警阈值配置

预警规则已从硬编码改为 `weather_ai/thresholds.json` 配置驱动，共 7 类规则：`heatwave`、`coldwave`、`rainstorm`、`gale`、`air`、`thunderstorm`、`fog`。支持两种规则类型：

- `threshold`：单指标分级，按 `levels` 顺序命中第一个满足的级别（高等级写在前面）。
- `compound`：多指标组合条件，`any` 中任一条件组（组内 `all` 全部满足）即触发。

修改后**无需重启服务**，配置文件变更会自动热加载。配置采用「按索引合并」，只想调整一个阈值时不必复制整份配置。例如把高温红色预警从 38℃ 改为 30℃：

```json
{ "heatwave": { "levels": [ { "threshold": 30 } ] } }
```

其余字段（标题、等级、分值、说明）以及未提及的规则都会保留。

文件缺失、JSON 损坏或结构非法时会回退到内置默认值，并在控制台打印一次 `[thresholds] 配置无效` 警告；用 `WEATHER_THRESHOLDS_FILE` 可指向仓库外的自定义配置。可用 `python -m unittest tests.test_analysis.ThresholdsTests -v` 单独验证加载与回退行为。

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
| GET | `/api/history?limit=50` | 历史研判记录，按时间倒序，最多 200 条 |
| POST | `/api/analyze` | 手动录入天气参数并分析（结果落库） |
| POST | `/api/vision/analyze` | 图片识别（`image_data`、`metrics`，结果落库） |
| POST | `/api/serial/connect` | 连接串口（`port`、`baudrate`） |
| POST | `/api/serial/disconnect` | 断开串口 |
| POST | `/api/serial/mock` | 注入模拟串口数据（结果落库） |

三个分析类接口（`analyze`、`vision/analyze`、`serial/mock`）成功后会各写入一条历史记录；写库失败只打印告警，不影响实时分析响应。普通请求体上限 64KB，图片接口放宽到 12MB。

## 测试

```bash
python -m unittest discover -s tests -v
```

`tests/test_analysis.py` 覆盖：输入归一化与边界、各预警阈值分支、复合规则、输出结构、阈值配置与旧规则的一致性（随机差分）、配置热加载与损坏回退、SQLite 读写与容错。全部基于标准库 `unittest`，不依赖串口硬件或视觉模型。

### 开发环境与 CI

项目元数据、依赖、`ruff` 与 `pytest` 配置都收在 `pyproject.toml` 里，`requirements.txt` 保留给部署环境。

```bash
python -m pip install -e ".[dev]"   # 可编辑安装 + ruff / pytest / pre-commit
ruff check .                        # 代码检查
pre-commit install                  # 可选：提交前自动跑格式与冲突检查
```

安装后也可以直接用控制台命令启动：`weather-ai`。

CI（`.github/workflows/ci.yml`）在每次 push 和 PR 时运行：Python 3.10 / 3.11 / 3.12 / 3.13 四版本矩阵 → 安装依赖 → 字节编译 → 27 个单元测试 → 启动服务做接口冒烟（首页 200、无令牌 401、带令牌可用、分析落库、历史可查）。

## 示例硬件发送程序

- [examples/arduino_serial_sender/arduino_serial_sender.ino](examples/arduino_serial_sender/arduino_serial_sender.ino)

## 常见问题

- **视觉识别不可用**：先看 `/api/vision/status` 返回的 `error`，按提示补齐权重、YOLOv5 源码或推理依赖。
- **端口被占用**：用 `WEATHER_PORT` 换一个端口。
- **串口功能禁用**：说明未安装 `pyserial`，执行 `python -m pip install pyserial`。
- **模型加载失败**：多为 `best.pt` 与 YOLOv5 / PyTorch 版本不兼容，请保持权重与源码版本匹配。
- **API 返回 401**：已设置 `WEATHER_API_TOKEN`，请求需带 `Authorization: Bearer <token>`，或在页面右下角填入令牌后保存。
- **改了阈值没生效**：检查控制台是否有 `[thresholds] 配置无效` 警告，通常是 JSON 结构不完整或规则类型写错；修正后会自动热加载，无需重启。

## 后续可扩展方向

1. 接入摄像头实时视频流，而不是手动上传图片
2. 在已落库的研判记录基础上，增加历史图像存档与趋势对比图表
3. 增加多摄像头、多站点联动识别
4. 接入短信、企业微信、钉钉等预警推送
5. 用 HTTPS + 用户体系替换当前的静态令牌鉴权
6. 为预警阈值增加按地区 / 季节切换的多套配置档
