import "./style.css";
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import {
  Activity,
  BarChart3,
  Box,
  Boxes,
  Compass,
  Download,
  Filter,
  Gauge,
  Layers,
  List,
  MapPin,
  Maximize2,
  RotateCcw,
  Search,
  Ship,
  SlidersHorizontal,
  Weight,
  createIcons
} from "lucide";
import {
  CUSTOM_SCENARIO_ID,
  DEFAULT_CUSTOM_CONFIG,
  HOLD,
  SCENARIOS,
  buildCustomScenario,
  loadScenario,
  normalizeCustomConfig,
  portPalette
} from "./data.js";

const SCALE = 100;
const TYPE_COLORS = {
  "1": "#4f7fb7",
  "2": "#d38237",
  "3": "#2f7c68",
  "4": "#8a5ea7",
  "5": "#b9515e"
};

const state = {
  scenarioId: SCENARIOS[0].id,
  scenario: null,
  customConfig: cloneConfig(DEFAULT_CUSTOM_CONFIG),
  portFilter: "all",
  typeFilter: "all",
  query: "",
  colorMode: "port",
  selectedId: null,
  autoRotate: false
};

let renderer;
let scene;
let camera;
let controls;
let cargoGroup;
let holdGroup;
let raycaster;
let pointer;
let animationFrame;

function init() {
  document.querySelector("#app").innerHTML = renderShell();
  renderIcons();
  bindUi();
  initScene();
  setScenario(state.scenarioId);
}

function renderShell() {
  return `
    <aside class="control-panel">
      <header class="app-header">
        <div class="app-kicker"><i data-lucide="activity"></i> P1-C012 Reproduction</div>
        <h1>件杂货船单舱三维配载</h1>
        <select id="scenarioSelect" aria-label="场景">
          ${SCENARIOS.map((scenario) => `<option value="${scenario.id}">${scenario.name}</option>`).join("")}
        </select>
      </header>

      <div class="panel-scroll">
        <section class="panel-section">
          <div class="section-heading"><i data-lucide="gauge"></i><span>方案指标</span></div>
          <div class="metric-grid" id="metricGrid"></div>
        </section>

        <section class="panel-section custom-builder" id="customBuilder" hidden></section>

        <section class="panel-section">
          <div class="section-heading"><i data-lucide="filter"></i><span>筛选</span></div>
          <div class="search-field">
            <i data-lucide="search"></i>
            <input id="cargoSearch" type="search" placeholder="货件编号 / 港口" autocomplete="off">
          </div>
          <div class="field-row">
            <label for="typeFilter">货物类型</label>
            <select id="typeFilter">
              <option value="all">全部类型</option>
            </select>
          </div>
          <div class="port-filter" id="portFilter"></div>
        </section>

        <section class="panel-section">
          <div class="section-heading"><i data-lucide="bar-chart-3"></i><span>卸货港倒载</span></div>
          <div class="port-table" id="portTable"></div>
        </section>

        <section class="panel-section">
          <div class="section-heading"><i data-lucide="list"></i><span>货件清单</span></div>
          <div class="cargo-list" id="cargoList"></div>
        </section>
      </div>
    </aside>

    <main class="viewer">
      <div class="viewer-bar">
        <div class="viewer-title">
          <strong id="viewerTitle">正在加载</strong>
          <span id="viewerSubtitle"></span>
        </div>
        <div class="viewer-actions">
          <button class="icon-button active" id="colorPortBtn" type="button" title="按卸货港着色" aria-label="按卸货港着色"><i data-lucide="map-pin"></i></button>
          <button class="icon-button" id="colorTypeBtn" type="button" title="按货物类型着色" aria-label="按货物类型着色"><i data-lucide="layers"></i></button>
          <button class="icon-button" id="viewIsoBtn" type="button" title="等轴视角" aria-label="等轴视角"><i data-lucide="box"></i></button>
          <button class="icon-button" id="viewTopBtn" type="button" title="俯视视角" aria-label="俯视视角"><i data-lucide="maximize-2"></i></button>
          <button class="icon-button" id="rotateBtn" type="button" title="自动旋转" aria-label="自动旋转"><i data-lucide="compass"></i></button>
          <button class="icon-button" id="resetBtn" type="button" title="重置视角" aria-label="重置视角"><i data-lucide="rotate-ccw"></i></button>
          <button class="icon-button" id="exportBtn" type="button" title="导出当前场景" aria-label="导出当前场景"><i data-lucide="download"></i></button>
        </div>
      </div>

      <section class="scene-stage">
        <canvas id="sceneCanvas"></canvas>
        <div class="legend" id="legend"></div>
        <div class="selection" id="selectionPanel"></div>
        <div class="loading" id="loadingState">加载结果中</div>
      </section>

      <footer class="status-bar">
        <span id="statusLeft">单舱 2600 x 1400 x 800</span>
        <span id="statusRight">Three.js WebGL</span>
      </footer>
    </main>
  `;
}

