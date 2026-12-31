# -*- coding: utf-8 -*-
"""
chan.bc —— 背驰识别(动力学, MACD 辅助)

参考导航（维护者私有工作区）: doc/缠论知识库/04-背驰与区间套.md
理论最终依据为 108 课原文；原文核验与覆盖状态见实现计划 §6。

  标准背驰(趋势背驰): 趋势(至少两个同向不重叠中枢)中, 最后中枢
    之后的离开段力度比前一连接段弱(MACD 柱面积), 且价格创新高/新低。
  盘整背驰: 课53允许先行段早于中枢, 课61要求比较“围绕一中枢的
    两段走势”。这里按笔级相邻三段筛选候选, 不自动确定完整走势级别。

  力度度量(课24 MACD 辅助): 段对应的 MACD 柱(hist=(DIF-DEA)*2)面积,
  上涨段累计正柱，下跌段累计负柱幅值，跨过反向柱继续累加。

MACD 为内置纯 numpy 实现(ema), 不依赖 TA-Lib。

兼容: Python 3.6, numpy。
"""

from __future__ import print_function

import math
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from chan.zs import ZS


def ema(values: Any, n: int) -> Any:
    """指数移动平均(纯 numpy 实现, 兼容老版本)

    参数:
        values: 数组或列表(将转 float 数组)。
        n: 周期。k = 2/(n+1), 首元素用原值作种子(标准 EMA 做法)。

    返回:
        numpy 数组, 与输入等长。递推实现, 无 TA-Lib 依赖。
        空输入返回空数组(不抛异常)。
    """
    values = np.asarray(values, dtype=float)
    if len(values) == 0:
        return np.empty(0)
    out = np.empty(len(values))
    k = 2.0 / (n + 1)
    out[0] = values[0]
    for i in range(1, len(values)):
        out[i] = values[i] * k + out[i - 1] * (1 - k)
    return out


def macd_series(bars: List[Dict[str, Any]], fast: int = 12, slow: int = 26,
                signal: int = 9) -> Tuple[Any, Any, Any]:
    """MACD 指标序列

    参数:
        bars: 标准 bar 列表(取 close 序列计算)。
        fast / slow / signal: EMA 周期, 默认 12/26/9(市场惯例)。

    返回:
        (dif, dea, hist) 三个 numpy 数组, 与 bars 等长;
        dif = EMA(fast) - EMA(slow), dea = EMA(dif, signal),
        hist = (dif - dea) * 2(柱 = 国内软件惯例的双倍)。
    """
    closes = np.array([b["close"] for b in bars], dtype=float)
    ema_fast = ema(closes, fast)
    ema_slow = ema(closes, slow)
    dif = ema_fast - ema_slow
    dea = ema(dif, signal)
    hist = (dif - dea) * 2.0
    return dif, dea, hist


def _dt_index(bars: List[Dict[str, Any]]) -> Dict[str, int]:
    """bars 的 dt -> 索引 映射(重复 dt 用最后一个匹配; 内部工具)"""
    idx = {}
    for i, b in enumerate(bars):
        idx[str(b["dt"])] = i
    return idx


def segment_area(hist: Any, bars_index: Any, dt_map: Dict[str, int],
                 start_dt: Any, end_dt: Any) -> float:
    """某段 [start_dt, end_dt] 的 MACD 柱净和，保留正负相抵的统计口径

    参数:
        hist: macd_series 的柱序列。
        bars_index: 历史遗留参数(向后兼容保留, 未使用)。
        dt_map: _dt_index(bars) 的 dt -> 下标映射。
        start_dt / end_dt: 段的起止时间(闭区间, end 端含该根柱)。

    返回:
        float, 带符号面积: 正 = 红柱主导(上涨), 负 = 绿柱主导(下跌)。
        任一端点在 bars 中找不到时返回 0.0(不抛异常, 供健壮调用)。
    """
    i0 = dt_map.get(str(start_dt))
    i1 = dt_map.get(str(end_dt))
    if i0 is None or i1 is None:
        return 0.0
    if i0 > i1:
        i0, i1 = i1, i0
    i1 = min(i1 + 1, len(hist))
    return float(np.sum(hist[i0:i1]))


def _positive_area(values, sign):
    """同向浮点柱准确求和；正项溢出时保留原有inf/NaN比较语义。"""
    terms = [max(sign * float(value), 0.0) for value in values]
    try:
        return math.fsum(terms)
    except OverflowError:
        # 使用完整序列保留溢出后的NaN，不对已消耗的迭代器回退求和。
        return float(sum(terms))


