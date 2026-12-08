const fallbackAnalyses = {
  北京: {
    city: "北京",
    source: "sample",
    metrics: {
      city: "北京",
      device_id: "sample-bj-001",
      temperature: 34,
      humidity: 48,
      wind_speed: 8,
      rainfall: 5,
      pressure: 1008,
      visibility: 9000,
      aqi: 86,
      lightning_risk: 18,
      cloud_cover: 42,
      timestamp: "2026-05-25 09:00:00",
    },
    summary: {
      primary_condition: "高温热浪",
      risk_score: 68,
      risk_level: "关注",
      comfort_index: 59,
      confidence: 74,
      narrative: "北京当前以高温热浪为主，系统综合温度、降水、风速、湿度和空气质量后，判断整体风险为关注。",
    },
    alerts: [
      {
        title: "高温黄色提示",
        severity: "medium",
        detail: "午后热负荷明显上升，建议补水并减少长时间暴晒。",
      },
    ],
    timeline: [
      { label: "0-2小时", summary: "高温维持，注意补水和防晒", risk: 68 },
      { label: "2-6小时", summary: "午后地表升温，风险继续抬升", risk: 74 },
      { label: "6-12小时", summary: "夜间热风险略有回落", risk: 60 },
    ],
    recommendations: [
      "保持 30 分钟一次的数据刷新节奏，持续观察风险值变化。",
      "户外巡检和活动尽量避开午后高温时段。",
      "重点关注校园、园区和交通节点的热暴露风险。",
    ],
  },
  上海: {
    city: "上海",
    source: "sample",
    metrics: {
      city: "上海",
      device_id: "sample-sh-001",
      temperature: 29,
      humidity: 82,
      wind_speed: 11,
      rainfall: 32,
      pressure: 1002,
      visibility: 5500,
      aqi: 64,
      lightning_risk: 56,
      cloud_cover: 78,
      timestamp: "2026-05-25 09:00:00",
    },
    summary: {
      primary_condition: "阴雨波动",
      risk_score: 72,
      risk_level: "关注",
      comfort_index: 50,
      confidence: 86,
      narrative: "上海当前处于阴雨波动阶段，建议重点关注通勤时段排水、道路湿滑和局地阵风风险。",
    },
    alerts: [
      {
        title: "强降雨黄色提示",
        severity: "medium",
        detail: "局部道路湿滑，建议携带雨具并关注易积水路段。",
      },
      {
        title: "阵风蓝色提示",
        severity: "low",
        detail: "骑行与桥面通行需注意瞬时风力变化。",
      },
    ],
    timeline: [
      { label: "0-2小时", summary: "降雨过程持续", risk: 72 },
      { label: "2-6小时", summary: "风雨扰动略有增强", risk: 78 },
      { label: "6-12小时", summary: "夜间风险趋于回落", risk: 60 },
    ],
    recommendations: [
      "地铁口、下穿通道和易积水路段需要重点巡查。",
      "通勤高峰前同步发布慢行与绕行提醒。",
      "继续观察局地雷电风险是否进一步上升。",
    ],
  },
  广州: {
    city: "广州",
    source: "sample",
    metrics: {
      city: "广州",
      device_id: "sample-gz-001",
      temperature: 31,
      humidity: 88,
      wind_speed: 13,
      rainfall: 68,
      pressure: 998,
      visibility: 4200,
      aqi: 52,
      lightning_risk: 74,
      cloud_cover: 90,
      timestamp: "2026-05-25 09:00:00",
    },
    summary: {
      primary_condition: "强对流天气",
      risk_score: 90,
      risk_level: "严重",
      comfort_index: 36,
      confidence: 96,
      narrative: "广州当前以强对流天气为主，系统识别到暴雨、雷暴和大风叠加风险，建议进入重点处置状态。",
    },
    alerts: [
      {
        title: "雷暴大风预警",
        severity: "high",
        detail: "强对流触发概率高，建议暂停户外聚集和涉水活动。",
      },
      {
        title: "暴雨橙色预警",
        severity: "high",
        detail: "降雨强度较大，低洼区域与通勤时段风险明显升高。",
      },
      {
        title: "大风橙色预警",
        severity: "high",
        detail: "户外设施和临建需要加固，出行注意横风影响。",
      },
    ],
    timeline: [
      { label: "0-2小时", summary: "风险已进入监测窗口", risk: 90 },
      { label: "2-6小时", summary: "局地波动增强，建议提高巡检频率", risk: 96 },
      { label: "6-12小时", summary: "预警仍在持续，需关注高风险场景", risk: 82 },
    ],
    recommendations: [
      "提前排查低洼积水点、地下空间和短时停电影响区域。",
      "广告牌、脚手架、塔吊和临时棚架需要完成加固复核。",
      "将预警信息同步到值班群，避免现场感知与平台数据脱节。",
    ],
  },
};