function renderIcons() {
  createIcons({
    icons: {
      Activity,
      BarChart3,
      Box,
      Boxes,
      Compass,
      Download,
      Filter,
      Gauge,
      Layers,
      List,
      MapPin,
      Maximize2,
      RotateCcw,
      Search,
      Ship,
      SlidersHorizontal,
      Weight
    }
  });
}

function bindUi() {
  document.querySelector("#scenarioSelect").addEventListener("change", (event) => setScenario(event.target.value));
  document.querySelector("#cargoSearch").addEventListener("input", (event) => {
    state.query = event.target.value.trim().toLowerCase();
    renderCargoList();
    drawCargo();
  });
  document.querySelector("#typeFilter").addEventListener("change", (event) => {
    state.typeFilter = event.target.value;
    renderCargoList();
    drawCargo();
  });
  document.querySelector("#colorPortBtn").addEventListener("click", () => setColorMode("port"));
  document.querySelector("#colorTypeBtn").addEventListener("click", () => setColorMode("type"));
  document.querySelector("#viewIsoBtn").addEventListener("click", setIsoView);
  document.querySelector("#viewTopBtn").addEventListener("click", setTopView);
  document.querySelector("#resetBtn").addEventListener("click", setIsoView);
  document.querySelector("#rotateBtn").addEventListener("click", toggleRotate);
  document.querySelector("#exportBtn").addEventListener("click", exportScenario);
}

function initScene() {
  const canvas = document.querySelector("#sceneCanvas");
  renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: false, preserveDrawingBuffer: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.setClearColor(0xf0f4f3, 1);

  scene = new THREE.Scene();
  scene.background = new THREE.Color(0xf0f4f3);
  scene.fog = new THREE.Fog(0xf0f4f3, 48, 90);

  camera = new THREE.PerspectiveCamera(45, 1, 0.1, 120);
  camera.position.set(35, 24, 25);

  controls = new OrbitControls(camera, canvas);
  controls.enableDamping = true;
  controls.target.set((HOLD.length / SCALE) / 2, 2.4, (HOLD.width / SCALE) / 2);

  scene.add(new THREE.HemisphereLight(0xffffff, 0x9aa6a2, 1.85));
  const keyLight = new THREE.DirectionalLight(0xffffff, 2.2);
  keyLight.position.set(22, 34, 18);
  scene.add(keyLight);
  const rimLight = new THREE.DirectionalLight(0xc7e7ff, 0.8);
  rimLight.position.set(-16, 16, -12);
  scene.add(rimLight);

  holdGroup = new THREE.Group();
  cargoGroup = new THREE.Group();
  scene.add(holdGroup, cargoGroup);

  raycaster = new THREE.Raycaster();
  pointer = new THREE.Vector2();
  canvas.addEventListener("pointerdown", selectFromPointer);
  window.addEventListener("resize", resizeScene);
  resizeScene();
  animate();
}

async function setScenario(id) {
  state.scenarioId = id;
  state.selectedId = null;
  state.portFilter = "all";
  state.typeFilter = "all";
  state.query = "";
  document.querySelector("#cargoSearch").value = "";
  document.querySelector("#loadingState").classList.add("visible");
  try {
    state.scenario = await loadScenario(id, state.customConfig);
    document.querySelector("#scenarioSelect").value = id;
    renderScenario();
    setIsoView();
  } catch (error) {
    document.querySelector("#loadingState").textContent = error.message;
    throw error;
  } finally {
    document.querySelector("#loadingState").classList.remove("visible");
  }
}

