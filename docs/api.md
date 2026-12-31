# 公开 API 与行为契约

适用版本：1.x（契约建立于 0.13.x 的 R6 冻结阶段，1.0.0 沿用）。本文件是**契约参考**：回答
"能调用什么、返回什么、什么算稳定"。入门见 [README.md](../README.md)，详细用法见
[使用指南](usage.md)，分层与输入契约见
[ARCHITECTURE.md](architecture.md)，仓库职责见 [目录索引](README.md)。
理论进度唯一维护在实现计划 §6。

## 1. 冻结范围与变更规则

| 契约面 | 冻结等级 | 变更规则 |
|---|---|---|
| 导出名与 `__all__` | 冻结 | 只增不减不改名；删除须升主版本 |
| `to_dict()` 键集 | 冻结 | 只增不改名不删；新增须另排版本并登记 |
| 常量/枚举字符串值 | 冻结 | 值即协议，禁止改值重命名 |
| 时间字段语义 | 冻结 | 各对象的时间转换与 None 语义保持，具体见 §3、§5 |
| 异常类型 | 冻结 | `ValueError`/`TypeError` 分类不变 |
| 算法输出 | 按版本登记 | 相同输入与参数在同版内可复现；算法修正须旧/新逐点差异收据与 CHANGELOG，不将候选尾部修订当作兼容破坏 |
| 模块私有成员（`_` 开头） | 无契约 | 不向调用方保证稳定性；库内共享数学模块按架构约定使用 |

### 1.x 版本规则

