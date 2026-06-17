# 面向SCI论文的件杂货三维配载软件优化方案

## 1. 当前项目定位

当前项目已经完成了以 P1-C012 为基础的件杂货三维配载复现，主要能力包括：

- 单舱三维货舱建模；
- 货物长方体抽象；
- 货物 0/90 度水平旋转；
- 基于 loading point 的三维放置解码；
- 碰撞、舱界、满支撑、总载重约束；
- 遗传算法优化装载顺序；
- 多港卸货倒载统计；
- 网页端 Three.js 三维展示；
- 自定义三类货物与自定义舱位尺寸。

当前系统的短板也很清楚：

- 自定义场景仍以确定性分层摆放为主，没有真正接入优化搜索；
- 目标函数仍偏简单，主要是体积利用率与倒载次数；
- 没有绑扎/系固安全计算；
- 没有局部载荷、甲板承压、重货压轻货等工程安全约束；
- 只有重心展示，没有全过程稳性、GM、trim、shear force、bending moment 等安全指标；
- 没有不确定性、鲁棒性和多准则决策模块；
- 还没有 Pareto 多目标方案集，用户无法在“装载率、安全、倒载、成本”之间交互式选择。

因此，这个项目仍有明显优化空间，而且不是简单“小修小补”，而是可以形成一条较完整的 SCI 研究路线。

## 2. 核心论文算法提取

### 2.1 P1-C012：普通货船三维配载 + 改进遗传算法

核心算法：

- 将货物序列编码为染色体；
- 遗传算法通过选择、交叉、变异搜索货物装载顺序；
- 解码器按 loading point 尝试放置货物；
- 每放置一个货物后生成新的候选放置点；
- 检查舱界、碰撞、支撑、重量限制；
- 目标函数综合装载体积与多港倒载复杂度。

可保留模块：

- 货物序列编码；
- 三维 loading point 解码；
- 多港倒载计算；
- GA 作为全局搜索框架；
- P1-C012 实验作为基准算例。

局限：

- 候选点质量评价较弱；
- 目标函数没有安全力学约束；
- 对重心和稳性处理较浅；
- 对真实件杂货的绑扎、支撑、局部载荷考虑不足。

### 2.2 P1-C043：SCF_DFA 空间角适应度动态反馈算法

核心算法：

- 建立三维多箱型装箱问题的多目标 MIP 模型；
- Stage 1：基于 spatial corner fitness 的启发式算法，评价剩余空间中的候选角点；
- Stage 2：动态容器/箱型选择算法；
- Stage 3：改进遗传算法进一步优化前两阶段得到的解。

可迁移到当前项目的内容：

- 用“空间角点适应度”替代当前较简单的候选点排序；
- 在每次放置前对候选位置进行评分；
- 评分项可包括剩余空间规整度、可用高度、贴边程度、支撑面积、重心贡献、卸货遮挡风险；
- 用动态反馈更新候选点优先级，使算法根据当前舱内剩余空间实时调整放置策略。

建议用途：

- 作为下一版核心放置引擎；
- 直接提升装载率、减少碎片空间；
- 可形成论文中的一个主要算法创新点。

### 2.3 P1-C089：Stack Loading Problem 堆叠货物模型与启发式

核心算法：

- 将货物堆叠抽象为 Stack Loading Problem；
- 每个堆栈满足 LIFO 取货顺序；
- 若下层目标货被上层货物阻挡，则产生 blocking items 和 reshuffling；
- 建立数学模型与两步启发式框架；
- 目标是最小化 blocking items、reshuffling 和堆叠违反。

可迁移到当前项目的内容：

- 将 P1-C012 的倒载计算扩展为更严谨的“阻挡关系图”；
- 不只判断上方重叠，还可以考虑吊装路径、同垛结构、支撑依赖；
- 建立货物之间的 blocking graph；
- 形成 unload-stage simulation，每个卸货港口都重新评估可达性、安全和倒载成本。

建议用途：

- 强化“三次卸货”场景；
- 让倒载不只是统计指标，而是进入放置决策过程；
- 可作为论文中“多港卸货复杂度建模”的贡献。

### 2.4 P1-C026：广义多港配载 matheuristic

核心算法：

- 用整数规划表达多港配载、货物尺寸、重量与稳性约束；
- 对特殊简化情况进行模型对比；
- 用 matheuristic 将数学规划的约束严谨性和启发式的可解性结合；
- 面向大规模多港问题，在可接受时间内获得高质量可行解。