def _directional_area(hist, dt_map, start_dt, end_dt, direction):
    """课24：闭区间内所有同向柱的幅值和，反向柱不抵消也不截断。

    沿用笔级比较的端点归属。缺少完整区间时不给正面积证据。
    """
    start = dt_map.get(str(start_dt))
    end = dt_map.get(str(end_dt))
    if start is None or end is None or not 0 <= start <= end < len(hist):
        return 0.0
    return _positive_area(hist[start:end+1], 1 if direction == "up" else -1)


def find_trend_bc(bis: List[Any], zss: List[Any],
                  bars: List[Dict[str, Any]],
                  hist: Optional[Any] = None) -> List[Dict[str, Any]]:
    """趋势背驰识别(基于笔级中枢)

    参数:
        bis: 笔列表(chan.bi.find_bis 输出)。
        zss: 中枢列表(通常由 find_zs(bis) 生成, 笔级中枢)。
        bars: 原始 bars(list of dict, 与 bis 同一序列)。
        hist: MACD 柱序列(默认用 macd_series 现算; 复用可省一次计算)。

    返回:
        list of dict, 每项:
            direction: 'up' 顶背驰候选 / 'down' 底背驰候选;
            dt / price: 信号时间(最后一笔终点)与价格;
            zs_idx: 中枢列表下标(第 k 个, 即"最后中枢");
            area_prev / area_last: 前一连接段 / 最后离开段的同向柱幅值和;
            note: 说明文字。

    规则(向上趋势):
        - 相邻两中枢满足 zs.dd > prev.gg(中枢不重叠且后高前低);
        - 最后一笔向上离开且终点超过末中枢 gg 及离开后已有笔端点(课37、61);
        - 两段均有红柱，离开段红柱面积小于前一连接段。
      向下趋势镜像 -> 底背驰候选。
      注: 至少两个中枢才可能产生趋势背驰; 离开段用"最后中枢 end_dt ->
      最后一笔终点"近似(简化)。边界: bis/zss 为空时返回 []。
    """
    if hist is None:
        _, _, hist = macd_series(bars)
    if len(zss) < 2 or not bis:
        return []
    return _trend_at(bis, len(bis)-1, zss[-2], zss[-1], len(zss)-1, _dt_index(bars), hist)


def _trend_history(bis, events, bars, hist):
    """按当前可见笔逐笔还原末对中枢，产出 (笔下标, 一类候选)。

    课20、37：只用该笔以前和当笔生效的中枢事件。离开后至新枢形成
    之间仍沿用原末枢。MACD 单向递推，面积截止该笔端点。
    """
    dt_map = _dt_index(bars)
    changes = iter(events)
    event = next(changes, None)
    prev = current = None
    index = -1
    for i, bi in enumerate(bis):
        while event is not None and event.index == i:
            if event.kind in ("form", "new"):
                index += 1
                d = event.detail
                prev = current
                current = ZS(d["zd"], d["zg"], d["gg"], d["dd"],
                             bis[d["first_index"]].start_dt, bi.end_dt, d["direction"], 3)
            elif event.kind in ("extend", "upgrade_9"):
                current.gg = max(current.gg, bi.high)
                current.dd = min(current.dd, bi.low)
                current.end_dt = bi.end_dt
            event = next(changes, None)
        if prev is not None and current.end_dt != bi.end_dt:
            for anchor in _trend_at(bis, i, prev, current, index, dt_map, hist):
                yield i, anchor


def _trend_at(bis, i, prev, zs, index, dt_map, hist):
    """末笔只能与当时的末对中枢配对，不跨过后来的中枢。"""
    last = bis[i]
    up = zs.dd > prev.gg
    if up:
        if last.direction != "up" or last.end_value <= zs.gg:
            return []
    elif zs.gg < prev.dd:
        if last.direction != "down" or last.end_value >= zs.dd:
            return []
    else:
        return []

    # 用行情顺序验证两腿有实际跨度。闭区间求和不能把零长度的一根柱当成腿。
    indices = [dt_map.get(str(t)) for t in
               (prev.end_dt, zs.start_dt, zs.end_dt, last.end_dt)]
    if None in indices or not indices[0] < indices[1] <= indices[2] < indices[3]:
        return []
    # 课37、61：同一次离开中的回试若未刷新极值，不能再作新的一类锚点。
    for j in range(i-1, -1, -1):
        prior = bis[j]
        prior_idx = dt_map.get(str(prior.end_dt))
        if prior_idx is None:
            return []
        if prior_idx <= indices[2]:
            break
        if (prior.end_value >= last.end_value if up else prior.end_value <= last.end_value):
            return []
    area_prev = _directional_area(hist, dt_map, prev.end_dt, zs.start_dt, last.direction)
    area_last = _directional_area(hist, dt_map, zs.end_dt, last.end_dt, last.direction)
    if not 0 < area_last < area_prev:
        return []
    return [{"direction": last.direction, "dt": str(last.end_dt),
             "price": last.end_value, "zs_idx": index,
             "area_prev": area_prev, "area_last": area_last,
             "note": "趋势顶背驰候选" if up else "趋势底背驰候选"}]


