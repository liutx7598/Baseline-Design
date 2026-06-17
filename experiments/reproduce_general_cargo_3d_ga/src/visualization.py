from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from PIL import Image, ImageDraw

from .data_builder import normalize_hold_config, paper_ports


COLORS = ["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd", "#8c564b", "#e377c2", "#17becf"]


def _box_edges(box: dict) -> list[list[list[float]]]:
    x, y, z = float(box["x"]), float(box["y"]), float(box["z"])
    l, w, h = float(box["length"]), float(box["width"]), float(box["height"])
    pts = {
        "000": [x, y, z],
        "100": [x + l, y, z],
        "010": [x, y + w, z],
        "110": [x + l, y + w, z],
        "001": [x, y, z + h],
        "101": [x + l, y, z + h],
        "011": [x, y + w, z + h],
        "111": [x + l, y + w, z + h],
    }
    return [
        [pts["000"], pts["100"]],
        [pts["000"], pts["010"]],
        [pts["100"], pts["110"]],
        [pts["010"], pts["110"]],
        [pts["001"], pts["101"]],
        [pts["001"], pts["011"]],
        [pts["101"], pts["111"]],
        [pts["011"], pts["111"]],
        [pts["000"], pts["001"]],
        [pts["100"], pts["101"]],
        [pts["010"], pts["011"]],
        [pts["110"], pts["111"]],
    ]


def write_layout_3d_html(layout: pd.DataFrame, hold_config: dict, path: Path, ports: list[str] | None = None) -> None:
    ports = ports or paper_ports()
    hold = normalize_hold_config(hold_config)
    loaded = layout[layout["loaded"].astype(bool)]
    traces = []
    hold_box = {"x": 0, "y": 0, "z": 0, "length": hold["length"], "width": hold["width"], "height": hold["height"]}
    for edge in _box_edges(hold_box):
        traces.append({"type": "scatter3d", "mode": "lines", "x": [edge[0][0], edge[1][0]], "y": [edge[0][1], edge[1][1]], "z": [edge[0][2], edge[1][2]], "line": {"color": "#444", "width": 2}, "showlegend": False, "hoverinfo": "skip"})
    port_colors = {port: COLORS[index % len(COLORS)] for index, port in enumerate(ports)}
    for _, row in loaded.iterrows():
        color = port_colors.get(row["discharge_port"], "#666666")
        text = f"{row['cargo_id']}<br>type={row['cargo_type_id']}<br>port={row['discharge_port']}<br>size={row['length']}x{row['width']}x{row['height']}<br>weight={row['weight']}<br>xyz=({row['x']},{row['y']},{row['z']})"
        for edge in _box_edges(row.to_dict()):
            traces.append({"type": "scatter3d", "mode": "lines", "x": [edge[0][0], edge[1][0]], "y": [edge[0][1], edge[1][1]], "z": [edge[0][2], edge[1][2]], "line": {"color": color, "width": 4}, "name": str(row["discharge_port"]), "text": text, "hoverinfo": "text", "showlegend": False})
    html = f"""<!doctype html>
<html>
<head><meta charset="utf-8"><title>P1-C012 3D layout</title><script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script></head>
<body><div id="chart" style="width:100%;height:92vh"></div>
<script>
const traces = {json.dumps(traces)};
Plotly.newPlot('chart', traces, {{scene: {{xaxis: {{title:'x'}}, yaxis: {{title:'y'}}, zaxis: {{title:'z'}}}}, margin: {{l:0,r:0,t:20,b:0}}}});
</script></body></html>"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html, encoding="utf-8")


def write_layout_png(layout: pd.DataFrame, hold_config: dict, path: Path) -> None:
    hold = normalize_hold_config(hold_config)
    scale_x = 900 / hold["length"]
    scale_y = 520 / hold["width"]
    image = Image.new("RGB", (1000, 640), "white")
    draw = ImageDraw.Draw(image)
    draw.rectangle([50, 50, 950, 570], outline="black", width=2)
    loaded = layout[layout["loaded"].astype(bool)]
    ports = sorted(loaded["discharge_port"].unique()) if not loaded.empty else []
    colors = {port: COLORS[index % len(COLORS)] for index, port in enumerate(ports)}
    for _, row in loaded.iterrows():
        x0 = 50 + float(row["x"]) * scale_x
        y0 = 50 + float(row["y"]) * scale_y
        x1 = 50 + (float(row["x"]) + float(row["length"])) * scale_x
        y1 = 50 + (float(row["y"]) + float(row["width"])) * scale_y
        draw.rectangle([x0, y0, x1, y1], outline=colors.get(row["discharge_port"], "#777777"), width=2)
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path)


def write_volume_vs_reloading(results: pd.DataFrame, path: Path) -> None:
    image = Image.new("RGB", (900, 620), "white")
    draw = ImageDraw.Draw(image)
    draw.line([80, 540, 840, 540], fill="black", width=2)
    draw.line([80, 540, 80, 60], fill="black", width=2)
    if not results.empty:
        min_x = float(results["loaded_volume"].min())
        max_x = float(results["loaded_volume"].max())
        min_y = float(results["total_reloading"].min())
        max_y = float(results["total_reloading"].max())
        span_x = max(max_x - min_x, 1)
        span_y = max(max_y - min_y, 1)
        for _, row in results.iterrows():
            x = 80 + (float(row["loaded_volume"]) - min_x) / span_x * 740
            y = 540 - (float(row["total_reloading"]) - min_y) / span_y * 460
            color = "#d62728" if row.get("mode") == "VolumeOnly-GA" else "#1f77b4"
            draw.ellipse([x - 5, y - 5, x + 5, y + 5], fill=color)
    draw.text((300, 575), "loaded_volume", fill="black")
    draw.text((10, 40), "total_reloading", fill="black")
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path)


def write_port_reloading_bar(port_reloading: pd.DataFrame, path: Path) -> None:
    image = Image.new("RGB", (900, 620), "white")
    draw = ImageDraw.Draw(image)
    draw.line([70, 540, 850, 540], fill="black", width=2)
    draw.line([70, 540, 70, 60], fill="black", width=2)
    max_value = max(1, int(max(port_reloading["unloading_quantity"].max(), port_reloading["reloading_quantity"].max())))
    width = 700 / max(1, len(port_reloading))
    for index, row in port_reloading.iterrows():
        base_x = 90 + index * width
        unload_h = float(row["unloading_quantity"]) / max_value * 430
        reload_h = float(row["reloading_quantity"]) / max_value * 430
        draw.rectangle([base_x, 540 - unload_h, base_x + 18, 540], fill="#1f77b4")
        draw.rectangle([base_x + 22, 540 - reload_h, base_x + 40, 540], fill="#ff7f0e")
        draw.text((base_x - 4, 548), str(row["port"]), fill="black")
    draw.text((280, 25), "blue=unloading quantity, orange=reloading quantity", fill="black")
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path)


def write_all_figures(layout: pd.DataFrame, hold_config: dict, port_reloading: pd.DataFrame, simulation_results: pd.DataFrame, figures_dir: Path) -> None:
    write_layout_3d_html(layout, hold_config, figures_dir / "layout_3d.html")
    write_layout_png(layout, hold_config, figures_dir / "layout_3d.png")
    write_volume_vs_reloading(simulation_results, figures_dir / "volume_vs_reloading.png")
    write_port_reloading_bar(port_reloading, figures_dir / "port_reloading_bar.png")