const DESIGN_WIDTH = 1720;
const DESIGN_HEIGHT = 960;

const state = {
  cities: [],
  currentCity: "北京",
  offlineMode: false,
  latestSerialStatus: null,
  latestVision: null,
  selectedImageData: "",
  serialTimer: null,
  currentView: "homeView",
  visionAvailable: true,
  visionError: "",
};

const fields = {
  scaleFrame: document.querySelector("#scaleFrame"),
  appShell: document.querySelector("#appShell"),
  citySelect: document.querySelector("#citySelect"),
  cityName: document.querySelector("#cityName"),
  deviceName: document.querySelector("#deviceName"),
  temperature: document.querySelector("#temperature"),
  humidity: document.querySelector("#humidity"),
  windSpeed: document.querySelector("#windSpeed"),
  rainfall: document.querySelector("#rainfall"),
  pressure: document.querySelector("#pressure"),
  visibility: document.querySelector("#visibility"),
  aqi: document.querySelector("#aqi"),
  lightning: document.querySelector("#lightning"),
  cloudCover: document.querySelector("#cloudCover"),
  form: document.querySelector("#weatherForm"),
  refreshButton: document.querySelector("#refreshButton"),
  riskScore: document.querySelector("#riskScore"),
  confidence: document.querySelector("#confidence"),
  comfortIndex: document.querySelector("#comfortIndex"),
  riskPill: document.querySelector("#riskPill"),
  conditionTitle: document.querySelector("#conditionTitle"),
  summaryText: document.querySelector("#summaryText"),
  sourceText: document.querySelector("#sourceText"),
  receivedAt: document.querySelector("#receivedAt"),
  deviceId: document.querySelector("#deviceId"),
  homeAlertPreview: document.querySelector("#homeAlertPreview"),
  homeTimelinePreview: document.querySelector("#homeTimelinePreview"),
  homeMetricPreview: document.querySelector("#homeMetricPreview"),
  dataModeText: document.querySelector("#dataModeText"),
  serialStatusText: document.querySelector("#serialStatusText"),
  visionStatusText: document.querySelector("#visionStatusText"),
  alertList: document.querySelector("#alertList"),
  timeline: document.querySelector("#timeline"),
  recommendations: document.querySelector("#recommendations"),
  metricCards: document.querySelector("#metricCards"),
  metricCardTemplate: document.querySelector("#metricCardTemplate"),
  serialPill: document.querySelector("#serialPill"),
  serialPort: document.querySelector("#serialPort"),
  baudrate: document.querySelector("#baudrate"),
  autoRefresh: document.querySelector("#autoRefresh"),
  connectButton: document.querySelector("#connectButton"),
  disconnectButton: document.querySelector("#disconnectButton"),
  serialHint: document.querySelector("#serialHint"),
  serialSourceTextMirror: document.querySelector("#serialSourceTextMirror"),
  serialReceivedMirror: document.querySelector("#serialReceivedMirror"),
  serialDeviceMirror: document.querySelector("#serialDeviceMirror"),
  visionImage: document.querySelector("#visionImage"),
  visionPreview: document.querySelector("#visionPreview"),
  visionAnalyzeButton: document.querySelector("#visionAnalyzeButton"),
  visionClearButton: document.querySelector("#visionClearButton"),
  visionToAlertButton: document.querySelector("#visionToAlertButton"),
  visionPill: document.querySelector("#visionPill"),
  visionHint: document.querySelector("#visionHint"),
  visionHeadline: document.querySelector("#visionHeadline"),
  visionSummary: document.querySelector("#visionSummary"),
  visionMetrics: document.querySelector("#visionMetrics"),
  visionMetricsMirror: document.querySelector("#visionMetricsMirror"),
  viewSections: Array.from(document.querySelectorAll(".workspace-view")),
  launcherButtons: Array.from(document.querySelectorAll("[data-open-view]")),
  backButtons: Array.from(document.querySelectorAll("[data-back-home]")),
};

