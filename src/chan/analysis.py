# -*- coding: utf-8 -*-
"""批量分析门面: 组合既有算法, 将结构与信号按级别命名返回。

本模块是工程接线层, 理论与判定规则见各算法模块。每次只分析调用方
提供的行情前缀, 没有全局缓存、取数或策略执行。兼容 Python 3.6。
"""

from collections import namedtuple
from copy import deepcopy
from typing import Any, Dict, List, Optional

from chan.bars import BAR_KEYS, validate_bars
from chan.bi import chan_fx_bi
from chan.xd import find_xds
from chan.zs import classify_trend, find_zs, track_zs
from chan.bc import _trend_history, find_pan_bc, macd_series
from chan.bs import _anchored_points, _third_points


_Result = namedtuple("AnalysisResult", [
    "as_of", "new_bars", "fxs", "bis", "xds", "bi_zss", "xd_zss",
    "bi_trends", "trend_bc", "pan_bc", "buy_points", "sell_points",
    "dif", "dea", "hist",
])


class AnalysisResult(_Result):
    """一次批量计算的命名结果, 字段不可重新绑定。

    as_of: 最后一根输入 bar 的 dt; 空输入为 None。它标识输入截止,
        不代表每个结构的确认时间, 也不证明输入 K 线已经收盘。
    new_bars/fxs/bis/xds: 包含处理、分型、笔和线段的现有对象列表。
    bi_zss/xd_zss: 笔级与完成线段前缀的中枢; bi_trends 为笔级走势分类。
    trend_bc: 当前末笔的趋势背驰候选。pan_bc: 笔级盘整背驰候选。
    buy_points/sell_points: 当前笔序列中的各轮一、二类候选及三类候选。
        二类的 anchor_dt 指向对应一类端点，不是该锚点首次可见的时刻。
    dif/dea/hist: 与原始 bars 等长的 MACD 数组, 参数 12/26/9。

    列表、数组与结构对象仍可由结果持有者修改; 每次计算独立分配,
    不与输入行情或其他计算共享状态。to_dict 生成独立的 JSON 可写快照。
    """

    __slots__ = ()

    def to_dict(self) -> Dict[str, Any]:
        """生成 JSON 可写的深拷贝; 保留各算法原有字段与数值精度。"""
        output = {"as_of": None if self.as_of is None else str(self.as_of)}
        for field in ("new_bars", "fxs", "bis", "xds", "bi_zss", "xd_zss"):
            records = [item.to_dict() for item in getattr(self, field)]
            # NewBar.to_dict 保留原始 dt, 在此只转换快照的表示。
            if field == "new_bars":
                for record in records:
                    record["dt"] = str(record["dt"])
            output[field] = records
        for field in ("bi_trends", "trend_bc", "pan_bc", "buy_points", "sell_points"):
            output[field] = getattr(self, field)
        for field in ("dif", "dea", "hist"):
            output[field] = getattr(self, field).tolist()
        return deepcopy(output)


def analyze_bars(bars: List[Dict[str, Any]],
                 min_k_gap: Optional[int] = None, bi_standard: str = "81") -> AnalysisResult:
    """标准原始行情 -> AnalysisResult, 按现有默认规则进行批量分析。

    DataFrame 先用 normalize_bars 转换; 本入口执行 validate_bars,
    再独立复制 OHLCV。成笔间隔 min_k_gap 为非负整数或None, 默认按
    bi_standard选择('81'为3/'106'为2), 含义与chan_fx_bi一致。
    需要自定义 MACD/信号参数或其他理论辅助
    系统时, 使用各模块函数组合, 避免在此复制全部算法参数。

    笔级中枢只与笔级背驰、买卖点相连; 线段级中枢另行返回。
    MACD 只计算一次并传给两类背驰函数。无数据时返回各字段为空的结果。
    课20：三类候选按首次守沿的结构判定，力度比只作记录。
    课17、101：逐笔还原当时的中枢和一类候选，只取紧接的反向笔及回试笔。
    笔级近似不确认次级走势或中阴结束。可修订尾部随输入前缀重新计算，
    回放时使用 replay_bars 或 replay_available 查首次可见、修订和撤销。
    """
    validate_bars(bars)
    if min_k_gap is not None and (isinstance(min_k_gap, bool) or
                                  not isinstance(min_k_gap, int) or min_k_gap < 0):
        raise ValueError("min_k_gap 必须为非负整数")
    raw = [{key: (bar[key] if key == "dt" else float(bar[key]))
            for key in BAR_KEYS} for bar in bars]
    new_bars, fxs, bis = chan_fx_bi(raw, min_k_gap=min_k_gap, standard=bi_standard)
    xds = find_xds(bis)
    bi_zss, events = track_zs(bis)
    xd_zss = find_zs(xds)
    dif, dea, hist = macd_series(raw)
    buys, sells = [], []
    for up, point in _third_points(bis, bi_zss):
        (buys if up else sells).append(point)
    trend_bc = []
    for index, anchor in _trend_history(bis, events, raw, hist):
        if index == len(bis) - 1:
            trend_bc.append(anchor)
        side = buys if anchor["direction"] == "down" else sells
        side.extend(_anchored_points(bis, anchor, index))
    pan_bc = find_pan_bc(bis, bi_zss, raw, hist=hist)
    return AnalysisResult(
        raw[-1]["dt"] if raw else None, new_bars, fxs, bis, xds, bi_zss, xd_zss,
        classify_trend(bi_zss), trend_bc, pan_bc,
        buys, sells, dif, dea, hist,
    )