function renderScenario() {
  renderHold();
  renderMetrics();
  renderCustomBuilder();
  renderFilters();
  renderPortTable();
  renderCargoList();
  renderLegend();
  renderSelection();
  drawCargo();
  document.querySelector("#viewerTitle").textContent = state.scenario.name;
  document.querySelector("#viewerSubtitle").textContent = state.scenario.description;
  document.querySelector("#statusLeft").textContent = `已装 ${state.scenario.metrics.loaded_count}/${state.scenario.metrics.total_count} 件 · 体积利用率 ${percent(state.scenario.metrics.volume_utilization)}`;
  document.querySelector("#statusRight").textContent = `载重 ${formatNumber(state.scenario.metrics.loaded_weight)} / ${formatNumber(state.scenario.metrics.max_load)}`;
}

function renderCustomBuilder() {
  const node = document.querySelector("#customBuilder");
  if (state.scenarioId !== CUSTOM_SCENARIO_ID) {
    node.hidden = true;
    node.innerHTML = "";
    return;
  }

  node.hidden = false;
  const config = normalizeCustomConfig(state.customConfig);
  state.customConfig = cloneConfig(config);
  node.innerHTML = `
    <div class="section-heading"><i data-lucide="sliders-horizontal"></i><span>自定义舱位与三类货物</span></div>
    <p class="builder-note">货物类型固定为三种；可改每种货物数量、尺寸、重量和卸货港，再生成新的 3D 配载。</p>
    <div class="subsection-title">舱位尺寸</div>
    <div class="hold-grid">
      ${numberInput("hold.length", "长", config.hold.length, 50, 300, 6000)}
      ${numberInput("hold.width", "宽", config.hold.width, 50, 200, 4000)}
      ${numberInput("hold.height", "高", config.hold.height, 50, 100, 3000)}
      ${numberInput("hold.maxLoad", "载重上限", config.hold.maxLoad, 1000, 1000, 10000000)}
    </div>
    <div class="subsection-title">货物类型</div>
    <div class="cargo-type-editor">
      ${config.cargoTypes.map((type, index) => cargoTypeForm(type, index)).join("")}
    </div>
    <div class="builder-actions">
      <button class="tool-button primary" id="applyCustomBtn" type="button">生成配载</button>
      <button class="tool-button" id="resetCustomBtn" type="button">恢复默认</button>
    </div>
  `;
  renderIcons();
  bindCustomBuilder();
}

function numberInput(path, label, value, step, min, max) {
  return `
    <label class="mini-field">
      <span>${label}</span>
      <input data-config-path="${path}" type="number" value="${value}" step="${step}" min="${min}" max="${max}">
    </label>
  `;
}

function cargoTypeForm(type, index) {
  const basePath = `cargoTypes.${index}`;
  return `
    <div class="cargo-type-form">
      <div class="cargo-type-head">
        <strong>类型 ${type.typeId}</strong>
        <label>
          <span>名称</span>
          <input data-config-path="${basePath}.name" type="text" value="${escapeHtml(type.name)}" maxlength="16">
        </label>
      </div>
      <div class="cargo-type-grid">
        ${numberInput(`${basePath}.quantity`, "数量", type.quantity, 1, 0, 80)}
        ${numberInput(`${basePath}.length`, "长", type.length, 50, 50, 3000)}
        ${numberInput(`${basePath}.width`, "宽", type.width, 50, 50, 3000)}
        ${numberInput(`${basePath}.height`, "高", type.height, 50, 50, 2000)}
        ${numberInput(`${basePath}.weight`, "重量", type.weight, 1000, 1, 500000)}
        <label class="mini-field">
          <span>卸货港</span>
          <select data-config-path="${basePath}.port">
            ${["P1", "P2", "P3"].map((port) => `<option value="${port}" ${type.port === port ? "selected" : ""}>${port}</option>`).join("")}
          </select>
        </label>
      </div>
    </div>
  `;
}

