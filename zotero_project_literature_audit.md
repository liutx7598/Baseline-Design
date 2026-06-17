# Zotero 项目文献核对报告

生成日期：2026-06-11

## 1. Zotero 连接状态

本轮已按 Zotero 插件流程检查并操作本地 Zotero Desktop/API。最新状态：

- Zotero Desktop 已安装并运行，路径为 `C:\Program Files\Zotero\zotero.exe`。
- 已启用本地 API：`local_api_enabled_pref: true`。
- `status --json` 显示 `api_running: true`，`api_status: 200`，Zotero version `9.0.5`，API version `3`，schema version `42`。
- 已将 `zotero_core_screened_import.bib` 导入当前 Zotero “我的文库”。导入命令曾返回 connector timeout，但随后 `inventory --json` 验证已出现 34 个文献条目。
- `zotero_export_core_screened.bib` / `references.zotero-only.bib` 为 Zotero 真实导出，均为 34 个 BibTeX 条目。
- 34 个 Zotero 条目覆盖全部 35 个 `candidate+screened` 本地 PDF ID；P1-C018/P1-C024 是同源重复综述，合并为一个 Zotero 条目。
- 13 篇 `screened+core` 本地 PDF ID 全部可在 Zotero 真实导出中检出。
- 每个导入条目有 1 个 child note；当前导入未把本地 PDF 文件作为 Zotero 附件挂载。

结论：Zotero Desktop/API 现在可连接，core/screened 文献的元数据条目已入库，并已完成 Zotero 真实 BibTeX 导出。本地 PDF 附件尚未挂载到 Zotero 条目。

## 2. 本地项目侧完成情况

- 本地 `candidate+screened` PDF：35 篇。
- 其中 `screened+core` PDF：13 篇。
- `references.bib` 已更新，包含 49 个 BibTeX 条目：34 个来自 Zotero 真实导出的 core/screened 条目，15 个为正文仍需要的背景补充文献。
- `references.bib` 中的本地 PDF ID 覆盖全部 35 个 `candidate+screened` 文件。
- `zotero_core_screened_import.bib` 为导入 Zotero 的候选文件，包含 34 个 BibTeX 条目，覆盖全部 35 个 `candidate+screened` 本地 PDF ID；P1-C018/P1-C024 为同源重复综述，合并为一个文献条目。
- `zotero_export_core_screened.bib` 和 `references.zotero-only.bib` 是 Zotero-only 导出文件，各包含 34 个条目。
- `references.project-side.bib` 是导入前项目侧参考文献备份。
- `件杂货算法发展史_综述论文.md` 已从数字引用改为 Zotero/Pandoc/BibTeX citation key。
- 综述正文当前使用 42 个 citation key，全部可在 `references.bib` 中解析。
- 最终 `references.bib` 中 34 个 Zotero 导出 key 全部保留，且正文引用 key 全部可解析。

## 3. 核心文献入库核对表

| 本地 ID | Zotero item key | Zotero BibTeX key | 主题定位 | Zotero 入库状态 |
|---|---|---|---|---|
| P1-C001 | `IXR54YVF` | `noauthor_shipping_2021` | 危险品、班轮配载、舱位共享 | 已入库：元数据条目 |
| P1-C002 | `RKEJDCZL` | `perez-canosa_new_2024` | 非标准货物、绑扎线优化、CSS Code | 已入库：元数据条目 |
| P1-C003 | `7DH2KURD` | `noauthor_dangerous_2020` | 危险品箱、bay/slot 分配 | 已入库：元数据条目 |
| P1-C004 | `3WQBDDHI` | `wilson_container_2001` | 预配载、知识工程、启发式搜索 | 已入库：元数据条目 |
| P1-C007 | `C2BK9KIU` | `junqueira_solving_2022` | 多港配载、堆场 relocation、船港协同 | 已入库：元数据条目 |
| P1-C011 | `E5PTDVHU` | `perez-canosa_optimizing_2025` | 普通货船、绑扎布局、甲板占地 | 已入库：元数据条目 |
| P1-C012 | `MVDAWHGA` | `zhang_three-dimensional_2022` | 普通货船、三维配载、倒载复杂度 | 已入库：元数据条目 |
| P1-C017 | `BI7TD3UQ` | `noauthor_new_2020` | 普通货船、不确定性、多准则评价 | 已入库：元数据条目 |
| P1-C018 | `M4RIG5Q5` | `larsen_literature_2024` | 集装箱配载综述、benchmark | 已入库：元数据条目 |
| P1-C021 | `H2K7EB2Y` | `jia_step-wise_2021` | RoRo、危险品、压载水、CO2 | 已入库：元数据条目 |
| P1-C022 | `U9P4W2EP` | `noauthor_including_2018` | 危险品、multi-port master bay planning | 已入库：元数据条目 |
| P1-C026 | `UW7YHIZX` | `parreno-torres_solving_2021` | 多港配载、matheuristic | 已入库：元数据条目 |
| P1-C027 | `CCRIGJNK` | `parreno-torres_mathematical_2020` | 稳性参数、两阶段启发式 | 已入库：元数据条目 |

说明：P1-C024 与 P1-C018 是同题名综述的重复/同源本地文件，当前合并到 `larsen2024literature` 条目备注中。

## 4. Lashing lines 与第 6 节核对

Zotero 内部检索已经执行：

- `search "lashing lines" --json` 命中 2 篇：P1-C002、P1-C011。
- `search "cargo securing" --json` 命中 4 篇：P1-C009、P1-C002、P1-C011、P1-C034。
- `search "non-standardized cargo" --json` 命中 2 篇：P1-C009、P1-C002。

因此，第 6 节可由以下 Zotero 库内条目和项目补充条目支撑：