function severityLabel(severity) {
  return (
    {
      critical: "严重风险",
      high: "较高风险",
      medium: "重点关注",
      low: "轻度提醒",
      none: "平稳",
    }[severity] || "平稳"
  );
}

function summarySeverity(score) {
  if (score >= 90) return "critical";
  if (score >= 75) return "high";
  if (score >= 55) return "medium";
  if (score >= 35) return "low";
  return "none";
}

function sourceLabel(source) {
  return (
    {
      serial: "串口硬件",
      sample: "样例数据",
      manual: "手动输入",
      vision_fusion: "视觉融合",
    }[source] || "未知来源"
  );
}

function createElement(tagName, className, text) {
  const element = document.createElement(tagName);
  if (className) {
    element.className = className;
  }
  if (text !== undefined) {
    element.textContent = text;
  }
  return element;
}

function updateAdaptiveScale() {
  if (!fields.scaleFrame || !fields.appShell) {
    return;
  }

  const viewportWidth = window.visualViewport?.width || window.innerWidth;
  const viewportHeight = window.visualViewport?.height || window.innerHeight;
  const scale = Math.min(viewportWidth / DESIGN_WIDTH, viewportHeight / DESIGN_HEIGHT);
  const safeScale = Number.isFinite(scale) && scale > 0 ? scale : 1;

  fields.scaleFrame.style.width = `${Math.round(DESIGN_WIDTH * safeScale)}px`;
  fields.scaleFrame.style.height = `${Math.round(DESIGN_HEIGHT * safeScale)}px`;
  fields.appShell.style.transform = `scale(${safeScale})`;
}

async function fetchJson(url, options) {
  const token = localStorage.getItem("weather_api_token") || "";
  const headers = new Headers(options?.headers || {});
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  const response = await fetch(url, { ...(options || {}), headers });
  if (!response.ok) {
    if (response.status === 401) {
      throw new Error("未授权：请在页面右下角填写 API Token 后重试");
    }
    throw new Error(`请求失败：${response.status}`);
  }
  return response.json();
}

function setupTokenPanel() {
  const input = document.querySelector("#apiTokenInput");
  const saveButton = document.querySelector("#apiTokenSave");
  const hint = document.querySelector("#apiTokenHint");
  if (!input || !saveButton) {
    return;
  }
  input.value = localStorage.getItem("weather_api_token") || "";
  saveButton.addEventListener("click", () => {
    const value = input.value.trim();
    if (value) {
      localStorage.setItem("weather_api_token", value);
    } else {
      localStorage.removeItem("weather_api_token");
    }
    if (hint) {
      hint.textContent = value ? "已保存" : "已清除";
      setTimeout(() => {
        hint.textContent = "";
      }, 2000);
    }
  });
}

function setOfflineMode(enabled) {
  state.offlineMode = enabled;
  fields.refreshButton.textContent = enabled ? "离线演示模式" : "刷新城市样例";
  fields.dataModeText.textContent = enabled ? "离线演示" : "在线接口";
}