function bindCustomBuilder() {
  document.querySelectorAll("[data-config-path]").forEach((input) => {
    input.addEventListener("input", () => updateCustomConfig(input));
    input.addEventListener("change", () => updateCustomConfig(input));
  });
  document.querySelector("#applyCustomBtn").addEventListener("click", applyCustomConfig);
  document.querySelector("#resetCustomBtn").addEventListener("click", () => {
    state.customConfig = cloneConfig(DEFAULT_CUSTOM_CONFIG);
    applyCustomConfig();
  });
}

function updateCustomConfig(input) {
  const path = input.dataset.configPath.split(".");
  let target = state.customConfig;
  for (const segment of path.slice(0, -1)) {
    target = target[Number.isNaN(Number(segment)) ? segment : Number(segment)];
  }
  const key = path.at(-1);
  target[key] = input.type === "number" ? Number(input.value) : input.value;
}

function applyCustomConfig() {
  state.customConfig = normalizeCustomConfig(state.customConfig);
  state.scenario = buildCustomScenario(state.customConfig);
  state.selectedId = null;
  state.portFilter = "all";
  state.typeFilter = "all";
  state.query = "";
  document.querySelector("#cargoSearch").value = "";
  renderScenario();
  setIsoView();
}

function renderHold() {
  holdGroup.clear();
  const hold = currentHold();
  const length = hold.length / SCALE;
  const width = hold.width / SCALE;
  const height = hold.height / SCALE;

  const floor = new THREE.Mesh(
    new THREE.BoxGeometry(length, 0.08, width),
    new THREE.MeshStandardMaterial({ color: 0xb8c1bd, roughness: 0.72, metalness: 0.04 })
  );
  floor.position.set(length / 2, -0.04, width / 2);
  holdGroup.add(floor);

  const wallMaterial = new THREE.MeshStandardMaterial({
    color: 0xd9e1df,
    roughness: 0.66,
    transparent: true,
    opacity: 0.24
  });
  const thickness = 0.08;
  const walls = [
    [length, height, thickness, length / 2, height / 2, -thickness / 2],
    [length, height, thickness, length / 2, height / 2, width + thickness / 2],
    [thickness, height, width, -thickness / 2, height / 2, width / 2],
    [thickness, height, width, length + thickness / 2, height / 2, width / 2]
  ];
  walls.forEach(([xSize, ySize, zSize, x, y, z]) => {
    const wall = new THREE.Mesh(new THREE.BoxGeometry(xSize, ySize, zSize), wallMaterial);
    wall.position.set(x, y, z);
    holdGroup.add(wall);
  });

  const outline = new THREE.LineSegments(
    new THREE.EdgesGeometry(new THREE.BoxGeometry(length, height, width)),
    new THREE.LineBasicMaterial({ color: 0x34413d, transparent: true, opacity: 0.55 })
  );
  outline.position.set(length / 2, height / 2, width / 2);
  holdGroup.add(outline);

  const grid = new THREE.GridHelper(Math.max(length, width), 16, 0x8f9b98, 0xcad2d0);
  grid.position.set(length / 2, 0.015, width / 2);
  grid.scale.x = length / Math.max(length, width);
  grid.scale.z = width / Math.max(length, width);
  holdGroup.add(grid);
}

function renderMetrics() {
  const metrics = state.scenario.metrics;
  const cg = state.scenario.summary.centerOfGravity;
  document.querySelector("#metricGrid").innerHTML = [
    metric("舱容", percent(metrics.volume_utilization), "volume"),
    metric("载重", percent(metrics.weight_utilization), "weight"),
    metric("倒载", `${metrics.total_reloading}`, "reloading"),
    metric("装载件数", `${metrics.loaded_count}/${metrics.total_count}`, "count"),
    metric("适应度", Number(metrics.fitness).toFixed(2), "fitness"),
    metric("重心", `${short(cg.x)}, ${short(cg.y)}, ${short(cg.z)}`, "cg")
  ].join("");
}

function metric(label, value, key) {
  return `
    <div class="metric ${key}">
      <span>${label}</span>
      <strong>${value}</strong>
    </div>
  `;
}

