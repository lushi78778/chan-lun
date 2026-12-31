# -*- coding: utf-8 -*-
"""内部价格区间运算, 供同级分解、级别递归与中阴状态机共用。

检查课18连续完成前缀和课20/35/38使用的闭区间交集, 不决定走势何时完成或中枢
是否延伸。各状态机保留自身理论口径; 端点触及统一算重叠。
输入单元只需具有 low/high 属性, 不依赖笔、线段或走势类型类。
"""

from typing import Any, List, Optional, Tuple


def _complete_prefix(units):
    """课18：未完成单元不能成枢或充当结束证据，也不能跳过它拼接后段。

    无完成字段的基础区间沿用调用方声明。这里不推断证据可见时间。
    """
    for i, unit in enumerate(units):
        if not getattr(unit, "complete", True) or getattr(unit, "kind", None) == "incomplete":
            return units[:i]
    return units


def _range3(units: List[Any], start: int) -> Tuple[float, float]:
    """三连续单元的交集边界 (最大低点, 最小高点)。

    调用方保证 start..start+2 存在; 下沿大于上沿表示无共同交集。
    """
    a, b, c = units[start], units[start + 1], units[start + 2]
    return max(a.low, b.low, c.low), min(a.high, b.high, c.high)


def _overlap3(units: List[Any], start: int) -> bool:
    """课 35/38 三连续单元是否共同重叠, 含单点交集。"""
    zd, zg = _range3(units, start)
    return zd <= zg  # 闭区间端点相等仍有交集。


def _first_nine_overlap(units: List[Any], start: int, stop: int,
                        previous_stop: int) -> Optional[int]:
    """在 [start, stop) 找首个连续九单元共同交集, 返回窗口起点。

    课69“所有都重合”的几何特例, 含单点。只筛重组候选, 不证明
    走势完成, 也不限制课35的一般递归。
    """
    # 此前已检查到 previous_stop（不含），只查末端新到达的窗口。
    for i in range(max(start, previous_stop - 8), stop - 8):
        window = units[i:i + 9]
        if max(u.low for u in window) <= min(u.high for u in window):
            return i
    return None


def _overlap_center(unit: Any, center: Tuple[float, float]) -> bool:
    """课 20 单元与中枢 [ZD,ZG] 是否重叠, 含端点触及。"""
    return not (unit.high < center[0] or unit.low > center[1])


def _find_center(units: List[Any], start: int) -> Optional[int]:
    """从 start 找最早三单元重叠组; 空输入或不足三单元返回 None。"""
    for index in range(start, len(units) - 2):
        if _overlap3(units, index):
            return index
    return None