可迁移到当前项目的内容：

- 将“精确约束校核”和“启发式搜索”分离；
- GA/GRASP 负责生成候选方案；
- 小规模子问题用 MIP/规则修复器保证关键约束；
- 对违反稳性、支撑、倒载、局部载荷的局部区域进行 repair。

建议用途：

- 作为主优化框架的思想基础；
- 可以命名为 Hybrid Matheuristic 3D Stowage Optimizer；
- 比纯 GA 更适合 SCI 论文，因为它能解释“为什么约束可控”。

### 2.5 P1-C038：GRASP slot planning

核心算法：

- 贪婪随机自适应构造初始解；
- 使用 restricted candidate list 保持解的多样性；
- 通过局部搜索改进方案；
- 能处理危险品隔离和 rolled-out containers；
- 强调工业秒级响应。

可迁移到当前项目的内容：

- 用 GRASP 生成 GA 初始种群，而不是完全随机初始化；
- 对三类货物场景快速生成多个高质量初始方案；
- 用局部搜索做货物交换、旋转、位置移动；
- 在 UI 中提供“快速方案”和“深度优化方案”两种模式。

建议用途：

- 提高求解稳定性；
- 降低 GA 对随机种子的依赖；
- 作为对比算法也很合适。

### 2.6 P1-C035：随机 block allocation + Tabu Search 多目标优化

核心算法：

- 第一阶段用随机 block allocation 生成 Pareto 候选方案；
- 第二阶段用 Tabu Search 对 Pareto 集进行局部改进；
- 目标包括 re-handle、岸桥完工时间、超重堆栈、空 slot、重量分布等；
- 输出非支配解集，而不是单一方案。

可迁移到当前项目的内容：

- 引入 Pareto 多目标优化；
- 在 GA 后增加 Tabu Search 或局部禁忌搜索；
- 输出多组可选方案：高装载率方案、低倒载方案、高安全裕度方案、低绑扎成本方案；
- 网页端展示 Pareto 前沿。

建议用途：

- 让论文从“单目标算法改进”升级为“多目标决策支持”；
- 对 SCI 审稿更有说服力。

### 2.7 P1-C017：修正 evidential reasoning 不确定性建模

核心算法：

- 用 revised evidential reasoning 处理普通货船配载方案评价；
- 将安全、经济、环境等多准则转化为 belief degree；
- 考虑评价准则与备选方案之间的动态相互依赖；
- 用 utility theory 对配载方案排序；
- 可结合 AHP 或专家权重确定指标权重。

可迁移到当前项目的内容：

- 对多个候选配载方案进行鲁棒性评价；
- 处理货物重量、尺寸、数量、卸货港变化的不确定性；
- 用 belief degree 表达“方案满足安全/经济/环保要求的程度”；
- 在 UI 中展示“稳健性评分”和“风险等级”。

建议用途：

- 作为决策层，而不是作为底层放置算法；
- 适合论文中构建“鲁棒多准则评价模型”；
- 能明显提升研究深度。

### 2.8 P1-C002：非标准货物绑扎线优化方法

核心算法：

- 基于 IMO CSS Code；
- 采用 DOE 试验设计与 response surface methodology；
- 通过多次数值仿真建立快速预测数学模型；
- 用 3D maps 展示绑扎参数与安全/成本之间的关系；
- 目标是在满足安全要求下优化绑扎线布置。

可迁移到当前项目的内容：

- 为每件货物计算所需绑扎力或绑扎风险；
- 构建简化绑扎评分模型；
- 在 3D 场景中显示绑扎线、绑扎角度、绑扎不足警告；
- 对“货物摆放位置”加入绑扎可行性约束，例如货物周围需要预留绑扎空间。

建议用途：

- 这是最贴近件杂货实际工程的增强点；
- 应作为第二阶段核心模块。

### 2.9 P1-C011：普通货船绑扎布局优化与国际标准比较

核心算法：

- 比较 CSS Code、DNV 等国际标准；
- 优化纵向、横向、垂向绑扎角；
- 平衡纵向/横向力；
- 在保障货物安全的同时最小化占用甲板面积；
- 使用图表和 3D maps 辅助系固方案理解。

可迁移到当前项目的内容：