function switchView(viewId) {
  state.currentView = viewId;
  fields.viewSections.forEach((section) => {
    section.classList.toggle("active", section.id === viewId);
  });
}

function setFormValues(metrics) {
  fields.cityName.value = metrics.city ?? "";
  fields.deviceName.value = metrics.device_id ?? "";
  fields.temperature.value = metrics.temperature ?? "";
  fields.humidity.value = metrics.humidity ?? "";
  fields.windSpeed.value = metrics.wind_speed ?? "";
  fields.rainfall.value = metrics.rainfall ?? "";
  fields.pressure.value = metrics.pressure ?? "";
  fields.visibility.value = metrics.visibility ?? "";
  fields.aqi.value = metrics.aqi ?? "";
  fields.lightning.value = metrics.lightning_risk ?? "";
  fields.cloudCover.value = metrics.cloud_cover ?? "";
}

function createMetricCard(label, value) {
  const template = fields.metricCardTemplate?.content?.firstElementChild;
  if (!template) {
    const card = createElement("article", "metric-card");
    card.append(createElement("span", "metric-card-label", label));
    card.append(createElement("strong", "metric-card-value", value));
    return card;
  }

  const card = template.cloneNode(true);
  card.querySelector(".metric-card-label").textContent = label;
  card.querySelector(".metric-card-value").textContent = value;
  return card;
}

function renderAlertList(alerts) {
  fields.alertList.innerHTML = "";

  if (!alerts || alerts.length === 0) {
    const empty = createElement("article", "alert-item");
    empty.append(createElement("p", "", "当前未触发显著预警，系统建议维持常规监测。"));
    fields.alertList.append(empty);
    return;
  }

  alerts.forEach((alert) => {
    const item = createElement("article", "alert-item");
    const top = createElement("div", "alert-top");
    top.append(createElement("strong", "", alert.title));
    top.append(createElement("span", `alert-badge ${alert.severity}`, severityLabel(alert.severity)));
    item.append(top, createElement("p", "", alert.detail));
    fields.alertList.append(item);
  });
}

function renderTimeline(items) {
  fields.timeline.innerHTML = "";

  (items || []).forEach((item) => {
    const node = createElement("article", "timeline-item");
    const top = createElement("div", "timeline-top");
    top.append(createElement("strong", "", item.label));
    top.append(createElement("span", "", `${item.risk} / 100`));

    const track = createElement("div", "risk-track");
    const fill = createElement("div", "risk-fill");
    fill.style.width = `${item.risk}%`;
    track.append(fill);

    node.append(top, createElement("p", "", item.summary), track);
    fields.timeline.append(node);
  });
}

function renderHomeAlertPreview(alerts) {
  fields.homeAlertPreview.innerHTML = "";
  const items =
    alerts && alerts.length
      ? alerts.slice(0, 2)
      : [{ title: "天气状态平稳", detail: "当前未触发高等级预警，请继续保持常规监测。", severity: "none" }];

  items.forEach((alert) => {
    const node = createElement("article", `mini-alert-item ${alert.severity || "none"}`);
    node.append(createElement("strong", "", alert.title));
    node.append(createElement("p", "", alert.detail));
    fields.homeAlertPreview.append(node);
  });
}

function renderHomeTimelinePreview(items) {
  fields.homeTimelinePreview.innerHTML = "";

  (items || []).slice(0, 3).forEach((item) => {
    const node = createElement("article", "mini-timeline-item");
    const top = createElement("div", "mini-timeline-top");
    top.append(createElement("strong", "", item.label));
    top.append(createElement("span", "", `${item.risk}`));

    const line = createElement("div", "mini-risk-line");
    const fill = createElement("div", "mini-risk-fill");
    fill.style.width = `${item.risk}%`;
    line.append(fill);

    node.append(top, createElement("p", "", item.summary), line);
    fields.homeTimelinePreview.append(node);
  });
}

function renderRecommendations(items) {
  fields.recommendations.innerHTML = "";
  (items || []).forEach((item) => {
    fields.recommendations.append(createElement("li", "", item));
  });
}

