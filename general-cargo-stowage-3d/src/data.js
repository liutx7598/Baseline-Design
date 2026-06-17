export const HOLD = {
  length: 2600,
  width: 1400,
  height: 800,
  maxLoad: 1747200,
  volume: 2912000000
};

export const CUSTOM_SCENARIO_ID = "custom";

export const DEFAULT_CUSTOM_CONFIG = {
  hold: { ...HOLD },
  cargoTypes: [
    { typeId: "1", name: "袋装货", quantity: 12, length: 400, width: 300, height: 220, weight: 18000, port: "P1" },
    { typeId: "2", name: "箱装货", quantity: 10, length: 500, width: 350, height: 260, weight: 26000, port: "P2" },
    { typeId: "3", name: "设备件", quantity: 8, length: 800, width: 600, height: 400, weight: 90000, port: "P3" }
  ]
};

export const SCENARIOS = [
  {
    id: "paper",
    name: "P1-C012 论文算例",
    shortName: "八港口",
    description: "论文环境：单舱、三类常见件杂货、8 个卸货港。",
    dataPath: "/data/paper",
    hold: HOLD
  },
  {
    id: "three-port",
    name: "三次卸货适配算例",
    shortName: "三港口",
    description: "保持 P1-C012 舱室与货物参数，将卸货港映射为 P1/P2/P3。",
    dataPath: "/data/three-port",
    hold: HOLD
  },
  {
    id: CUSTOM_SCENARIO_ID,
    name: "自定义三类货物",
    shortName: "自定义",
    description: "可调整舱位长宽高，并限制为三种货物类型自由生成配载。",
    hold: DEFAULT_CUSTOM_CONFIG.hold,
    custom: true
  }
];