- 将“绑扎占用空间”加入装载约束；
- 对货物位置评价时考虑周边是否有足够系固空间；
- 对不同绑扎标准给出安全裕度对比；
- UI 中新增“绑扎模式”和“安全模式”。

建议用途：

- 与 P1-C002 结合，形成 cargo securing module；
- 可成为 SCI 论文区别于普通 3D bin packing 的关键亮点。

### 2.10 P1-C034：multi-drop 与轴重约束下的 cargo securing

核心算法：

- 面向多卸货点装载；
- 同时考虑货物固定、卸货顺序、轴重、重心；
- 建立组合优化模型；
- 通过 relaxation 获取强下界；
- 将下界嵌入 branch-and-cut 精确框架。

可迁移到当前项目的内容：

- 将“每个卸货阶段的载荷分布”纳入约束；
- 检查卸完某一港后剩余货物的重心是否仍安全；
- 借鉴其“每个 drop 后重新校核”的思想；
- 对船舱可以类比为局部甲板承载、左右舷载荷和纵向载荷。

建议用途：

- 作为阶段性稳性/载荷校核思路；
- 精确 branch-and-cut 不建议一开始完整实现，可先做局部 repair 或小规模校核。

### 2.11 P1-C027：MILP + 两阶段稳性启发式

核心算法：

- 用数学模型描述配载；
- 系统纳入稳性参数，例如 trim、shear force、bending moment、压载舱等；
- 通过两阶段启发式先生成可行配载，再修正稳性。

可迁移到当前项目的内容：

- 加入船舶纵向/横向/垂向重心约束；
- 增加 GM、trim、弯矩、剪力的简化代理指标；
- 在每个卸货阶段重新计算稳性风险；
- 对违反稳性阈值的方案进行局部调整。

建议用途：

- 作为 safety evaluator；
- 需要真实船舶参数时才能做高保真模型；
- 在当前阶段可先做“稳性代理模型”。

### 2.12 P1-C096：装卸过程完整稳性风险分析

核心算法或方法：

- 不是典型优化算法，而是装载计算机仿真分析；
- 用 GM 变化评估装卸过程中的失稳风险；
- 考虑错误箱重、错误位置、压载水操作、自由液面、结冰等场景。

可迁移到当前项目的内容：

- 增加装卸阶段的稳定性仿真；
- 对三次卸货后的剩余货物重心和 GM proxy 进行连续评估；
- 做异常场景：货物重量误差、卸货顺序变化、临时取消货物。

建议用途：

- 作为风险实验和鲁棒性实验；
- 支撑论文的“operational safety during unloading”部分。

### 2.13 P1-C007：多港配载 + 堆场 relocation 集成优化

核心算法：

- 将船上多港配载与港口堆场 relocation 联合建模；
- 通过 simulation-optimization 方法处理船港联动；
- 使用遗传算法搜索；
- 用仿真评估港口堆场与船舶配载之间的相互影响。

可迁移到当前项目的内容：

- 当前阶段不建议完整做港口堆场；
- 可加入“卸货作业仿真”作为简化版；
- 统计每港卸货时间、倒载次数、重新绑扎次数；
- 未来可扩展为船港协同优化。

建议用途：

- 作为论文扩展讨论或后续研究；
- 不建议作为第一篇 SCI 主体，否则范围会过大。

### 2.14 P1-C044：GAN-based GA for 3D bin packing

核心算法：

- 将 GAN 与 GA 结合；
- 生成器产生高质量候选解；
- 判别器帮助识别更优结构；
- 改进编码、选择、交叉和变异；
- 提升 GA 的探索与开发能力。

可迁移到当前项目的内容：

- 可用于后期生成 GA 初始种群；
- 也可学习历史高质量装载顺序；
- 暂不建议作为第一阶段核心，因为需要大量训练样本和可解释性验证。

建议用途：

- 作为后期增强模块；
- 或作为“学习增强优化”的对比实验。

### 2.15 P1-C078：contextual bandits-guided local search

核心算法：

- 构造多个局部搜索算子；
- 根据当前解的上下文状态选择最合适算子；
- 用 contextual multi-armed bandit 动态学习算子收益；
- 目标包括未利用空间和成本。

可迁移到当前项目的内容：