function renderFilters() {
  const ports = getPorts();
  const types = getTypes();
  document.querySelector("#typeFilter").innerHTML = `
    <option value="all">全部类型</option>
    ${types.map((type) => `<option value="${type}">类型 ${type}</option>`).join("")}
  `;
  document.querySelector("#typeFilter").value = state.typeFilter;
  document.querySelector("#portFilter").innerHTML = `
    <button type="button" class="${state.portFilter === "all" ? "active" : ""}" data-port="all">全部港口</button>
    ${ports.map((port) => `<button type="button" class="${state.portFilter === port ? "active" : ""}" data-port="${port}">${port}</button>`).join("")}
  `;
  document.querySelectorAll("#portFilter button").forEach((button) => {
    button.addEventListener("click", () => {
      state.portFilter = button.dataset.port;
      state.selectedId = null;
      renderFilters();
      renderCargoList();
      renderSelection();
      drawCargo();
    });
  });
}

function renderPortTable() {
  const reloadingRows = state.scenario.reloading ?? [];
  if (reloadingRows.length === 0) {
    document.querySelector("#portTable").innerHTML = `<div class="empty-state">暂无港口数据</div>`;
    return;
  }
  const maxReloading = Math.max(1, ...reloadingRows.map((row) => Number(row.reloading_quantity) || 0));
  document.querySelector("#portTable").innerHTML = reloadingRows.map((row) => {
    const reloading = Number(row.reloading_quantity) || 0;
    const unloading = Number(row.unloading_quantity) || 0;
    const width = `${Math.max(3, (reloading / maxReloading) * 100)}%`;
    return `
      <button class="port-row" type="button" data-port="${row.port}">
        <span>${row.port}</span>
        <strong>${unloading} / ${reloading}</strong>
        <i style="width:${width}"></i>
      </button>
    `;
  }).join("");
  document.querySelectorAll(".port-row").forEach((row) => {
    row.addEventListener("click", () => {
      state.portFilter = row.dataset.port;
      renderFilters();
      renderCargoList();
      drawCargo();
    });
  });
}

function renderCargoList() {
  const cargo = filteredCargo();
  document.querySelector("#cargoList").innerHTML = cargo.map((item) => {
    const selected = state.selectedId === item.id ? "selected" : "";
    const rejected = !item.loaded ? "rejected" : "";
    return `
      <button class="cargo-row ${selected} ${rejected}" type="button" data-id="${item.id}">
        <span class="cargo-id">${item.id}${item.name ? ` ${item.name}` : ""}</span>
        <span class="cargo-meta">${item.port} · 类型 ${item.typeId} · ${formatNumber(item.weight)}</span>
        <span class="cargo-size">${formatNumber(item.length)} x ${formatNumber(item.width)} x ${formatNumber(item.height)}</span>
        <span class="cargo-status">${item.loaded ? "已装" : item.failureReason || "未装"}</span>
      </button>
    `;
  }).join("") || `<div class="empty-state">没有匹配货件</div>`;
  document.querySelectorAll(".cargo-row").forEach((row) => {
    row.addEventListener("click", () => {
      state.selectedId = row.dataset.id;
      renderCargoList();
      renderSelection();
      drawCargo();
    });
  });
}

function renderLegend() {
  const labels = state.colorMode === "port" ? getPorts() : getTypes().map((type) => `类型 ${type}`);
  document.querySelector("#legend").innerHTML = labels.map((label) => {
    const key = state.colorMode === "port" ? label : label.replace("类型 ", "");
    return `
      <span class="legend-item">
        <i style="background:${getColor(key)}"></i>
        ${label}
      </span>
    `;
  }).join("");
}