def find_pan_bc(bis: List[Any], zss: List[Any],
                bars: List[Dict[str, Any]], hist: Optional[Any] = None,
                max_dev: float = 0.15) -> List[Dict[str, Any]]:
    """盘整背驰识别(中枢震荡内两段同向波动力度比较)

    参数:
        bis: 笔列表。
        zss: 中枢列表。
        bars: 原始 bars。
        hist: MACD 柱序列(默认现算)。
        max_dev: 位置过滤——创新高/新低后偏离中枢边界超过该比例的信号
            多为趋势延伸而非中枢震荡, 予以剔除。默认 0.15。

    返回:
        list of dict, 每项:
            zs_idx: 中枢下标; direction: 'up' 顶背驰 / 'down' 底背驰;
            dt / price: 信号时间与价格(后段终点);
            area_prev / area_last: 前段 / 后段同向柱幅值和;
            note: 说明文字。

    算法:
        合并相邻同向笔。只比较连续 A/B/C 中同向的 A、C (课27)。
        课53、61允许进入和离开。这里用行情行序约束两处转折:
        从 A 的终点至 C 的起点须落在同一中枢的起止范围内, 含端点。
        A 可早于中枢开始, C 可伸出末端。缺少时间锚点时不推断归属。
        这是笔级局部比较的工程约束, 不组合跨多段的完整进入与离开走势。
        后段创新高/新低且同向柱幅值和为正并严格缩小, 再按 GG/DD 和 max_dev 过滤。
        dt 是后段端点, 当时能否判断须用实际可见前缀复算。
    """
    if not zss or len(bis) < 3:
        return []
    if hist is None:
        _, _, hist = macd_series(bars)
    dt_map = _dt_index(bars)
    out = []

    # 同向合并仅依赖笔序列。缺失或逆序的段保留在原位, 不跨缺口拼接。
    segs = []
    for bi in bis:
        if not segs or segs[-1][0].direction != bi.direction:
            segs.append([])
        segs[-1].append(bi)
    spans = [(dt_map.get(str(seg[0].start_dt)), dt_map.get(str(seg[-1].end_dt)))
             for seg in segs]
    # 先核对三段的实际顺序。缺失端点不能当作面积为零的弱腿。
    pairs = []
    for s in range(2, len(segs)):
        a, c = segs[s - 2], segs[s]
        if a[0].direction != c[0].direction:
            continue
        (a0, a1), (mid0, mid1), (c0, c1) = spans[s - 2:s + 1]
        if None in (a0, a1, mid0, mid1, c0, c1):
            continue
        if a0 < a1 <= mid0 < mid1 <= c0 < c1:
            pairs.append((a, c, a1, c0))

    for zi, zs in enumerate(zss):
        start = dt_map.get(str(zs.start_dt))
        end = dt_map.get(str(zs.end_dt))
        if start is None or end is None:
            continue
        for a, c, turn_in, turn_out in pairs:
            # 课53、61：两个转折均须归入此中枢，允许前段进入、后段离开。
            if not start <= turn_in < turn_out <= end:
                continue
            direction = c[0].direction
            area_a = _directional_area(hist, dt_map, a[0].start_dt, a[-1].end_dt, direction)
            area_c = _directional_area(hist, dt_map, c[0].start_dt, c[-1].end_dt, direction)
            if not 0 < area_c < area_a:
                continue
            # 课27：同向第三段创新极值。沿用笔级 GG/DD 偏离过滤。
            price = c[-1].end_value
            if c[0].direction == "up":
                if not a[-1].end_value < price <= zs.gg * (1 + max_dev):
                    continue
                note = "盘整顶背驰候选"
            else:
                if not a[-1].end_value > price >= zs.dd * (1 - max_dev):
                    continue
                note = "盘整底背驰候选"
            out.append({"zs_idx": zi, "direction": c[0].direction,
                        "dt": str(c[-1].end_dt), "price": price,
                        "area_prev": area_a, "area_last": area_c, "note": note})
    return out