- 比 GAN/DRL 更适合作为近期 AI 增强；
- 可用于选择 swap、rotate、move、port-grouping、repair 等局部搜索算子；
- 不需要像 DRL 那样大量训练环境；
- 可以在线积累算子表现。

建议用途：

- 作为高级版本的“自适应局部搜索模块”；
- SCI 论文中可作为增强贡献，但应放在基础混合启发式之后。

### 2.16 P1-C055：稳定性约束深度强化学习在线装箱

核心算法：

- 面向在线 bin packing；
- 使用 DRL 学习逐件放置策略；
- 引入稳定性验证；
- 使用 Load-Bearable Convex Polygons 判断支撑稳定；
- 可结合 action masking 排除不稳定动作。

可迁移到当前项目的内容：

- 可借鉴“稳定动作掩码”思想；
- 对候选放置位置先做稳定性过滤，再进入优化评分；
- 不建议一开始实现完整 DRL；
- 可将 LBCP 思想简化为支撑多边形/支撑面积/重心投影检查。

建议用途：

- 作为支撑稳定性模块的理论来源；
- 完整 DRL 作为远期扩展。

## 3. 建议形成的总体研究方向

建议不要把所有论文算法机械拼接，而是形成一个清晰主线：

> 面向多港卸货件杂货船的安全感知鲁棒三维配载混合优化方法。

英文可表述为：

> A safety-aware robust hybrid optimization framework for three-dimensional general cargo stowage with multi-port unloading.

核心思想：

- P1-C012 提供三维件杂货配载基础；
- P1-C043 提供更强的空间候选点评价；
- P1-C089 提供更严谨的多港阻挡/倒载建模；
- P1-C002/P1-C011 提供绑扎安全与系固布局；
- P1-C027/P1-C096 提供稳性和装卸阶段安全校核；
- P1-C026/P1-C038/P1-C035 提供混合启发式、多目标和 Pareto 框架；
- P1-C017 提供不确定性与多准则决策评价；
- P1-C078/P1-C044/P1-C055 可作为后期智能增强。

## 4. 推荐的软件优化架构

### 4.1 数据层

新增统一数据结构：

- cargo_id；
- cargo_type；
- length、width、height；
- weight；
- discharge_port；
- fragility；
- stackable；
- max_top_load；
- center_of_gravity_offset；
- lashing_required；
- lashing_points；
- hazardous_class，可选；
- priority；
- uncertainty_profile。

新增货舱结构：

- hold_length、hold_width、hold_height；
- max_load；
- deck_load_limit；
- left/right balance limit；
- longitudinal sections；
- ballast/stability proxy parameters；
- lashing anchor grid；
- hatch/opening region，可选。

### 4.2 放置解码层

从当前 loading point decoder 升级为：

1. 生成候选角点；
2. 对每个候选点做几何可行性检查；
3. 对候选点计算 spatial corner fitness；
4. 用支撑、重心、卸货遮挡、绑扎空间、局部载荷修正评分；
5. 选择当前最优候选位置；
6. 更新剩余空间、候选角点、阻挡图和安全指标。

候选点评分建议：

```text
score(p, i) =
  a1 * space_compactness
+ a2 * support_quality
+ a3 * cg_balance_gain
+ a4 * unloading_accessibility
+ a5 * lashing_feasibility
+ a6 * load_distribution_gain
- a7 * fragmentation_penalty
- a8 * blocking_penalty
- a9 * safety_risk_penalty
```

### 4.3 优化搜索层

建议主算法为 hybrid optimizer：

1. GRASP 生成初始高质量方案；
2. GA 搜索货物装载顺序、旋转、局部分组；
3. SCF decoder 将染色体转化为三维方案；
4. Tabu/local search 改进方案；
5. repair operator 修复安全或稳性违反；
6. Pareto archive 保存非支配方案；
7. ER robustness evaluator 对候选方案排序。

可以命名为：

```text
SA-RHMO
Safety-Aware Robust Hybrid Multi-objective Optimizer
```

### 4.4 约束与目标层

硬约束：

- 舱界；
- 货物不重叠；
- 总载重；
- 满支撑或最低支撑面积；
- 重货不能压轻货；
- 单件最大上压载荷；
- 局部甲板载荷；
- 三次卸货顺序；
- 危险品隔离，可选；
- 最低绑扎安全阈值；
- 稳性代理阈值。

优化目标：