function renderMetrics(metrics) {
  const cards = [
    ["温度", `${metrics.temperature} °C`],
    ["湿度", `${metrics.humidity} %`],
    ["风速", `${metrics.wind_speed} m/s`],
    ["降水", `${metrics.rainfall} mm`],
    ["气压", `${metrics.pressure} hPa`],
    ["能见度", `${metrics.visibility} m`],
    ["AQI", `${metrics.aqi}`],
    ["雷电风险", `${metrics.lightning_risk} %`],
    ["云量", `${metrics.cloud_cover} %`],
  ];

  fields.metricCards.innerHTML = "";
  cards.forEach(([label, value]) => {
    fields.metricCards.append(createMetricCard(label, value));
  });
}

function renderHomeMetricPreview(metrics) {
  const items = [
    ["温度", `${metrics.temperature} °C`],
    ["湿度", `${metrics.humidity} %`],
    ["风速", `${metrics.wind_speed} m/s`],
    ["降水", `${metrics.rainfall} mm`],
    ["能见度", `${metrics.visibility} m`],
    ["AQI", `${metrics.aqi}`],
  ];

  fields.homeMetricPreview.innerHTML = "";
  items.forEach(([label, value]) => {
    fields.homeMetricPreview.append(createMetricCard(label, value));
  });
}

function renderVisionMetrics(vision) {
  const targets = [fields.visionMetrics, fields.visionMetricsMirror];

  targets.forEach((target) => {
    target.innerHTML = "";

    if (!vision) {
      target.append(createMetricCard("状态", "等待图片"));
      target.append(createMetricCard("蓝天占比", "--"));
      target.append(createMetricCard("灰云占比", "--"));
      target.append(createMetricCard("明亮云层", "--"));
      target.append(createMetricCard("暗区占比", "--"));
      target.append(createMetricCard("雾霾特征", "--"));
      return;
    }

    const indicators = vision.indicators;
    const cards = [
      ["蓝天占比", `${indicators.blue_sky_ratio}%`],
      ["灰云占比", `${indicators.gray_cloud_ratio}%`],
      ["明亮云层", `${indicators.bright_cloud_ratio}%`],
      ["暗区占比", `${indicators.dark_region_ratio}%`],
      ["雾霾特征", `${indicators.haze_ratio}%`],
      ["图像反差", `${indicators.contrast}`],
    ];

    cards.forEach(([label, value]) => {
      target.append(createMetricCard(label, value));
    });
  });
}

function setVisionStatus(label, className, hint) {
  fields.visionPill.className = `status-pill ${className}`;
  fields.visionPill.textContent = label;
  if (hint) {
    fields.visionHint.textContent = hint;
  }
}

function renderVisionResult(vision) {
  state.latestVision = vision;

  if (!vision) {
    fields.visionHeadline.textContent = "尚未进行视觉识别";
    fields.visionSummary.textContent = "等待上传图片后开始识别。";
    fields.visionStatusText.textContent = state.visionAvailable ? "等待识别" : "视觉不可用";
    renderVisionMetrics(null);
    setVisionStatus(
      state.visionAvailable ? "等待图片" : "视觉不可用",
      state.visionAvailable ? "idle" : "blocked",
      state.visionAvailable
        ? "已启用 YOLOv5 天气分类模型，可识别多云、雾天、雨天、日出/霞光和龙卷风。"
        : state.visionError || "天气分类模型不可用，请检查模型文件和推理依赖。"
    );
    return;
  }

  fields.visionHeadline.textContent = `${vision.condition} / 置信度 ${vision.confidence}%`;
  fields.visionSummary.textContent = vision.summary;
  fields.visionStatusText.textContent = `${vision.condition} / ${vision.confidence}%`;
  renderVisionMetrics(vision);
  setVisionStatus("视觉已识别", "online", "图像分析完成，结果已融合到当前天气预警判断中。");
}