function renderSelection() {
  const hold = currentHold();
  const item = state.scenario?.loadedCargo.find((entry) => entry.id === state.selectedId);
  const rejected = state.scenario?.rejectedCargo.find((entry) => entry.id === state.selectedId);
  if (!item) {
    if (rejected) {
      document.querySelector("#selectionPanel").innerHTML = `
        <div class="selection-title"><i data-lucide="box"></i><span>${rejected.id}</span></div>
        <dl>
          <div><dt>名称</dt><dd>${rejected.name ?? "-"}</dd></div>
          <div><dt>状态</dt><dd>${rejected.failureReason || "未装入舱"}</dd></div>
          <div><dt>卸货港</dt><dd>${rejected.port}</dd></div>
          <div><dt>货物类型</dt><dd>${rejected.typeId}</dd></div>
          <div><dt>重量</dt><dd>${formatNumber(rejected.weight)}</dd></div>
          <div><dt>尺寸</dt><dd>${formatNumber(rejected.length)} x ${formatNumber(rejected.width)} x ${formatNumber(rejected.height)}</dd></div>
        </dl>
      `;
    } else {
      document.querySelector("#selectionPanel").innerHTML = `
        <div class="selection-title"><i data-lucide="boxes"></i><span>当前方案</span></div>
        <dl>
          <div><dt>舱室</dt><dd>${formatNumber(hold.length)} x ${formatNumber(hold.width)} x ${formatNumber(hold.height)}</dd></div>
          <div><dt>算法</dt><dd>${state.scenario?.metrics.mode ?? ""}</dd></div>
          <div><dt>种子</dt><dd>${state.scenario?.metrics.seed ?? ""}</dd></div>
        </dl>
      `;
    }
  } else {
    document.querySelector("#selectionPanel").innerHTML = `
      <div class="selection-title"><i data-lucide="box"></i><span>${item.id}</span></div>
      <dl>
        <div><dt>名称</dt><dd>${item.name ?? "-"}</dd></div>
        <div><dt>卸货港</dt><dd>${item.port}</dd></div>
        <div><dt>货物类型</dt><dd>${item.typeId}</dd></div>
        <div><dt>重量</dt><dd>${formatNumber(item.weight)}</dd></div>
        <div><dt>位置</dt><dd>${short(item.x)}, ${short(item.y)}, ${short(item.z)}</dd></div>
        <div><dt>尺寸</dt><dd>${formatNumber(item.length)} x ${formatNumber(item.width)} x ${formatNumber(item.height)}</dd></div>
      </dl>
    `;
  }
  renderIcons();
}

function drawCargo() {
  cargoGroup.clear();
  if (!state.scenario) return;
  const visibleIds = new Set(filteredCargo().map((item) => item.id));
  state.scenario.loadedCargo.forEach((item) => {
    const dim = {
      length: item.length / SCALE,
      width: item.width / SCALE,
      height: item.height / SCALE
    };
    const geometry = new THREE.BoxGeometry(dim.length, dim.height, dim.width);
    const selected = state.selectedId === item.id;
    const visible = visibleIds.has(item.id);
    const material = new THREE.MeshStandardMaterial({
      color: new THREE.Color(getColor(state.colorMode === "port" ? item.port : item.typeId)),
      roughness: 0.58,
      metalness: item.weight > 50000 ? 0.13 : 0.04,
      transparent: true,
      opacity: visible ? 0.96 : 0.12
    });
    const mesh = new THREE.Mesh(geometry, material);
    mesh.position.set(
      (item.x + item.length / 2) / SCALE,
      (item.z + item.height / 2) / SCALE,
      (item.y + item.width / 2) / SCALE
    );
    mesh.userData.id = item.id;
    mesh.userData.visible = visible;
    if (selected) mesh.scale.setScalar(1.035);
    cargoGroup.add(mesh);

    const edgeColor = selected ? 0x111111 : 0xffffff;
    const outline = new THREE.LineSegments(
      new THREE.EdgesGeometry(geometry),
      new THREE.LineBasicMaterial({ color: edgeColor, transparent: true, opacity: visible ? (selected ? 1 : 0.48) : 0.08 })
    );
    outline.position.copy(mesh.position);
    outline.scale.copy(mesh.scale);
    cargoGroup.add(outline);
  });
}

function filteredCargo() {
  if (!state.scenario) return [];
  return state.scenario.cargo.filter((item) => {
    const matchesPort = state.portFilter === "all" || item.port === state.portFilter;
    const matchesType = state.typeFilter === "all" || item.typeId === state.typeFilter;
    const text = `${item.id} ${item.name ?? ""} ${item.port} ${item.typeId}`.toLowerCase();
    return matchesPort && matchesType && (!state.query || text.includes(state.query));
  });
}