const numericPattern = /^-?(?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?$/i;

export function parseCsv(text) {
  const lines = text.trim().split(/\r?\n/).filter(Boolean);
  if (lines.length === 0) return [];
  const headers = splitCsvLine(lines[0]);
  return lines.slice(1).map((line) => {
    const values = splitCsvLine(line);
    return Object.fromEntries(headers.map((header, index) => {
      const raw = values[index] ?? "";
      if (raw === "") return [header, ""];
      if (/^(true|false)$/i.test(raw)) return [header, raw.toLowerCase() === "true"];
      if (numericPattern.test(raw)) return [header, Number(raw)];
      return [header, raw];
    }));
  });
}

export function splitCsvLine(line) {
  const values = [];
  let current = "";
  let quoted = false;
  for (let index = 0; index < line.length; index += 1) {
    const char = line[index];
    const next = line[index + 1];
    if (char === '"' && quoted && next === '"') {
      current += '"';
      index += 1;
      continue;
    }
    if (char === '"') {
      quoted = !quoted;
      continue;
    }
    if (char === "," && !quoted) {
      values.push(current);
      current = "";
      continue;
    }
    current += char;
  }
  values.push(current);
  return values;
}

export async function loadScenario(id, customConfig = DEFAULT_CUSTOM_CONFIG) {
  if (id === CUSTOM_SCENARIO_ID) return buildCustomScenario(customConfig);

  const meta = SCENARIOS.find((scenario) => scenario.id === id) ?? SCENARIOS[0];
  const [layoutText, metrics, reloadingText, simulationText] = await Promise.all([
    fetchText(`${meta.dataPath}/layout.csv`),
    fetchJson(`${meta.dataPath}/metrics.json`),
    fetchText(`${meta.dataPath}/port_reloading.csv`),
    fetchText(`${meta.dataPath}/simulation_results.csv`)
  ]);
  const cargo = parseCsv(layoutText).map(normalizeCargo);
  const loadedCargo = cargo.filter((item) => item.loaded);
  return {
    ...meta,
    metrics,
    cargo,
    loadedCargo,
    rejectedCargo: cargo.filter((item) => !item.loaded),
    reloading: parseCsv(reloadingText),
    simulation: parseCsv(simulationText),
    summary: summarizeCargo(loadedCargo, meta.hold)
  };
}

export function buildCustomScenario(config = DEFAULT_CUSTOM_CONFIG) {
  const normalized = normalizeCustomConfig(config);
  const cargo = expandCustomCargo(normalized.cargoTypes);
  const { loadedCargo, rejectedCargo } = packCustomCargo(cargo, normalized.hold);
  const summary = summarizeCargo(loadedCargo, normalized.hold);
  const reloading = estimateReloading(loadedCargo, normalized.cargoTypes);
  const totalReloading = reloading.reduce((sum, row) => sum + row.reloading_quantity, 0);
  const loadedWeight = summary.totalWeight;
  const holdVolume = normalized.hold.volume;
  const volumeUtilization = holdVolume > 0 ? summary.loadedVolume / holdVolume : 0;
  const weightUtilization = normalized.hold.maxLoad > 0 ? loadedWeight / normalized.hold.maxLoad : 0;

  return {
    id: CUSTOM_SCENARIO_ID,
    name: "自定义三类货物",
    shortName: "自定义",
    description: "由界面输入的舱位尺寸和三种货物数量即时生成。",
    custom: true,
    hold: normalized.hold,
    customConfig: normalized,
    cargo: [...loadedCargo, ...rejectedCargo],
    loadedCargo,
    rejectedCargo,
    reloading,
    simulation: [],
    summary,
    metrics: {
      loaded_count: loadedCargo.length,
      total_count: cargo.length,
      loaded_volume: summary.loadedVolume,
      hold_volume: holdVolume,
      volume_utilization: volumeUtilization,
      loaded_weight: loadedWeight,
      max_load: normalized.hold.maxLoad,
      weight_utilization: weightUtilization,
      total_reloading: totalReloading,
      fitness: volumeUtilization * 80 + weightUtilization * 15 - totalReloading * 0.15,
      seed: "UI",
      generation: "-",
      mode: "Custom-Shelf"
    }
  };
}

export function normalizeCustomConfig(config = DEFAULT_CUSTOM_CONFIG) {
  const holdSource = config.hold ?? {};
  const hold = {
    length: numberInRange(holdSource.length, HOLD.length, 300, 6000),
    width: numberInRange(holdSource.width, HOLD.width, 200, 4000),
    height: numberInRange(holdSource.height, HOLD.height, 100, 3000),
    maxLoad: numberInRange(holdSource.maxLoad, HOLD.maxLoad, 1000, 10000000)
  };
  hold.volume = hold.length * hold.width * hold.height;

  const defaults = DEFAULT_CUSTOM_CONFIG.cargoTypes;
  const cargoTypes = defaults.map((fallback, index) => {
    const source = config.cargoTypes?.[index] ?? {};
    return {
      typeId: String(index + 1),
      name: String(source.name || fallback.name).slice(0, 16),
      quantity: Math.round(numberInRange(source.quantity, fallback.quantity, 0, 80)),
      length: numberInRange(source.length, fallback.length, 50, 3000),
      width: numberInRange(source.width, fallback.width, 50, 3000),
      height: numberInRange(source.height, fallback.height, 50, 2000),
      weight: numberInRange(source.weight, fallback.weight, 1, 500000),
      port: ["P1", "P2", "P3"].includes(source.port) ? source.port : fallback.port
    };
  });

  return { hold, cargoTypes };
}

export function summarizeCargo(cargo, hold = null) {
  const empty = {
    count: 0,
    totalWeight: 0,
    loadedVolume: 0,
    portCounts: {},
    typeCounts: {},
    centerOfGravity: { x: 0, y: 0, z: 0 },
    utilization: 0
  };
  if (cargo.length === 0) return empty;

  const totals = cargo.reduce((acc, item) => {
    const volume = item.volume || item.length * item.width * item.height;
    const weight = Number(item.weight) || 0;
    acc.totalWeight += weight;
    acc.loadedVolume += volume;
    acc.weightedX += weight * (item.x + item.length / 2);
    acc.weightedY += weight * (item.y + item.width / 2);
    acc.weightedZ += weight * (item.z + item.height / 2);
    acc.portCounts[item.port] = (acc.portCounts[item.port] ?? 0) + 1;
    acc.typeCounts[item.typeId] = (acc.typeCounts[item.typeId] ?? 0) + 1;
    return acc;
  }, {
    totalWeight: 0,
    loadedVolume: 0,
    weightedX: 0,
    weightedY: 0,
    weightedZ: 0,
    portCounts: {},
    typeCounts: {}
  });

  if (totals.totalWeight <= 0) return { ...empty, count: cargo.length, loadedVolume: totals.loadedVolume };

  return {
    count: cargo.length,
    totalWeight: totals.totalWeight,
    loadedVolume: totals.loadedVolume,
    portCounts: totals.portCounts,
    typeCounts: totals.typeCounts,
    centerOfGravity: {
      x: totals.weightedX / totals.totalWeight,
      y: totals.weightedY / totals.totalWeight,
      z: totals.weightedZ / totals.totalWeight
    },
    utilization: hold ? totals.loadedVolume / hold.volume : 0
  };
}

export function normalizeCargo(row, index = 0) {
  const length = Number(row.length) || 0;
  const width = Number(row.width) || 0;
  const height = Number(row.height) || 0;
  return {
    id: row.cargo_id ?? row.id ?? `cargo-${index + 1}`,
    name: row.name ?? `货物 ${index + 1}`,
    typeId: String(row.cargo_type_id ?? row.typeId ?? ""),
    port: String(row.discharge_port ?? row.port ?? "Unknown"),
    loaded: Boolean(row.loaded),
    x: Number(row.x) || 0,
    y: Number(row.y) || 0,
    z: Number(row.z) || 0,
    length,
    width,
    height,
    weight: Number(row.weight) || 0,
    orientation: Number(row.orientation) || 0,
    volume: Number(row.volume) || length * width * height,
    failureReason: row.failure_reason || ""
  };
}

export function portPalette(ports) {
  const palette = [
    "#267365",
    "#3f6ea8",
    "#c5792e",
    "#7b5ca8",
    "#b84d5d",
    "#68843a",
    "#b56f93",
    "#5f7780"
  ];
  return Object.fromEntries(ports.map((port, index) => [port, palette[index % palette.length]]));
}

function expandCustomCargo(cargoTypes) {
  return cargoTypes.flatMap((type) => Array.from({ length: type.quantity }, (_, index) => ({
    id: `T${type.typeId}-${String(index + 1).padStart(2, "0")}`,
    name: type.name,
    typeId: type.typeId,
    port: type.port,
    loaded: false,
    x: 0,
    y: 0,
    z: 0,
    length: type.length,
    width: type.width,
    height: type.height,
    weight: type.weight,
    orientation: 0,
    volume: type.length * type.width * type.height,
    failureReason: ""
  })));
}

function packCustomCargo(cargo, hold) {
  const loadedCargo = [];
  const rejectedCargo = [];
  const sortedCargo = [...cargo].sort((a, b) => b.volume - a.volume || Number(a.typeId) - Number(b.typeId));
  let cursorX = 0;
  let cursorY = 0;
  let cursorZ = 0;
  let rowDepth = 0;
  let layerHeight = 0;
  let loadedWeight = 0;

  for (const item of sortedCargo) {
    if (loadedWeight + item.weight > hold.maxLoad) {
      rejectedCargo.push({ ...item, failureReason: "超过载重上限" });
      continue;
    }

    const variants = [
      { length: item.length, width: item.width, height: item.height, orientation: 0 },
      { length: item.width, width: item.length, height: item.height, orientation: 90 }
    ].filter((variant, index, list) => index === 0 || variant.length !== list[0].length || variant.width !== list[0].width);

    let placement = null;
    for (const variant of variants) {
      placement = tryPlaceAtCursor(variant, hold, cursorX, cursorY, cursorZ, rowDepth, layerHeight);
      if (placement) break;
    }

    if (!placement) {
      rejectedCargo.push({ ...item, failureReason: "舱位空间不足" });
      continue;
    }

    loadedCargo.push({
      ...item,
      loaded: true,
      x: placement.x,
      y: placement.y,
      z: placement.z,
      length: placement.length,
      width: placement.width,
      height: placement.height,
      orientation: placement.orientation,
      volume: placement.length * placement.width * placement.height
    });

    cursorX = placement.nextX;
    cursorY = placement.nextY;
    cursorZ = placement.nextZ;
    rowDepth = placement.nextRowDepth;
    layerHeight = placement.nextLayerHeight;
    loadedWeight += item.weight;
  }

  return { loadedCargo, rejectedCargo };
}

function tryPlaceAtCursor(item, hold, cursorX, cursorY, cursorZ, rowDepth, layerHeight) {
  if (item.length > hold.length || item.width > hold.width || item.height > hold.height) return null;

  let x = cursorX;
  let y = cursorY;
  let z = cursorZ;
  let nextRowDepth = rowDepth;
  let nextLayerHeight = layerHeight;

  if (x + item.length > hold.length) {
    x = 0;
    y += nextRowDepth;
    nextRowDepth = 0;
  }

  if (y + item.width > hold.width) {
    x = 0;
    y = 0;
    z += nextLayerHeight;
    nextRowDepth = 0;
    nextLayerHeight = 0;
  }

  if (z + item.height > hold.height) return null;

  return {
    ...item,
    x,
    y,
    z,
    nextX: x + item.length,
    nextY: y,
    nextZ: z,
    nextRowDepth: Math.max(nextRowDepth, item.width),
    nextLayerHeight: Math.max(nextLayerHeight, item.height)
  };
}

function estimateReloading(loadedCargo, cargoTypes) {
  const ports = ["P1", "P2", "P3"];
  const portOrder = Object.fromEntries(ports.map((port, index) => [port, index]));
  return ports.map((port) => {
    const targets = loadedCargo.filter((item) => item.port === port);
    let reloading = 0;
    for (const target of targets) {
      reloading += loadedCargo.filter((candidate) => (
        candidate.id !== target.id &&
        portOrder[candidate.port] > portOrder[target.port] &&
        candidate.x < target.x &&
        overlaps(candidate.y, candidate.y + candidate.width, target.y, target.y + target.width) &&
        overlaps(candidate.z, candidate.z + candidate.height, target.z, target.z + target.height)
      )).length;
    }
    const requested = cargoTypes.filter((type) => type.port === port).reduce((sum, type) => sum + type.quantity, 0);
    return {
      port,
      unloading_quantity: targets.length || requested,
      reloading_quantity: reloading
    };
  });
}

function overlaps(aStart, aEnd, bStart, bEnd) {
  return Math.max(aStart, bStart) < Math.min(aEnd, bEnd);
}

function numberInRange(value, fallback, min, max) {
  const numeric = Number(value);
  if (!Number.isFinite(numeric)) return fallback;
  return Math.min(max, Math.max(min, numeric));
}

async function fetchText(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`Cannot load ${url}: ${response.status}`);
  return response.text();
}

async function fetchJson(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`Cannot load ${url}: ${response.status}`);
  return response.json();
}