function renderAnalysis(data) {
  if (!data?.metrics || !data?.summary) {
    return;
  }

  setFormValues(data.metrics);

  const severity = summarySeverity(data.summary.risk_score);
  const source = sourceLabel(data.source);
  const timestamp = data.metrics.timestamp || "--";
  const deviceId = data.metrics.device_id || "--";

  fields.riskScore.textContent = data.summary.risk_score;
  fields.confidence.textContent = `${data.summary.confidence}%`;
  fields.comfortIndex.textContent = data.summary.comfort_index;
  fields.conditionTitle.textContent = data.summary.primary_condition;
  fields.summaryText.textContent = data.summary.narrative;
  fields.riskPill.className = `risk-pill ${severity}`;
  fields.riskPill.textContent = `${data.summary.risk_level} / ${severityLabel(severity)}`;
  fields.sourceText.textContent = source;
  fields.receivedAt.textContent = timestamp;
  fields.deviceId.textContent = deviceId;
  fields.serialSourceTextMirror.textContent = source;
  fields.serialReceivedMirror.textContent = timestamp;
  fields.serialDeviceMirror.textContent = deviceId;
  fields.dataModeText.textContent = state.offlineMode ? "离线演示" : source;

  if (state.offlineMode) {
    fields.summaryText.textContent += " 当前为离线演示模式。";
  }

  renderAlertList(data.alerts);
  renderTimeline(data.timeline);
  renderRecommendations(data.recommendations);
  renderMetrics(data.metrics);
  renderHomeAlertPreview(data.alerts);
  renderHomeTimelinePreview(data.timeline);
  renderHomeMetricPreview(data.metrics);
}

function renderSerialStatus(status) {
  state.latestSerialStatus = status;

  let label = "未连接";
  let pillClass = "idle";

  if (!status.available) {
    label = "缺少 pyserial";
    pillClass = "blocked";
  } else if (status.connected) {
    label = "串口已连接";
    pillClass = "online";
  }

  fields.serialPill.className = `status-pill ${pillClass}`;
  fields.serialPill.textContent = label;
  fields.serialStatusText.textContent = label;

  if (!status.available) {
    fields.serialHint.textContent = "当前未安装 pyserial，请先执行 pip install pyserial 后再接收 COM 串口数据。";
  } else if (status.last_error) {
    fields.serialHint.textContent = status.last_error;
  } else if (status.connected) {
    fields.serialHint.textContent = "设备连接成功，系统会自动读取串口上报数据。";
  } else {
    fields.serialHint.textContent = "设备每次上报一行 JSON 或 key=value 数据即可，系统会自动接收并进行 AI 分析。";
  }

  if (status.port) {
    fields.serialPort.value = status.port;
  }
  if (status.baudrate) {
    fields.baudrate.value = status.baudrate;
  }
}

function populateCityOptions(cities) {
  fields.citySelect.innerHTML = "";
  cities.forEach((city) => {
    const option = document.createElement("option");
    option.value = city;
    option.textContent = city;
    fields.citySelect.append(option);
  });
  fields.citySelect.value = state.currentCity;
}

async function loadCities() {
  if (state.offlineMode) {
    state.cities = Object.keys(fallbackAnalyses);
    populateCityOptions(state.cities);
    return;
  }

  const data = await fetchJson("/api/cities");
  state.cities = data.cities;
  if (!state.cities.includes(state.currentCity) && state.cities.length > 0) {
    state.currentCity = state.cities[0];
  }
  populateCityOptions(state.cities);
}

async function loadCity(city) {
  state.currentCity = city;

  if (state.offlineMode) {
    const analysis = fallbackAnalyses[city] || fallbackAnalyses.北京;
    fields.citySelect.value = city;
    renderAnalysis(analysis);
    return;
  }

  const data = await fetchJson(`/api/weather?city=${encodeURIComponent(city)}`);
  fields.citySelect.value = city;
  renderAnalysis(data);
}