```text
maximize volume_utilization
maximize weight_utilization
minimize reloading_operations
minimize center_of_gravity_deviation
minimize lashing_cost
minimize support_risk
minimize local_load_violation
minimize unloading_time_proxy
maximize robustness_score
```

可采用加权单目标，也可采用 Pareto 多目标。SCI 论文更建议采用 Pareto 多目标，并在决策层用 revised ER 排序。

## 5. 具体开发阶段

### 阶段 1：基线固化与 benchmark 构建

目标：

- 固化当前 P1-C012 复现结果；
- 固化三港卸货场景；
- 生成 30、60、100、150 件货物的随机 benchmark；
- 每个 benchmark 固定 20 个随机种子；
- 保存当前 GA、volume-only、custom shelf 作为 baseline。

输出：

- benchmark 数据集；
- baseline 实验表；
- 可复现实验脚本；
- 网页端 benchmark 场景选择。

### 阶段 2：SCF 三维放置引擎

目标：

- 实现 spatial corner fitness；
- 替换自定义模式中的简单分层摆放；
- 在 P1-C012 GA 解码中提供新 decoder 选项；
- 对比 original loading point decoder 与 SCF decoder。

验证指标：

- 装载件数；
- 体积利用率；
- 碎片空间数量；
- 支撑质量；
- 运行时间。

### 阶段 3：多港卸货阻挡图与倒载增强

目标：

- 构建 cargo blocking graph；
- 支持每个卸货港的卸货仿真；
- 不只计算上方重叠，还计算可达性、支撑依赖和重新绑扎成本；
- 在 3D UI 中高亮阻挡货物。

验证指标：

- 总倒载次数；
- 每港倒载次数；
- 阻挡边数量；
- 平均卸货复杂度；
- 重新绑扎次数 proxy。

### 阶段 4：安全评价模块

目标：

- 加入支撑面积比；
- 加入重心投影检查；
- 加入重货压轻货；
- 加入局部甲板载荷；
- 加入三次卸货后的阶段性重心变化；
- 加入 GM proxy、trim proxy。

输出：

- 每件货物 safety score；
- 每个方案 safety score；
- 每港卸货后 safety timeline；
- UI 风险热力图。

### 阶段 5：绑扎/系固优化模块

目标：

- 基于 P1-C002/P1-C011 建立简化 lashing evaluator；
- 为每件货物估计所需绑扎线数量、角度和占用空间；
- 在候选放置评分中加入 lashing feasibility；
- UI 中绘制绑扎线和不满足警告。

初期可采用简化模型：

```text
lashing_risk =
  cargo_weight * acceleration_factor
  / effective_lashing_capacity(angle_x, angle_y, line_count)
```

后期再扩展 DOE/RSM 预测模型和 3D maps。

### 阶段 6：混合多目标优化器

目标：

- GRASP 初始化；
- GA 全局搜索；
- Tabu/local search 局部改进；
- repair operator 修复安全违反；
- Pareto archive 保存非支配解；
- UI 中展示 Pareto 方案选择。

对比算法：

- Shelf heuristic；
- P1-C012 原始 GA；
- SCF heuristic；
- GRASP-only；
- GA + SCF；
- GA + SCF + local search；
- 完整 SA-RHMO。

### 阶段 7：不确定性与鲁棒性评价

目标：

- 引入货物重量扰动；
- 引入货物数量扰动；
- 引入卸货港变化；
- 引入货物尺寸误差；
- 对每个方案做 Monte Carlo 或 scenario analysis；
- 用 revised ER 对方案进行多准则排序。

输出：

- robustness score；
- safety belief degree；
- economic belief degree；
- operation belief degree；
- final utility ranking。

### 阶段 8：网页端决策支持系统升级

新增 UI：

- 算法选择：Baseline GA / SCF / Hybrid / Robust；
- 目标权重设置；
- 安全阈值设置；
- 方案列表；
- Pareto 前沿图；
- 风险热力图；
- 绑扎线展示；
- 卸货港仿真时间轴；
- 每港卸货后的重心变化图；
- 导出实验 JSON/CSV。

## 6. SCI 论文实验设计

### 6.1 研究问题

建议设置 4 个研究问题：

1. SCF 解码器是否比原始 loading point decoder 提高装载率并减少碎片空间？
2. 安全感知目标是否能在较小装载率损失下显著降低倒载、支撑风险和重心偏移？
3. hybrid optimizer 是否优于单一 GA、GRASP 和简单启发式？
4. revised ER 鲁棒评价能否在不确定货物条件下选出更稳定的配载方案？

