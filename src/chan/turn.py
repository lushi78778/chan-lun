# -*- coding: utf-8 -*-
"""背驰-转折定理(缠中说禅技术理论 第 29 课)

课 29 原文(定理):

    "缠中说禅背驰-转折定理: 某级别趋势的背驰将导致该趋势最后一个
    中枢的级别扩展、该级别更大级别的盘整或该级别以上级别的反趋势。"

末枢扩展属于原走势的延续。更大级别盘整或反趋势则涉及原走势
完成后的连接。课29以首个次级别走势是否回到末枢作为观察线索，
明确说明这种判别并不绝对。首次回到核心仍可能发生级别扩展。
应结合后续走势完成、中枢演化及突破后的第三类点继续区分。
"""

from typing import Any, Dict, List, Optional

__all__ = [
    "TURN_EXPANSION", "TURN_BREAK", "TURN_SUB_FLOOR",
    "TURN_CANDIDATES", "classify_bc_turn", "guaranteed_rebound_gap",
]

# 兼容既有取值。kind 只描述首波触及的位置，不能确认最终走势。
TURN_EXPANSION = "expansion"  # 触及波动范围，未回核心
TURN_BREAK = "turn"          # 回到核心或越过近侧边界
TURN_SUB_FLOOR = "sub_floor"  # 尚未触及波动范围

# 原走势完成后两种转折方向，公开常量保持不变。
TURN_CANDIDATES: List[str] = ["consolidation", "counter_trend"]


def _center_bounds(center: Any) -> tuple:
    """取中枢四界 (zd, zg, gg, dd), 兼容 ZS 实例与鸭子对象。"""
    zd = float(center.zd)
    zg = float(center.zg)
    gg = float(center.gg)
    dd = float(center.dd)
    return zd, zg, gg, dd


def classify_bc_turn(center: Any, first_pull: Any,
                     trend: str) -> Dict[str, Any]:
    """课29：观察趋势背驰后的首个次级别反弹或回落。

    center 为原趋势末枢，须有 zd/zg/gg/dd。first_pull 应为已完成的
    首个次级别走势。调用方负责级别、起点和完成证据。进行中极值可变。
    trend="down" 看反弹高点，trend="up" 看回落低点，含边界。
    返回 kind（首波位置）、candidates（后续可能结果，无概率排序）
    与 note（说明）。首波不足以确认或排除末枢扩展。
    """
    zd, zg, gg, dd = _center_bounds(center)
    if trend == "down":
        high = float(first_pull.high)
        reached_core, reached_wave = high >= zd, high >= dd
        pull, core, wave = "反弹", "ZD", "DD"
    elif trend == "up":
        low = float(first_pull.low)
        reached_core, reached_wave = low <= zg, low <= gg
        pull, core, wave = "回落", "ZG", "GG"
    else:
        raise ValueError("trend 必须为 'down' 或 'up', 实际: %r" % (trend,))

    if reached_core:
        kind = TURN_BREAK
        note = "首波{}已达末枢核心边界 {}，仍可能发生级别扩展。".format(pull, core)
    elif reached_wave:
        kind = TURN_EXPANSION
        note = "首波{}已达 {}，未回末枢核心，级别扩展的可能性较大，尚未确认。".format(pull, wave)
    else:
        kind = TURN_SUB_FLOOR
        note = "首波{}尚未触及 {}，需继续观察后续走势并核对末枢与背驰前提。".format(pull, wave)
    return {"kind": kind, "candidates": [TURN_EXPANSION] + TURN_CANDIDATES,
            "note": note}


def guaranteed_rebound_gap(center: Any, price: float,
                           trend: str) -> Optional[float]:
    """定理保证的反弹空间占比(课 29 超跌标准)

    课 29: "在第一次抄底时, 最好就是买那些当下位置离最后一个中枢的
    DD=min(dn)幅度最大的, 所谓的超跌, 应该以此为标准。因为本章的
    定理保证了, 反弹一定达到 DD=min(dn)之上"。

    参数:
        center: 趋势最后一个中枢(zd/zg/gg/dd);
        price: 当下价格;
        trend: "down" 下跌背驰情形(一买抄底) / "up" 上涨背驰情形
            (一卖逃顶, 镜像: 距 GG 的回落空间)。

    返回:
        float: 保证空间占 DD(或 GG)的比例——
            trend="down": (DD - price) / DD, 价格越低于 DD 越大,
                为正即定理保证的反弹幅度;
            trend="up":   (price - GG) / GG;
        价格已在保证位内侧(无保证空间)时为负值, 比例无定义
        (DD<=0 或 GG<=0)时返回 None。
    """
    _, _, gg, dd = _center_bounds(center)
    p = float(price)
    if trend == "down":
        if dd <= 0.0:
            return None
        return (dd - p) / dd
    if trend == "up":
        if gg <= 0.0:
            return None
        return (p - gg) / gg
    raise ValueError("trend 必须为 'down' 或 'up', 实际: %r" % (trend,))