async function loadLatestSerialAnalysis() {
  if (state.offlineMode) {
    return;
  }

  const latest = await fetchJson("/api/latest");
  if (latest.has_data) {
    renderAnalysis(latest.analysis);
  }
}

async function loadVisionAvailability() {
  if (state.offlineMode) {
    state.visionAvailable = false;
    fields.visionAnalyzeButton.disabled = true;
    renderVisionResult(null);
    return;
  }

  const status = await fetchJson("/api/vision/status");
  state.visionAvailable = Boolean(status.available);
  state.visionError = status.error || "";
  fields.visionAnalyzeButton.disabled = !state.visionAvailable;
  renderVisionResult(null);
}

function numberFieldValue(field, fallback = 0) {
  const value = Number(field.value);
  return Number.isFinite(value) ? value : fallback;
}

function getFormPayload() {
  return {
    city: fields.cityName.value.trim() || "自定义站点",
    device_id: fields.deviceName.value.trim() || "manual-input",
    temperature: numberFieldValue(fields.temperature),
    humidity: numberFieldValue(fields.humidity),
    wind_speed: numberFieldValue(fields.windSpeed),
    rainfall: numberFieldValue(fields.rainfall),
    pressure: numberFieldValue(fields.pressure),
    visibility: numberFieldValue(fields.visibility),
    aqi: numberFieldValue(fields.aqi),
    lightning_risk: numberFieldValue(fields.lightning),
    cloud_cover: numberFieldValue(fields.cloudCover),
  };
}

async function analyzeCustomInput(event) {
  event.preventDefault();
  const payload = getFormPayload();

  if (state.offlineMode) {
    const demo = {
      ...fallbackAnalyses.广州,
      city: payload.city,
      source: "manual",
      metrics: {
        ...fallbackAnalyses.广州.metrics,
        ...payload,
        timestamp: new Date().toLocaleString("zh-CN", { hour12: false }),
      },
      summary: {
        ...fallbackAnalyses.广州.summary,
        narrative: `${payload.city} 当前使用离线演示模式完成本地 AI 分析，接入后端接口后可获得实时计算结果。`,
      },
    };
    renderAnalysis(demo);
    switchView("alertView");
    return;
  }

  const data = await fetchJson("/api/analyze", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  renderAnalysis(data);
  switchView("alertView");
}

async function refreshSerialStatus() {
  if (state.offlineMode) {
    return;
  }

  const status = await fetchJson("/api/serial/status");
  renderSerialStatus(status);
}

async function connectSerial() {
  const payload = {
    port: fields.serialPort.value.trim(),
    baudrate: numberFieldValue(fields.baudrate, 9600),
  };

  const status = await fetchJson("/api/serial/connect", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

  renderSerialStatus(status);
  await loadLatestSerialAnalysis();
}

async function disconnectSerial() {
  const status = await fetchJson("/api/serial/disconnect", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: "{}",
  });
  renderSerialStatus(status);
}

function readSelectedImage(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.onerror = () => reject(new Error("图片读取失败"));
    reader.readAsDataURL(file);
  });
}

async function handleImageSelected(event) {
  const file = event.target.files?.[0];
  if (!file) {
    return;
  }

  state.selectedImageData = await readSelectedImage(file);
  fields.visionPreview.innerHTML = `<img src="${state.selectedImageData}" alt="天气现场图片预览" />`;
  fields.visionPreview.classList.remove("empty");
  setVisionStatus("图片待识别", "medium", "图片已加载，点击“识别图片并融合分析”开始处理。");
}

function clearVisionImage() {
  state.selectedImageData = "";
  fields.visionImage.value = "";
  fields.visionPreview.textContent = "尚未选择图片";
  fields.visionPreview.classList.add("empty");
  renderVisionResult(null);
}