按 [SemVer 2.0.0](https://semver.org/lang/zh-CN/) 评估变更，版本号与实际发布状态分别记录。

- 主版本：删除或重命名公开入口/字段，改变时间含义、空值含义、参数默认
  语义或异常分类等不兼容契约；提供迁移说明和行为差异证据。
- 次版本：兼容新增入口、可选参数、字段或原因码；旧调用和既有字段含义
  保持。新增序列化键需要明确登记，调用方不应把扩展键集当作位置协议。
- 修订版本：修复实现偏离既有文档契约的缺陷。即使修正算法输出，也须保留
  旧/新固定样本与逐前缀差异收据、解释影响范围并写入 CHANGELOG；若修正
  本身需要改变公开契约，则按主版本处理。
- 兼容的打包、安装、发行说明或文档错误修正可纳入修订版本；工程治理随
  实际影响迭代 1.x。仅内部维护可独立提交暂不发布，不为每笔提交机械升版；
  已发布版本的内容与标签保持不变。
- 输入被修订、参数改变、未完成尾部按新证据演进，按既有输入版本和时间
  契约解释；它们与同一输入的实现回归分别记录。

公开 = 出现在 `chan.__all__`（1.3.0 起 188 项，原 187 项保留）。模块 `__all__`
与包级保持同步，由契约测试检查。

## 2. 公开入口分层

单个行情或结构序列对应单标的、单周期；多级和跨成员接口接收调用方
显式对齐的多组序列。输出按模块区分结构识别、辅助候选与条件判定。

| 层 | 模块 | 代表入口 | 输入 | 性质 |
|---|---|---|---|---|
| 行情与基础结构 | `bars` `fx` `bi` `xd` `zs` `bc` | `normalize_bars` `find_fxs` `find_bis` `find_xds` `find_zs` | 原始行情及各入口要求的上游结构 | 结构识别 |
| 批量组合与回放 | `analysis` `replay` `availability` | `analyze_bars` `analyze_at` `replay_bars` `analyze_available` | bar 序列(+观察时点) | 接线组合 |
| 三类买卖点候选 | `bs` | `find_buy_points` `find_sell_points` | 笔级结构 | 笔级简化候选 |
| 两级辅助核对 | `cross30` | `confirm_buy3_30m` `confirm_sell3_30m` | 日线事件/边界与截断的 30m 行情 | 工程条件满足，不自动认定严格理论确认 |
| 已确认走势上的条件与组合 | `first` `second` `third` `strict` `point_chain` `completion` | `scan_first_points` `find_second_points` `find_third_points` `scan_strict_divergence` `analyze_point_chain` | 已确认次级走势及各入口要求的行情、上下文或力度方法 | 辅助候选、条件判定和组合分别解释 |
| 构造状态 | `bottom` `fractal_range` | `formation_state` `fractal_range_state` | 已确认事件，或已确认分型区间及后续可用行情 | 事件构造与分型区间辅助状态分别解释 |
| 因果谱系与诊断 | `lineage` `rounds` `causal_graph` | `track_center_lineage` `track_rounds` `causal_graph_dot` | 走势/单元序列 | 事件谱系 |
| 理论辅助模块 | `gap` `kiss` `strength` `turn` `minor_turn` `zhongyin` `osc` `biaoli` `levels` `sector` `fxpower` `macd_guard` `ma_points` `nest` `decompose` `recurse` | `classify_gap` `find_kisses` `classify_bc_turn` `track_zhongyin` `oscillation_monitor` `decompose_levels` … | 各模块声明的最小输入 | 课理论工程化，阈值已声明 |

`classify_gap(gap, bars, *, reversal_confirm_index=None)` 自 1.3.0 起在
`status="filled_no_new_extreme"` 下区分待定（`pending`）与已确认弱势
（`weak`）。`exhaustion` 仅在后者为真。转折确认下标必须是回补之后、
当前可见序列内的整数，否则抛出 `ValueError`。

### 2.1 线段起点前提（1.2.0）

`find_xds(bis, origin_premise=None, *, legacy_gap=False)` 自 1.3.0 起默认检查
正缺口候选的第二序列等待和无缺口首笔选向。课78特殊情况沿相邻已完成
线段传递证明；不假定第一段的图外前史。默认模式仍以局部证据笔标记
`evidence_end_index/evidence_dt`，不能当作实际发布时间。仅按旧标注回放时可传
`legacy_gap=True` 恢复 1.2.x 的线段判定，输入笔需另行固定。
该开关仅接受布尔值，开启时禁止同时声明非空起点前提，否则抛 `ValueError`。
组合与回放入口使用修正后的默认判定。
显式字典只接受下列三个字段，所有索引均针对本次传入的BI列表：

| 字段 | 含义 |
|---|---|
| `basis` | `unknown`为前史未知；`no_prior_history`为调用方有依据声明没有前史；`given_recent`为选定近期起点 |
| `anchor` | `(起笔下标, direction, start_value)`；下标为列表位置，不是BI的无包含K线索引，须与本输入选出的首个三笔重叠起点一致 |
| `available_bi` | 前提已可知的非负整数BI观察下标；`unknown`必须为`None`。布尔值不作索引，价位沿用输入坐标，不加容差 |

明确无前史仅适用于输入起笔0；截断窗口和选定近期起点都不提供这一
事实。若要以给定近期起点开始，可先截取相应BI列表并绑定新列表中的
起点。该声明绑定条件边界，不证明前驱已被破坏或自然全局起点成立。

`unknown`不发布完成项；其他前提尚未到达时也等待。局部证明不因
前提晚到而改写，实际发布须同时满足前驱、起点及当前结构证据。
显式模式的`evidence_dt/evidence_end_index`仍是最后所需证据BI的端点，
包含累计依赖，不是原始行情的实际到达时间。原始行情回放、前提
真实性及同一输入版本由调用方保证，参见[使用指南](usage.md)。

无效字段、起点不匹配或非法前提计数抛`ValueError`；原`bis`入参的
`TypeError`/`ValueError`分类保持。组合与回放入口继续使用默认口径；
调用方选择条件模式后须自行完成相应结构、级别与实际可用时间接线。

## 3. 时间字段契约

| 字段 | 含义 | 序列化 |
|---|---|---|
| `dt` | 结构所在位置（分型中心 K、笔端点、bar 时间） | 依对象契约；`NewBar` 的例外见 §5 |
| `start_dt` / `end_dt` | 走势/段/中枢起止结构时间 | `str()` |
| `closed_dt` | bar 收盘时刻（输入元数据） | `str()` |
| `available_dt` | 行情实际到达时刻（实际可用时间门控） | `str()` |
| `confirmed_dt` | 全部被消费证据的最晚到达/成立时刻，不早于任何证据 | `str()` |
| `ended_dt` | 中阴/上下文实际结束确认时刻；未知为 `None` | `str()` 或 `None` |
| `as_of` | 输入截止观察时刻；空输入为 `None` | `str()` 或 `None` |
| `evidence_dt` | XD 最后一笔证据的端点；不等于实际行情确认时间 | `str()` 或 `None` |
| `MaPointState.observed_dt` | 即时组合所用最后行情的实际到达；不是精确点确认 | `str()` 或 `None` |

**结构时间 ≠ 确认时间 ≠ 可用时间**。按端点时间过滤全样本结果不能
还原历史可见状态；回放必须逐前缀重算或读当时快照，见
[时间与回放指南](usage.md#2-按观察时点计算与追踪修订)。

`XD.complete` 是当前工程分段规则在给定笔前缀上的完成状态。原邻笔
穿越起价的特殊回退仍依赖另行核验的前段破坏/延续上下文；三笔重叠、
越起价或工程种子不能代替该理论前提。不能据此字段单独宣称自然行情的
独立线段真值或上层严格成立；完整证据边界见[正式计划§12.3](缠论理论逐一实现计划.md#123-七项能力的适用边界与可选补证)。

## 4. 身份体系

| 身份字段 | 所属对象 | 作用域与组合规则 |
|---|---|---|
| `move_id` | `ConfirmedMove`/`ConfirmedMoveType` | 调用方声明的稳定身份；同一输入版本内唯一 |
| `point_id` | `FirstPoint` | 一类候选身份（`[level, trend.move_id, 'first']` JSON） |
| `context_id` | `SecondPointContext`/`ThirdPointContext` | 独立反转/中枢上下文身份；多次反转不同身份，不是数组下标 |
| `center_id` | `ConfirmedCenter`/`CenterVersion` | 中枢身份；与 `context_id` 分属两套体系，不可互替 |
| `leave_move_id` / `pull_move_id` | `ThirdPoint`/`SecondPoint` | 参与走势身份；与 context_id 组合唯一区分点位 |
| `divergence_id` | `StrictDivergence` | 严格扫描结果身份 |
| `identity` | `ObservationChange` | 修订账本条目身份 |

条件接口的命名身份须为非空字符串；重复/缺失身份抛 `ValueError`。
输入被供应方修订时须新建输入版本，禁止静默覆盖旧收据。

`replay_available`的分型、笔、确认笔和确认线段账本行号身份锚定
传入的完整固定行情序列；历史行迟到不重新编号，新事件独立登记
首次可见时刻。分析结果中的几何索引仍相对当次可见行情，账本
原始行号与结果局部索引分别解释。输入版本或窗口改变后另行回放。

`causal_graph_dot`同时接收两类对象且引用身份相交时，图内全部
中枢/轮次节点及边分别使用JSON`["lineage", 原身份]`和
`["round", 原身份]`标识，数据对象的原身份不变；单域及无交集
组合继续使用原图标识。这是投影冲突修复，不添加理论关系。

## 5. 序列化契约（`to_dict()` 键集冻结）

各对象的 `to_dict()` 键集与字段类型由 `tests/test_api_contract.py` 和模块测试
固化，不要求所有底层对象共用一个 JSON schema。属性本身保持原类型，
序列化不回写对象。

`AnalysisResult.to_dict()` 将时间转为字符串、数组转为列表，并生成独立的
JSON 可写快照。底层 `NewBar.to_dict()` 则保留原始 `dt` 类型，只复制
`elements`；若 `dt` 是 datetime/Timestamp，调用方须自行转换，或通过
`AnalysisResult.to_dict()` 存档。不能将任意底层对象或其 dict 一概视为可直接
`json.dumps`。其他对象的时间和空值转换按下表、各类 docstring 与模块测试执行。

`StrictDivergence.center_range` 在波动分离必要条件提前否决、区间尚未评估时
为 `None`；其 `to_dict()` 及 `StrictScan.to_dict()` 中保留为 JSON `null`，
已有区间仍转为两项列表。键集、对象属性与严格判定结果保持。

核心链键集（0.13.1 快照）：

| 对象 | 键 |
|---|---|
| `AnalysisResult.to_dict()` | as_of, bi_trends, bi_zss, bis, buy_points, dea, dif, fxs, hist, new_bars, pan_bc, sell_points, trend_bc, xd_zss, xds |
| `NewBar.to_dict()` | close, dt, elements, high, low, open, volume |
| `FX.to_dict()` | bar_index, dt, elements, high, kind, low, value |
| `BI.to_dict()` | direction, end, end_dt, end_index, high, low, start, start_dt, start_index |
| `XD.to_dict()` | complete, dd, direction, end, evidence_dt, evidence_end_index, gg, mode, start |
| `ZS.to_dict()` | dd, direction, end_dt, extended_9, gg, start_dt, xd_count, zd, zg |
| `ReplaySnapshot.to_dict()` | changes, observed_dt, result |
| `ObservationChange.to_dict()` | after, before, field, first_seen, identity, kind, observed_dt |
| `Gap.to_dict()` | direction, dt_a, dt_b, index_a, index_b, lower, upper |
| `FirstPointScan.to_dict()` | completed_types, exclusions, points |
| `StrictScan.to_dict()` | completed_types, open_tail, results, skipped |
| `PointChain.to_dict()` | contexts, first_points, formations, second_points, third_points, unresolved_move_ids |
| `PointContext`（嵌套） | causal_center, first_point, previous_center, second_context |
| `MaPointState`（1.1.0 新增） | status, direction, observed_dt, reference_start_dt, reference_end_dt, evidence_start_dt, evidence_end_dt, kiss_start_dt, kiss_end_dt, kiss_index, kiss_kind, reference_strength, current_strength, stretch, stretch_shortening, reasons, kind, last_kiss_proven |

`ma_point_state` 的快照只描述当前可见输入，不累计历史预警。`status` 为
`insufficient_evidence / no_warning / warning`；仅 warning 时 kind 为
`ma_buy1_warning / ma_sell1_warning`，其余为 None。direction 是当前均线面积
方向，down 对应买侧预警。两个 strength 是绝对平均力度，stretch 带符号；
last_kiss_proven 始终 False。对象不含 dt、price 或 confirmed_dt；不会扩写
既有 MaPoint 的键集，也不能按永久已确认候选的方式使用。

其余带 `to_dict()` 的类（osc/zhongyin/kiss/strength/sector/fxpower/
lineage/rounds/nest/levels/ma_points/fractal_range/completion/
bottom/second/third/decompose/bi 的结构对象）键集同样冻结，见各自
docstring 与模块测试。

## 6. 常量与枚举值域

原因码与判据常量（值即协议，包级直出）：

| 常量 | 值 | 用途 |
|---|---|---|
| `REASON_BC` / `REASON_STRONGER` / `REASON_NO_EXTREME` / `REASON_WEAK_SIGN` / `REASON_NOT_NESTED` / `REASON_EMPTY` / `REASON_EQUAL_PENDING` | `bc` / `stronger` / `no_new_extreme` / `weak_sign` / `not_nested` / `empty` / `equal_pending` | `nested_bc` 各级判定原因 |
| `TURN_BREAK` / `TURN_EXPANSION` / `TURN_SUB_FLOOR` | `turn` / `expansion` / `sub_floor` | 背驰后首波触及范围 |
| `TURN_CANDIDATES` | `['consolidation', 'counter_trend']` | 原走势完成后的两种转折方向，不含末枢扩展 |
| `STAGE_WITHIN` / `STAGE_STRONG` / `STAGE_SUB_BS3` / `STAGE_BREAKOUT` | `within` / `strong` / `sub_bs3` / `breakout` | 小转大四阶段 |
| `KISS_FLY` / `KISS_LIP` / `KISS_WET` | `fly` / `lip` / `wet` | 均线吻三分类 |
| `ALIGN_UP` / `ALIGN_DOWN` | `up` / `down` | 多头/空头排列 |
| `POWER_WEAK` / `POWER_NEUTRAL` / `POWER_STRONG` / `POWER_SEVERE` | `weak` / `neutral` / `strong` / `severe` | 分型力度四档 |
| `BREAK_NONE` / `BREAK_TESTING` / `BREAK_EFFECTIVE` | `none` / `testing` / `effective` | 破均线三态 |
| `STRICT_CONFIRMED` / `STRICT_CANDIDATE` / `STRICT_INSUFFICIENT` / `STRICT_REJECTED` | `confirmed` / `candidate` / `insufficient_evidence` / `rejected` | 严格四类返回语义 |
| `BI_STANDARD_81` / `BI_STANDARD_106` | `'81'` / `'106'` | 笔标准 |
| `UPGRADE_UNITS` / `OSC_UPGRADE_N` | `9` / `9` | 中枢升级阈值（课 20/69/92） |
| `WEDGE_MIN_RUN` | `4` | 楔型最少 Zn 样本（工程阈值） |
| `MAX_LEVELS_DEFAULT` / `MIN_UNITS_FOR_NEXT` | `8` / `3` | 多级分解上推参数 |
| `MA_PERIODS` | `(5,13,21,34,55,89,144,233)` | 板块均线周期（课 106） |
| `MIN_K_GAP` | `3` | 课81默认在原始极值之间计数，显式传给 `min_k_gap` 时按合并下标计数，见[成笔用法](usage.md) |

事件 `kind` 值域：`buy1/buy2/buy3/sell1/sell2/sell3`（点位类）、
`up/down/consolidation`（走势方向/类型）、`top/bottom`（分型与底顶）。
`OscReport.positions`：`below_A/below_Z/on_Z/above_Z/above_B`。
1.3.0 新增 `on_Z`，含义为等轴。方向计数包括同侧越界，等轴不计入任一侧。
`ZhongYinResult.stage`：`before/center/ended`；`FormationState.phase`：
`constructing/completed/failed`；`ZhongYinResult.events` 内
`boll_state` 等词表见 `zhongyin.py` docstring。

## 7. 原因码体系

| 产生者 | 载体 | 值域 |
|---|---|---|
| `scan_first_points` | `exclusions` 每项 `(move_id, 原因码)` | `not_trend` / `no_comparable_center_tail` / `no_directional_compare_legs` / `center_waves_overlap` / `no_new_extreme` / `internal_extreme_time_unknown` / `no_third_point_in_leave` / `waiting_price_evidence` / `area_not_positive_and_weaker` / `no_zero_axis_pull` / `zero_width_center` |
| `scan_strict_divergence` | `skipped` 每项 `(move_id, 原因码)`；`results[].reason` | skipped：`not_trend` / `no_matching_decomposition` / 完成项评估原因；result reason：`force_missing` / `force_unavailable`（证据不足）/ `force_not_declining`（否决）/ `force_decline`（成立）/ `trend_open`（开放尾部）/ `open_force_exceeded`（开放段力度超过对照）等 |
| `strict_nested_chain` | `levels[].status` | `bc` / `internal_extreme_time_unknown` / `no_new_extreme` / `force_not_declining` / `force_missing` / `force_unavailable` / `no_sub_center` / `no_compare_legs` / `not_covered` |
| `nested_bc` | `levels[].reason` | `REASON_*` 七常量 |
| `ma_point_state`（1.1.0） | `reasons` 有序元组，序列化为列表 | `no_visible_bars` / `ma_unavailable` / `reference_missing` / `kiss_missing` 为缺证据；`kiss_not_continuation` / `kiss_count_below_two` / `area_closed` / `price_not_trending` / `average_not_weaker` / `stretch_not_shortening` 表示本组合相应条件不满足，不判精确理论点位不存在 |

原因码字符串值属于冻结契约；新增码须排版本登记。

## 8. 校验与异常口径（两档）

| 档 | 适用 | 行为 |
|---|---|---|
| 条件判定入口（`classify_*`、`find_*`、`scan_*`、`track_*`） | 入参类型/结构非法 | 抛 `ValueError`（业务校验）或 `TypeError`（容器类型）；消息含中文字段名 |
| 纯读函数（`bi_state`、`bi_transition_valid` 等） | 入参值非法 | 返回 `None` / `False`，不抛异常 |

调用方不得依赖异常消息文本（非冻结），只依赖异常类型与抛出条件。

`strict_nested_chain` 和 `strict_completion_cascade` 的父级
`StrictDivergence.confirmed_dt` 须不晚于 `as_of`。自 1.2.3 起，
即使父级离开段单元已可见，较晚观察才获得的父级结果仍会触发
`ValueError`，细级计算和力度函数均不会执行。回放应重新扫描
该观察时刻的父级结果，已可见的开放候选可正常传入。
接口不检查旧快照是否已被新裁定取代。传入当前的 `open_force_exceeded`
结果时，区间套返回 `break_depth=0`、`break_reason='parent_rejected'`，
无定位点，不调用细级力度函数。次级完成级联仍可独立复核端点单元。

自 1.2.3 起，`find_third_points` 的 `confirmed_dt` 包含判定更早
离开及回试所需的可见证据。中枢可见后到首个成立点之间，输入已覆盖
的相邻走势时间及端点价须连续，发现断口抛 `ValueError`。调用方仍须
提供该中枢的完整相关历史。`first_point_contexts` 的锚点须位于走势
边界，输入末段已跨过锚点时抛 `ValueError`；恰好止于锚点可等待后续。

`find_ma_points` / `ma_point_state` 的可见行情须为输入的连续前缀；首行或
内部行未到而后续行已到时抛 `ValueError`（1.1.0 修复既有到达非降序校验
被过滤绕过的缺陷）。正常不可见尾部允许；乱序交付/修订须显式重建输入版本。

1.2.1起，`find_kisses`的有限三段均量与`find_ma_points`的基准均量
按float十进制表示精确相加、除以根数后转float，再计算量比。
避免内置sum的跨版本末位差异及有限均值的中间求和溢出；不按手/股
取整，也不增加量比门槛容差。贴近实际量比的自定义上限可能得到
修正后的不同候选，升级须固定输入/参数逐前缀比较（见迁移指南）。

1.3.0 起，`classify_bc_turn` 的 `kind` 仅标记首波位置。
`turn` 表示已达末枢核心，`expansion` 表示已达波动范围但未回核心，
`sub_floor` 表示尚未触及波动范围。每次返回的 `candidates` 为
`[TURN_EXPANSION] + TURN_CANDIDATES`，不表示概率排序或最终确认。

1.3.0 起，课35中枢按闭区间交集判定。`ZD == ZG` 的中枢可传入二、三类
点和因果链。严格背驰及辅助一类点不再仅因零宽返回 `zero_width_center`。
离开仍须越过边界，前后中枢波动触及仍不能判为严格趋势延续。

1.3.0 起，`find_trend_bc` 和 `find_pan_bc` 的 `area_prev/area_last`
返回第24课同向柱幅值和，要求两段都有同向柱且后段严格缩小。
`nested_bc` 默认按该级方向取同向柱并保留上涨正、下跌负的符号。
30 分钟确认的参考面积也按运行段方向累计。以上仍取闭区间。
`scan_first_points` 复用同一求和方法，保留左开右闭区间。
`segment_area` 继续返回带符号净和。调用方注入的力度方法保持原契约。

1.3.0 起，`analyze_bars` 的 `trend_bc` 仍只表示末笔候选。
`buy_points`、`sell_points` 保留本次笔序列中按各笔当时的中枢重建的
一类候选及其首次回试。二类字典新增 `anchor_dt`，取对应一类点的
`dt`，与一类价格和 `zs_idx` 同源。两者的端点时间均不代表首次可见
时间。末笔替换后重新计算，不跨观察缓存。直接调用笔级买卖点函数仍
取传入的首个同向锚点，回试两笔须与锚点连续。二类事件新增布尔字段
`weak`，二买低于一买或二卖高于一卖为真，等价为假。该字段按原价
比较，不能由取整展示价反推。已确认走势仍用 `find_second_points`。

1.3.0 起，`find_buy_points`、`find_sell_points` 的笔级三类候选要求
所给笔序列包含对应中枢的起笔。按 `start_dt` 定位首三笔，之后才寻找
离开和首次回试。截断窗口缺少起笔时跳过该枢的三类点。此条件也适用于
`analyze_bars` 的笔级输出。已有确认上下文的 `find_third_points` 不变。

同一笔级中枢的三买和三卖共用首次成立机会，完全脱离核心后停止搜索。
`analyze_bars` 及其回放只记录力度比。直接调用兼容入口时，
`min_power_ratio=None` 保留严格大于 1 的筛选，0 关闭筛选，
正数按未舍入的比值比较。筛掉的首次事件不能由后续回试递补。

1.3.0 起，同级分解和递归在枢外单元之后首次回入时，暂以回入前一项
为候选终点。检查从回入下标减二起的连续三单元窗口，首个可见交集
才支持确认切分。只有当前缀包含该窗口，`complete` 才能为真。
`confirm_level_up` 按实际到达批次保留证据。候选未确认时，回入及以后
的单元不计入前段极值、严格背驰离开段或力度。该分支不影响课38直接
重叠的无延伸切分，也不影响反向新中枢的独立切分路径。

1.3.0 起，`track_zs`、`find_zs`、`track_zhongyin` 在首个明确
未完成单元前停止。`same_level_decompose` 和 `level_up` 另外保留
未决范围为 `incomplete`，与紧邻的无中枢残段合并。末尾可以同时存在
一个尚未结束的有枢走势和一个未决残段。`decompose_levels` 仅上推
连续完成前缀，上层覆盖可以短于下层。无完成字段时沿用输入方声明。
`analyze_bars.xd_zss` 同步按完成线段识别，`xds` 仍含观察尾部。

1.3.0 起，`ZS.extended_9` 表示跨度达到九段。`upgrade_9` 要求已纳入
中枢的连续九段存在共同价格，首次满足时发一次。事件的 `index` 为
确认延伸时的位置，`detail.window_start` 为窗口起点，`detail.xd_count`
为当时跨度。`track_zhongyin` 的 `upgraded` 及 `upgrade` 要求连续九个
参与单元共同重叠，完全脱离后回到核心重新计连续窗口，累计数仍见 `n_units`。

`CenterEvent.is_upper_candidate` 是只读派生属性，`expanded_up` 和
`reorganized` 为真。序列化键集不变，读取字典时按 `kind` 区分。
`reorganized` 取首个连续九单元共同重叠的窗口，身份取窗口首单元，
候选区间取三组价格包络的交集。两个事件的确认时间均指候选证据可见，
不提供上层走势完成时间。

1.3.0 起，`analyze_point_chain.third_points` 用于判定课108构造结束，
要求引发中枢首三段之后首次反向回试全段与核心严格分离。点位保留
回试端点，确认不早于中枢、锚点及所用次级走势全部可见的时间。
独立 `find_third_points`、二三合一和笔级候选沿用课20守价条件，允许触沿。
`scan_strict_divergence` 和 `scan_first_points` 在末枢形成后的 c 内
复用相邻离开与回试判据，要求回试区间严格脱离且方向与趋势相配。
首个全段脱离单元不能配对时，开放尾部 `leave_third_point=None`。
已完成项检查到该条件时记 `no_third_point_in_leave`。
`track_zhongyin` 的 `bs3` 同样要求分离，使用连续的 `start_price/end_price`
或 `start_value/end_value` 判断离开及反向回试。有时间字段时端点时间也须衔接。
仅有 high/low 可跟踪区间，无法确认结束。序号表示输入位置，调用方负责截断。
有端点的首个全段脱离单元若不能配成回试，`track_zhongyin` 保持
`center`，`seg` 截至该单元，末事件为 `leave_pending`。该分解下
旧枢停止搜索。自动点位链同样停止为旧枢找三类点。独立守价接口仍由
调用方指定有效的中枢上下文，不从价格条件推断中枢寿命。

1.3.0 起，`zs_relation` 新增 `overlap`，指两个核心自身有交集，含单点。
`expand` 要求核心严格分离、波动区间相交，对应谱系中的 `higher_level`。
只有此分支允许 `build_expanded_zs` 生成候选。两者均不计为趋势延续。
`classify_trend` 只沿同向的 `up_continue` 或 `down_continue` 合并。

1.3.0 起，后枢延伸时首次触及前枢波动，`track_zs` 在当次 `extend`
或 `upgrade_9` 的 `detail` 增记 `relation="expand"` 和 `expand_zs`。
仅触沿时保留单点候选。`track_center_lineage` 指定 `upper_level`
时按首次满足条件的可见批次发出一次 `expanded_up`，来源快照取截至该批
的最新版本，允许波动交集退化为一点。原形成事件保持不变。

1.3.0 起，`strict_nested_chain` 的单层 `dt` 仍为比较段结束时间，
`price` 仍为全段极值。力度减弱但末价未达到极值时，该层返回
`internal_extreme_time_unknown`，不作为 `turn_dt/turn_price` 的来源。
非空层的 `confirmed_dt` 包含父级及已消费上游层的确认时间。
细级沿用递归分解。已有中枢但当前尾项没有中枢时，返回
`no_compare_legs`，该层两组单元身份均为空，不调用力度函数，
不记否决。全窗都没有中枢时仍返回 `no_sub_center`。
整链 `complete=True` 需父级 `confirmed` 且声明至少一层细级、逐层均为
`bc`。当下定位单独判断。父级已创新极值，各已比较离开段极值均在
共同端点且无否决时，`turn_dt/turn_price` 取最深的 `bc` 层。
父级开放、缺力度或更细窗口尚不可用时仍可有候选。无可定位层则均为空。

`nested_bc` 的 `complete` 只表示比较通过。显式开放的候选段等强时
该层 `bc=False`，原因 `equal_pending`，继续下探。未被否决时
`break_level=None`，`break_reason=equal_pending`，`complete=False`。
对照段均已固定且最内层通过时可返回候选价格，`turn_dt` 仅在最内层
提供的 `end_price` 或 `end_value` 达到对应极值时有值。

1.3.0 起，`FirstPoint.method` 可取 `macd_area` 或 `macd_lines`。
两条路径都要求 B 双线回零。离开段须超越本趋势此前极值并含末枢三类回试，
缺少回试时在 `exclusions` 记录 `no_third_point_in_leave`。面积减弱优先，双线分支保留实测面积，
不保证 `leave_area < reference_area`。两种证据均不足时沿用
`area_not_positive_and_weaker` 排除码。详见[使用指南](usage.md)。

1.3.0 起，`scan_strict_divergence` 与 `scan_first_points` 要求整段走势
每对相邻同级中枢的波动均沿趋势方向严格分离。任一对触及或重叠时，
严格扫描对完成项返回 `rejected/center_waves_overlap`，开放项计入
`skipped`，一类辅助扫描计入 `exclusions`。完成项的 `trend=True` 仅指
递归分解给出的方向分类，波动分离另见 `separated_centers`。前序中枢无回试时仍核对
形成三单元的波动。末两枢缺少反向回试边界时，记录 `no_comparable_center_tail`，不推测分离关系。

`scan_strict_divergence` 的仅关键字参数 `monotonic_force=False` 保持
默认开放尾部不调用力度方法。设为 True 须同时提供固定对照、离开段
累计不减的力度函数及方法名。开放段严格超过对照段时返回
`rejected/open_force_exceeded`，`conditions` 中 `trend` 仍为 None，
`force` 为 False。其余开放候选的 `force` 为 None。已完成走势判定不变。

严格扫描/区间套链的 `force_fn` 返回值须为两项有序有限实数（在 float 可
表示范围，合法值保留原类型/符号）；非法数值、容器或项数抛 `ValueError`。
方法返回 `None` 表示不可用，方法执行异常原样传播，不混作结构否决或缺证据。

## 9. 空值与待判语义

- `None`：字段语义上的"未知/未形成/不适用"，非缺失错误（如
  `causal_center=None` 表示尚未形成因果中枢）。
- 空列表/空元组：计算完成且无结果（如无买卖点）。
- 排除清单（`exclusions`/`skipped`）：未输出该类候选/结果的首个原因，
  可含问题不适用、构造不足、证据未到达或当前筛选未通过，不能统一解读
  为严格接口的 `rejected`。`completed_types` 仅计已完成类型，独立保留。
- `open_tail=True` 仅表示走势未完成。比较结果可为候选或已被单调力度
  否决，也可能因结构不足进入 `skipped`。
- 均线力度（1.0.2 修正）：前导暖机之后的缺值不是相交证据，
  `ma_areas` 保留未封闭尾段，`avg_strength_state` 返回 `None`。
  缺口前实际相交确认的历史候选保留；与 1.0.1 的差异见 CHANGELOG。

## 10. 稳定性声明

- 严格接口输出是**条件判定**，不是交易指令；辅助候选（MACD 一类）
  不冒充严格理论结论。
- `FirstPointScan.exclusions` 是未输出辅助候选的首个原因，包含不适用、
  待补证与当前筛选未通过，不等于严格接口的 `rejected`。点位链的二/三类
  和构造终态继续依赖其一类锚点；点位由 `context_id` 关联 `point_id`，
  `formations` 与 `contexts` 同序对应，经上下文的 `first_point.method`
  核对来源，不能只凭 `kind` 或 `phase` 将辅助链解释为严格证明。
- 工程阈值（`WEDGE_MIN_RUN`、boll 参数、`fxpower` 档位等）已逐项
  声明理论/工程性质（见各模块 docstring 与《辅助模块能力与证据
  矩阵》）。
- 已发布版本保留；升级前保存旧结果并逐前缀比较，见[迁移指南](migration.md)。