function selectFromPointer(event) {
  if (!state.scenario) return;
  const rect = renderer.domElement.getBoundingClientRect();
  pointer.x = ((event.clientX - rect.left) / rect.width) * 2 - 1;
  pointer.y = -((event.clientY - rect.top) / rect.height) * 2 + 1;
  raycaster.setFromCamera(pointer, camera);
  const hits = raycaster.intersectObjects(cargoGroup.children.filter((child) => child.isMesh && child.userData.visible), false);
  if (hits.length === 0) return;
  state.selectedId = hits[0].object.userData.id;
  renderCargoList();
  renderSelection();
  drawCargo();
}

function setColorMode(mode) {
  state.colorMode = mode;
  document.querySelector("#colorPortBtn").classList.toggle("active", mode === "port");
  document.querySelector("#colorTypeBtn").classList.toggle("active", mode === "type");
  renderLegend();
  drawCargo();
}

function toggleRotate() {
  state.autoRotate = !state.autoRotate;
  document.querySelector("#rotateBtn").classList.toggle("active", state.autoRotate);
  controls.autoRotate = state.autoRotate;
  controls.autoRotateSpeed = 0.55;
}

function setIsoView() {
  const hold = currentHold();
  const length = hold.length / SCALE;
  const width = hold.width / SCALE;
  const height = hold.height / SCALE;
  camera.position.set(length + 10, height + 14, width + 13);
  controls.target.set(length / 2, height / 3, width / 2);
  controls.update();
}

function setTopView() {
  const hold = currentHold();
  const length = hold.length / SCALE;
  const width = hold.width / SCALE;
  camera.position.set(length / 2, 34, width / 2 + 0.01);
  controls.target.set(length / 2, 0, width / 2);
  controls.update();
}

function resizeScene() {
  const canvas = document.querySelector("#sceneCanvas");
  const rect = canvas.parentElement.getBoundingClientRect();
  camera.aspect = rect.width / Math.max(rect.height, 1);
  camera.updateProjectionMatrix();
  renderer.setSize(rect.width, rect.height, false);
}

function animate() {
  animationFrame = requestAnimationFrame(animate);
  controls.update();
  renderer.render(scene, camera);
}

function exportScenario() {
  if (!state.scenario) return;
  const payload = {
    scenario: state.scenario.name,
    hold: state.scenario.hold,
    metrics: state.scenario.metrics,
    cargo: state.scenario.cargo,
    customConfig: state.scenario.custom ? state.customConfig : undefined
  };
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `${state.scenario.id}-stowage.json`;
  link.click();
  URL.revokeObjectURL(url);
}

function getPorts() {
  return [...new Set((state.scenario?.cargo ?? []).map((item) => item.port))].sort(portSort);
}

function getTypes() {
  return [...new Set((state.scenario?.cargo ?? []).map((item) => item.typeId))].sort((a, b) => Number(a) - Number(b));
}

function getColor(key) {
  if (state.colorMode === "type" || TYPE_COLORS[key]) return TYPE_COLORS[key] ?? "#6d7780";
  return portPalette(getPorts())[key] ?? "#6d7780";
}

function currentHold() {
  return state.scenario?.hold ?? HOLD;
}

function portSort(a, b) {
  const aNumber = Number(String(a).replace(/\D/g, ""));
  const bNumber = Number(String(b).replace(/\D/g, ""));
  if (Number.isFinite(aNumber) && Number.isFinite(bNumber) && aNumber !== bNumber) return aNumber - bNumber;
  return String(a).localeCompare(String(b));
}

function percent(value) {
  return `${(Number(value) * 100).toFixed(1)}%`;
}

function short(value) {
  return Number(value).toFixed(1);
}

function formatNumber(value) {
  return new Intl.NumberFormat("zh-CN", { maximumFractionDigits: 1 }).format(Number(value) || 0);
}

function cloneConfig(config) {
  return JSON.parse(JSON.stringify(config));
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

window.addEventListener("beforeunload", () => cancelAnimationFrame(animationFrame));
init();