async function analyzeVisionImage() {
  if (!state.selectedImageData) {
    setVisionStatus("等待图片", "idle", "请先上传一张图片再进行视觉识别。");
    return;
  }

  if (!state.visionAvailable) {
    throw new Error("当前环境未启用视觉识别功能");
  }

  if (state.offlineMode) {
    throw new Error("离线演示模式下无法执行后端视觉识别");
  }

  setVisionStatus("识别中", "medium", "正在提取云量、能见度和强对流视觉特征。");

  const payload = {
    image_data: state.selectedImageData,
    metrics: getFormPayload(),
  };

  const result = await fetchJson("/api/vision/analyze", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

  if (!result.ok) {
    throw new Error(result.error || "视觉识别失败");
  }

  renderVisionResult(result.vision);
  renderAnalysis(result.analysis);
}

function startSerialPolling() {
  stopSerialPolling();
  state.serialTimer = window.setInterval(async () => {
    if (fields.autoRefresh.value !== "on") {
      return;
    }

    try {
      await refreshSerialStatus();
      if (state.latestSerialStatus?.has_data) {
        await loadLatestSerialAnalysis();
      }
    } catch (error) {
      showError(error);
    }
  }, 3000);
}

function stopSerialPolling() {
  if (state.serialTimer) {
    window.clearInterval(state.serialTimer);
    state.serialTimer = null;
  }
}

function showError(error) {
  const message = error instanceof Error ? error.message : String(error);
  fields.summaryText.textContent = `系统请求失败：${message}`;
  fields.visionHint.textContent = message;
  fields.serialHint.textContent = message;
}

async function bootstrap() {
  switchView("homeView");
  renderHomeAlertPreview([]);
  renderHomeTimelinePreview([
    { label: "0-2小时", summary: "等待分析结果", risk: 0 },
    { label: "2-6小时", summary: "等待分析结果", risk: 0 },
    { label: "6-12小时", summary: "等待分析结果", risk: 0 },
  ]);
  renderVisionResult(null);

  try {
    setOfflineMode(false);
    await loadCities();
    await refreshSerialStatus();
    await loadVisionAvailability();
    await loadLatestSerialAnalysis();

    if (!state.latestSerialStatus?.has_data) {
      await loadCity(state.currentCity);
    }
  } catch (error) {
    setOfflineMode(true);
    state.currentCity = "北京";
    await loadCities();
    await loadVisionAvailability();
    await loadCity(state.currentCity);
  }

  startSerialPolling();
  updateAdaptiveScale();
}

fields.launcherButtons.forEach((button) => {
  button.addEventListener("click", () => {
    switchView(button.dataset.openView);
  });
});

fields.backButtons.forEach((button) => {
  button.addEventListener("click", () => {
    switchView("homeView");
  });
});

fields.citySelect.addEventListener("change", (event) => {
  loadCity(event.target.value).catch(showError);
});

fields.form.addEventListener("submit", (event) => {
  analyzeCustomInput(event).catch(showError);
});

fields.refreshButton.addEventListener("click", () => {
  if (state.latestSerialStatus?.has_data && !state.offlineMode) {
    loadLatestSerialAnalysis().catch(showError);
    return;
  }
  loadCity(fields.citySelect.value).catch(showError);
});

fields.connectButton.addEventListener("click", () => {
  connectSerial().catch(showError);
});

fields.disconnectButton.addEventListener("click", () => {
  disconnectSerial().catch(showError);
});

fields.autoRefresh.addEventListener("change", () => {
  if (fields.autoRefresh.value === "on") {
    startSerialPolling();
  } else {
    stopSerialPolling();
  }
});

fields.visionImage.addEventListener("change", (event) => {
  handleImageSelected(event).catch(showError);
});

fields.visionAnalyzeButton.addEventListener("click", () => {
  analyzeVisionImage().catch(showError);
});

fields.visionClearButton.addEventListener("click", () => {
  clearVisionImage();
});

fields.visionToAlertButton.addEventListener("click", () => {
  switchView("alertView");
});

window.addEventListener("resize", updateAdaptiveScale);
window.visualViewport?.addEventListener("resize", updateAdaptiveScale);

setupTokenPanel();
bootstrap().catch(showError);