| Zotero item key | BibTeX key | 本地 ID | 对第 6 节的作用 |
|---|---|---|---|
| `RKEJDCZL` | `perez-canosa_new_2024` | P1-C002 | 支撑“非标准货物绑扎线优化、响应面、3D maps、CSS Code”表述 |
| `E5PTDVHU` | `perez-canosa_optimizing_2025` | P1-C011 | 支撑“普通货船绑扎布局优化、规范比较、安全与空间占用折中”表述 |
| `IVCHW45Y` | `perez-canosa_optimization_2023` | P1-C009 | 支撑“航速、航向、海况与货物受力/绑扎安全联动”表述 |
| `JAU7EUP7` | `nema_review_2026` | P1-C028 | 支撑“有限元、多体动力学、多物理场仿真、数字孪生用于绑扎设计评估”表述 |
| `CDZRRQJW` | `noauthor_cargo_2023` | P1-C034 | 可补充“多卸货点、轴重约束、货物固定”的扩展讨论 |

已对第 6 节做两处校正：

- 添加 `nema2026review`，让标准货箱绑扎仿真综述进入绑扎方法论讨论。
- 将 RoRo 电动汽车火灾仿真从“稳性事故依据”中移出，改写为“安全约束扩展到事故后果模拟”，避免把火灾载运数量研究误当作 GM/自由液面稳性证据。

## 5. 建议 Zotero 分组结构

建议在 Zotero 中建立一个总 collection：

`General Cargo Stowage / 件杂货配载算法`

子 collection 建议如下：

- `00 Core`：13 篇 `screened+core` 文献。
- `01 Screened`：全部 35 篇 `candidate+screened` 文献。
- `10 Dangerous Goods & IMDG`：危险品隔离、IMDG、master bay planning。
- `20 Lashing & Cargo Securing`：绑扎线、CSS Code、甲板占地、固定约束。
- `30 Stability & Safety`：GM、压载水、航行参数、火灾/事故后果。
- `40 RoRo & Vehicle Deck`：RoRo 甲板、通道阻塞、rehandling、dual cycling。
- `50 3D Packing, Stacking & Palletizing`：三维装箱、堆叠、航空托盘、在线装箱。
- `60 Port, Yard & Integrated Planning`：船港协同、堆场 relocation、码头资源。
- `70 AI & Advanced Optimization`：DRL、GAN、contextual bandit、量子优化。
- `90 Surveys & Method Background`：综述、matheuristics、bin packing 方法论。

## 6. 建议标签规范

状态标签：

- `status:core`
- `status:screened`
- `status:candidate`
- `status:duplicate`
- `status:needs-metadata`

领域标签：

- `domain:general-cargo`
- `domain:container-stowage`
- `domain:roro`
- `domain:project-cargo`
- `domain:air-cargo`
- `domain:port-yard`
- `domain:urban-distribution`

约束标签：

- `constraint:lashing`
- `constraint:stability`
- `constraint:dangerous-goods`
- `constraint:rehandling`
- `constraint:unloading-sequence`
- `constraint:ballast-water`
- `constraint:axle-weight`
- `constraint:sustainability`

方法标签：

- `method:mip`
- `method:heuristic`
- `method:ga`
- `method:tabu`
- `method:grasp`
- `method:alns`
- `method:matheuristic`
- `method:simulation`
- `method:drl`
- `method:gan`
- `method:quantum`

项目标签：

- `project:general-cargo-stowage`
- `project:algorithm-history-review`
- `project:3d-stowage-demo`

## 7. 本轮验证命令与结果

本轮已执行：

```powershell
python "C:\Users\Administrator\.codex\plugins\cache\openai-curated\zotero\c6ea566d\skills\zotero\scripts\zotero.py" status --json
python "C:\Users\Administrator\.codex\plugins\cache\openai-curated\zotero\c6ea566d\skills\zotero\scripts\zotero.py" inventory
python "C:\Users\Administrator\.codex\plugins\cache\openai-curated\zotero\c6ea566d\skills\zotero\scripts\zotero.py" search "lashing lines"
python "C:\Users\Administrator\.codex\plugins\cache\openai-curated\zotero\c6ea566d\skills\zotero\scripts\zotero.py" search "cargo securing"
python "C:\Users\Administrator\.codex\plugins\cache\openai-curated\zotero\c6ea566d\skills\zotero\scripts\zotero.py" search "non-standardized cargo"
python "C:\Users\Administrator\.codex\plugins\cache\openai-curated\zotero\c6ea566d\skills\zotero\scripts\zotero.py" export-bibtex --out zotero_export_core_screened.bib
python "C:\Users\Administrator\.codex\plugins\cache\openai-curated\zotero\c6ea566d\skills\zotero\scripts\zotero.py" export-bibtex --out references.zotero-only.bib
```

验证结果：

- Zotero API 可连接。
- Zotero inventory 当前为 34 个文献条目。
- 13/13 篇 core 的本地 ID 均在 Zotero 导出中出现。
- 35/35 个 screened 本地 PDF ID 均被 Zotero 导出覆盖。
- `references.bib` 最终为 49 个条目，其中 34 个为 Zotero 真实导出，15 个为项目补充背景文献。
- 综述正文 42 个 citation key 全部能在最终 `references.bib` 中解析。
- 本地 PDF 附件尚未挂载到 Zotero 条目；导入产生的是元数据条目和 note child。

已执行写入：

```powershell
python "C:\Users\Administrator\.codex\plugins\cache\openai-curated\zotero\c6ea566d\skills\zotero\scripts\zotero.py" import-bibtex --file zotero_core_screened_import.bib --yes
```

注意：导入命令返回 connector timeout，但随后 inventory 和 export 已证明条目写入成功。
