# chan-lun-core 1.x 迁移指南

适用于从 0.7.x、0.8.x 迁入 1.x，以及在 1.x 内升级的研究脚本和聚宽 Notebook。
从 1.2.8 升级到 1.3.0 时，原有调用方式仍可使用。请先复核默认线段分界、
点位归属和状态枚举，再决定是否启用新增参数。1.0.0 沿用 0.13.x 冻结契约，版本事实唯一登记在
[CHANGELOG.md](../CHANGELOG.md)；本文件按影响面组织升级要点。

## 升级原则

1. **冻结脚本不自动升级**。已交付研究脚本钉住原版本
   （`chan-lun-core==0.7.5` 之类），升级 = 新版本脚本另行立项，
   不改写既有产物。
2. **升级前先留指纹**。在旧版本环境对同一份行情运行 §指纹示例，
   存档 JSON；新版本环境运行同一脚本对比，差异逐项对应下表与
   CHANGELOG"行为变化"条目。
3. **逐前缀比较，不只比最终结果**。结构尾部会随新数据修订，
   对比应在相同输入前缀上进行，见[回放指南](usage.md#2-按观察时点计算与追踪修订)。

## 行为变化时间线（按影响面）

| 影响面 | 版本 | 变化与确认方式 |
|---|---|---|
| 线段识别 | 0.6.1/0.7.0/0.7.5/0.7.7/0.7.8/0.7.9 | 多次线段修正改变线段划分与完成时间；线段级中枢/背驰随之变化。最后一次线段行为变化在 0.7.9，0.7.10 起至 1.0.0 线段口径一致 |
| 实际可用时间 | 0.7.0 起 | `analyze_available` 等门控入口要求 bar 带 `closed_dt`/`available_dt` 元数据；不带门控的入口不受影响 |
| `find_ma_points` | 0.12.1 | 第一类候选（post_kiss_divergence）前置吻由"湿吻"放开为"飞/唇/湿吻"：旧候选全部保留，新增前置吻候选；收据见 CHANGELOG 0.12.1 |
| 开放背驰候选 | 1.3.0 | `scan_strict_divergence` 默认不提前比较开放段力度。固定对照且同一起点的离开段力度只增不减时，可显式传入力度方法并设 `monotonic_force=True`。严格超过后按 `open_force_exceeded` 撤销当次候选，等强仍待判。比较窗口变化后重新扫描。 |
| 震荡中轴 | 1.3.0 | `OscReport.positions` 新增 `on_Z`。等轴计入总数，不计入任一侧。穷举位置标签的调用方需补充分支。 |
| 末枢三类回试 | 1.3.0 | 复核 `leave_ids` 与 `conditions` 中的 `leave_third_point`。开放候选原有的反向单元可能不再满足结构条件。与独立三类点比较时区分触沿守价和全段脱离，并对齐中枢可见时间。 |
| 区间套回入 | 1.3.0 | 逐前缀检查 `levels` 中的 `reference_ids` 和 `leave_ids`。回入后若末枢只属于前一项，旧窗口的减弱或否决改为 `no_compare_legs`。新窗口须重新计算力度。 |
| 背驰与转折 | 1.3.0 | 重跑 `scan_first_points`，核对全趋势极值、`no_third_point_in_leave` 与依赖的一二类点。两种区间套均可能在 `complete=False` 时给出可修订坐标。按观察时刻重算，否决后撤销。手工链增加 `equal_pending`，显式开放段等强继续观察。30分钟辅助判断按状态码读取，提示语已更新。 |
| 极值与定位 | 1.3.0 | `nested_bc` 比较通过后仍需检查 `turn_dt`，只有区间和起止时间时从 `levels[-1].end_dt` 读取段尾。`strict_nested_chain` 新增 `internal_extreme_time_unknown`，逐层可用时间需包含上游证据。 |
| 笔级二类候选 | 1.3.0 | 课101允许回试端点突破一类极值。只需要原守价范围时，在二类事件中筛选 `weak=False`。历史事件的 `dt` 仅标识端点，按实际观察时间回放。 |
| 中枢关系 | 1.3.0 | `zs_relation` 新增 `overlap`。核心相交时不再构造扩展候选。调用方应显式匹配两个延续方向，避免将所有非 `expand` 结果当趋势。 |
| 回入后的切分 | 1.3.0 | 单次回入缺少三段交集佐证时，旧版完成项可能延后或仍然开放。以证据实际到达时间重放二、三类点及严格背驰，保留原始端点时间。 |
| 完成前缀 | 1.3.0 | 保留原始未完成尾部供显示。上层中枢和分解只消费连续完成项，不能假定各层都覆盖末端。统计完成项请逐项检查 `complete`，不要只删最后一项。 |
| 三类点与中阴 | 1.3.0 | 单独守沿仍含等号。核对构造结束请重放点位链，触沿后可继续查找。中阴结束需要连续端点，只有高低区间时保持待核。首个枢外有向单元未配对时需另核分解，旧枢停止搜索。 |
| 自动一类与点位链 | 1.3.0 | 若只研究柱面积减弱，按 `FirstPoint.method == "macd_area"` 选取。新增 `macd_lines` 锚点可影响二三类点归属与轮次移交，复核链条时需重新回放。 |
| 笔级三类点 | 1.3.0 | 买卖共用首次成立机会。与批量入口核对结构时传 `min_power_ratio=0`。旧策略要保留力度限制时直接调用买卖点函数，筛选使用原比值，勿用两位展示值反推。 |
| 九段延伸与谱系 | 1.3.0 | 只统计跨度用 `extended_9` 或 `n_units`。`upgrade_9`、`upgrade`、`reorganized` 可能推迟或缺失。按实际窗口重建候选身份，勿用旧图节点作完成证据。确认走势用 `confirm_level_up`。 |
| `classify_gap` | 1.3.0 | 处理新增的 `strength="pending"`。旧有 `filled_no_new_extreme` 只说明尚未创新极值。需要判断衰竭时传入原趋势转折确认下标 `reversal_confirm_index`，以 `exhaustion` 读取结果。 |
| `classify_minor_turn` | 1.3.0 | 极值相等从 `breakout` 改按 `sub_bs3`、`strong`、`within` 顺序判档。若需单独统计触及，请比较反向低点与三买回试高点或反向高点与三卖回抽低点。 |
| `classify_bc_turn` | 1.3.0 | 三个分支都保留三种候选。旧代码若用 `if result["candidates"]` 判断首波是否回到核心，改用 `result["kind"] == TURN_BREAK`。判断最终结果需另核后续结构。 |
| `classify_bc_turn` | 0.12.2 | 转折判据修正——课29"是否重新回抽最后一个中枢里"以回抽端点进入 [ZD,ZG] 为界（触及边界即算）：反弹高点落在 [ZD,ZG)/回落低点落在 (ZD,ZG] 由 `expansion` 改判 `turn`（`candidates` 随之非空）；收据 `validation/turn-0122-behavior-diff-*.json` |
| `Gap.to_dict()` | 0.13.1 | `dt_a`/`dt_b` 由原类型透传改为统一 `str()`（`None` 保持）；直接消费该 dict 的下游注意类型变化；`Gap` 补 `__slots__` 禁止动态属性 |
| `StrictDivergence` | 0.10.2 | namedtuple 新增 `force_method`/`force` 字段；按位置解包的代码需要改按字段名访问 |
| 均线即时组合 | 1.1.0 | 兼容新增 `ma_point_state` 与独立 `MaPointState`；现有 `find_ma_points` 返回结构不变。新预警可撤销，使用 observed_dt，不充当 confirmed_dt 或已确认候选 |
| 缺值后的均线力度 | 1.1.0（原 1.0.2 开发修正） | 暖机后的缺值不再封闭面积，且不拼接缺口后的数值；即时力度返回 None。1.0.2 未单独发布，连续完整输入及缺口前实际确认事件保留 |
| SMA 求和精度 | 1.1.0 兼容修正 | 有限数值按 str(value) 的十进制表示精确累计、求均值后转 float，替代仍有十进制相等尾差的单独 math.fsum 修正；不按 A 股/基金申报档位量化指标或复权输入。相交、参考区间、根数及确认时间可能修正；吻/力度/均线组合及106笔均受影响。默认阈值不变，升级需保存旧输入并逐前缀比较，范围见使用指南 §6.7、差异见验收索引 |
| 线段触沿种子等待 | 1.1.1 | 首三笔已有闭区间交集、但暂时没有严格同向末端时保留原工程种子等待，不跳过后又由未来行情恢复。旧前缀中提前报告的完成段可能消失；按相同原始行情前缀核对，公开字段与确认时间含义保持 |
| 发行说明版本一致性 | 1.1.2 | README源码版本、固定安装示例与元数据统一，既有版本契约同时检查三者；算法和公开接口沿用1.1.1，已发布历史产物保持 |
| 显式线段起点前提 | 1.2.0 | `find_xds`兼容新增`origin_premise`；不传入保持1.1.2默认口径。显式模式按起点与前驱资格累计发布，可能改变XD/F1及下游角色；须按同一原始前缀独立验收，不能移植默认口径的旧整窗标签或确认时钟 |
| 均线量能精度 | 1.2.1 | 有限均量改为按float十进制表示精确求均值后转float，统一吻三段量和二类候选基准；量比末位及贴边筛选可能改变，有限大值不再因中间求和溢出产生NaN量比。固定同一复权输入、停牌行及量比上限逐前缀核对，不按手/股取整或加容差；000958默认候选位置/时钟不变，旧/新差异见validation/README.md |
| 板块SMA攻克边界 | 1.2.2 | `ma_strength_class`统一十进制精确均值，等均线不再误报严格攻克并保留假历史。首次攻克下标、类别及板块均值在贴边输入上可能修正；相邻有效float差值不钳平，confirm/缺测与API保持。与旧版固定输入逐前缀比较；原图类别和实际反弹起点另验，发行状态见validation/README.md |
| 均线吻初始体位 | 1.2.4 | 初始相等位后的首个非零差值建立宿主体位及吻前腿，修正虚构的首次体位转化与辅助二类候选。正负两侧前腿强度和均量统计从该非零位起算。按同一行情前缀对照吻事件、候选和确认时刻，差异见validation/README.md |
| 严格组合空离开段 | 1.2.5 | `strict_nested_chain`与`strict_completion_cascade`统一对空`leave_ids`抛出`ValueError`。扫描器合法返回的四态结果仍可按原语义消费；直接构造或修订结果时须保留非空且在观察时刻可见的离开段身份 |
| 迟到行情账本身份 | 1.2.5 | `replay_available`的分型/笔/确认笔/确认线段身份锚定完整固定输入行号，修正迟到行导致的新事件错误继承首见时刻及旧事件重编号。分析结果几何索引仍为当次可见序列局部位置；窗口或输入版本改变后另行回放 |
| 组合图身份碰撞 | 1.2.5 | `causal_graph_dot`在两域身份有交集时对两域全部节点及对应边使用JSON域/原身份编码。解析这类组合图的调用方按`["lineage", 原身份]`或`["round", 原身份]`解码；数据对象、单域及无冲突组合文本保持 |
| MACD辅助面积求和 | 1.2.6 | `scan_first_points`准确累计同向浮点柱，保留小柱贡献。旧解释器下的近等强输入可能恢复此前漏掉的候选，面积末位也可能变化；EMA、窗口、阈值及端点/确认/身份字段语义保持。升级前保留旧输出，按同一固定输入逐前缀对账；不把修正后的MACD候选升级为严格理论证明 |
| 中枢和盘整背驰 | 1.2.7 | 复核同向 Z 段、连接段与中枢延伸范围。盘整比较的两个转折须归属同一中枢。 |
| 成笔间隔 | 1.2.8 | 课81默认按原始极值间隔计数，先排除共用合并 K 线的分型。旧间隔用 `min_k_gap=3` 回放。 |
| 线段缺口与首笔选向 | 1.3.0 | 默认等待较早缺口分型的第二序列，首笔反向破坏按原价位选向。连续完成段传递前段证明，截断输入不可替代整窗。用 `find_xds(bis, legacy_gap=True)` 复现旧分段，旧 81 输入另以 `min_k_gap=3` 固定。按同一观察前缀重核确认时点、中枢和点位，旧标注不自动转为新规则正例。 |

0.9.x—0.11.x 的真实标注与因果接口、0.13.2 的 API.md 契约均为新增，
不改变既有输入的输出（各版 CHANGELOG 未标"行为变化"）。

## 指纹示例（可运行，0.7.0+ 与 1.0.0 通用）

在**旧版本环境**与**新版本环境**各运行一次，对比输出摘要；换上
你自己的行情 `df` 即为真实迁移核对：

```python
# migration_fingerprint.py — 依赖: numpy/pandas + chan-lun-core
import hashlib
import json
import math
import os
from datetime import datetime, timedelta

import pandas as pd
import chan

closes = [20.0 + 3.0 * math.sin(i / 6.0) + i / 80.0 for i in range(160)]
df = pd.DataFrame({
    "open": closes, "close": closes,
    "high": [price + 0.3 for price in closes],
    "low": [price - 0.3 for price in closes],
    "volume": [1000.0] * len(closes),
}, index=[datetime(2025, 1, 1) + timedelta(days=i) for i in range(160)])

bars = chan.normalize_bars(df)
result = chan.analyze_bars(bars)
snapshot = json.dumps(result.to_dict(), sort_keys=True,
                      ensure_ascii=False, allow_nan=False)
print("version:", chan.__version__)
print("sha256:", hashlib.sha256(snapshot.encode("utf-8")).hexdigest())
print("bis:", len(result.bis), "xds:", len(result.xds),
      "bi_zss:", len(result.bi_zss))
output = os.path.abspath("fingerprint-{}.json".format(chan.__version__))
with open(output, "w") as f:
    f.write(snapshot)
```

两个环境的 `sha256` 一致即基础链输出一致；不一致时按上表定位
（先看线段数，再看笔级中枢），并回到 CHANGELOG 对应版本的
"行为变化"条目核对是否为已登记修正。写入文件名带版本号，新旧
指纹并存，不互相覆盖。

## 聚宽 Notebook 注意

- 聚宽镜像同步延迟与离线安装方式见[安装指南](installation.md)；版本不可获取不是
  算法错误。
- Notebook 内核已导入过 `chan` 时，安装/升级后必须重启内核。
- 信号目录与输出路径约定（绝对路径、候选链）沿用项目工作区规范，
  与本包无关。

## 冻结脚本与旧版本获取

- 各版本发布事实和核验记录统一见 [CHANGELOG](../CHANGELOG.md)，本文件不再重复
  维护可安装版本清单。冻结依赖前，在目标环境确认指定发行产物可获取，并核对
  安装版本与实际导入路径。
- 本地或远端存在 Git 标签，不等于该版本有独立 Release/PyPI 产物。
  需要复现未独立发布的阶段时，按确切提交取得源码，保存环境与输入；
  不把阶段标签直接写成可安装发行版本。
- 已提交的历史文件可从 Git 查回；升级不删除旧产物。