### 6.2 实验数据

建议数据集：

- Dataset A：P1-C012 原论文数据；
- Dataset B：三港卸货件杂货数据；
- Dataset C：三类货物自定义数据；
- Dataset D：随机生成 30/60/100/150 件货物数据；
- Dataset E：重货集中、高货集中、港口顺序冲突等压力测试数据。

### 6.3 指标

主要指标：

- volume utilization；
- weight utilization；
- loaded count；
- reloading operations；
- blocking graph edges；
- center-of-gravity deviation；
- support ratio；
- local deck load violation；
- lashing cost/risk；
- stability proxy violation；
- runtime；
- robustness score。

### 6.4 消融实验

至少做以下消融：

- without SCF；
- without blocking graph；
- without safety evaluator；
- without lashing evaluator；
- without local search；
- without ER robustness ranking。

### 6.5 统计分析

建议：

- 每个算例运行 20 次随机种子；
- 报告 mean、std、best、median；
- 对关键指标做 Wilcoxon signed-rank test 或 paired t-test；
- 报告运行时间与问题规模曲线；
- 报告 Pareto 前沿可视化。

## 7. 推荐论文创新点

最强的创新点组合：

1. 提出安全感知的三维件杂货配载混合优化框架；
2. 将 spatial corner fitness 与多港卸货阻挡图结合；
3. 将绑扎/系固安全引入件杂货三维放置决策；
4. 对每个卸货阶段进行重心与稳性代理校核；
5. 使用 revised ER 对不确定条件下的方案进行鲁棒多准则排序；
6. 构建可交互 3D 决策支持系统验证算法可用性。

论文不应表述为“把很多算法融合到一起”，而应表述为：

> 针对现有普通货船三维配载研究中安全约束、卸货阶段风险和不确定性处理不足的问题，提出一种安全感知鲁棒混合优化框架。该框架以空间角点适应度提升三维装载效率，以阻挡图建模多港卸货复杂度，以系固和稳性代理约束保证方案工程可执行性，并用证据推理方法对不确定条件下的候选方案进行排序。

## 8. 可行性判断

项目可以继续优化，而且有较强论文潜力。

原因：

- 已有可运行基线，不是从零开始；
- P1-C012 与件杂货船场景高度匹配；
- 网页端 3D 展示能显著增强论文的工程可验证性；
- 剩余论文之间不是孤立的，它们正好覆盖当前项目缺失的安全、稳性、绑扎、不确定性和混合优化模块；
- “普通货船 + 件杂货 + 三维配载 + 多港卸货 + 绑扎安全 + 鲁棒决策”比单纯 3D bin packing 更有领域特色。

主要风险：

- 真实稳性计算需要船舶线型、压载舱、静水力参数，当前只能先做代理模型；
- 真实绑扎计算需要标准、绑扎点、材料强度和加速度参数，初期应明确为简化工程模型；
- 若直接加入 GAN/DRL，工作量和验证难度会快速上升；
- 需要构建足够多的 benchmark 和对比实验，否则 SCI 说服力不足。

建议优先路线：

```text
P1-C012 baseline
  -> P1-C043 SCF decoder
  -> P1-C089 blocking graph
  -> P1-C002/P1-C011 lashing evaluator
  -> P1-C027/P1-C096 stability proxy
  -> P1-C026/P1-C038/P1-C035 hybrid Pareto optimizer
  -> P1-C017 robust ER ranking
```

暂缓路线：

```text
GAN / DRL / full ship-port-yard integration
```

这些可以作为未来工作或第二篇论文方向。

## 9. 下一步最合理的开发任务

建议下一步先开发“安全感知 SCF 配载内核”，因为它连接当前软件与论文创新最直接。

第一批任务：

1. 建立统一 cargo schema；
2. 实现 spatial corner fitness；
3. 实现 blocking graph；
4. 实现 support/local-load/CG safety score；
5. 将自定义三类货物从 shelf packing 升级为 SCF packing；
6. 网页端显示安全评分、阻挡关系和风险货物；
7. 生成 baseline vs SCF 的第一组实验表。

完成这一步后，项目就从“复现软件”进入“新算法原型”阶段。

