# -*- coding: utf-8 -*-
"""
chan.bs —— 兼容的笔级三类买卖候选(基于笔级中枢)

参考导航（维护者私有工作区）: doc/缠论知识库/05-三类买卖点.md
理论最终依据为 108 课原文；原文核验与覆盖状态见实现计划 §6。

  第一类买点: 下跌趋势背驰点(最后一个中枢 DD 之下的背驰段终点);
  第二类买点: 第一类买点后首次反弹再回试的结束点(允许低于一买);
  第三类买点: 次级别向上离开中枢后回抽, 低点不破 ZG;
  卖点镜像。

  此处取笔级相邻两笔作为结构候选, 不证明中阴状态。
  课101允许弱二买低于一买; 已确认次级走势的新条件入口见
  chan.second.find_second_points。笔级简化入口不把单笔
  自动视为已完成次级走势, 也不提供真实确认时间。

  本模块输出"信号事件"列表, 每个事件含类型、时间、价格、依据。

设计约定:
    - 一买/一卖事件由 bc.find_trend_bc 的候选列表注入(trend_bc 参数);
      即便上层策略禁用一买开仓, 也应传入 trend_bc——二买/二卖由
      一买/一卖派生, "禁用一买"不等于"不计算一买";
    - 三买/三卖事件携带力度比与中枢边界字段(zs_zd/zs_zg 等),
      供 chan.cross30 做 30 分钟跨级别确认。

兼容: Python 3.6。
"""

from __future__ import print_function

from fractions import Fraction
from typing import Any, Dict, List, Optional


def _after_formation(bis, zs):
    """课20、61：首三笔构成中枢，独立离开最早从第四笔开始。

    以同一笔序列的中枢起点定位，不用随延伸变化的 end_dt。
    窗口缺失起笔时无法确认首次离开和回试，不补猜三类点。
    """
    start = str(zs.start_dt)
    previous = None
    count = 0
    for bi in bis:
        if previous is None:
            if str(bi.start_dt) != start:
                continue
        elif (previous.end_dt != bi.start_dt or previous.end_value != bi.start_value
              or previous.direction == bi.direction):
            return  # 缺失中间笔就不能推断首次回试
        count += 1
        if count > 3:
            yield bi
        previous = bi


def _anchored_points(bis, anchor, index):
    """课17、101：只消费锚点后紧接的反向笔和回试笔，不跨过失败回试。

    弱二类按回试端点与锚点的原价比较。真实次级走势完成及中阴上下文
    另见 find_second_points。
    """
    buy = anchor["direction"] == "down"
    price = anchor["price"]
    trend = "下跌" if buy else "上涨"
    points = [{"type": 1, "dt": anchor["dt"], "price": price,
               "basis": trend + "趋势背驰({0})".format(anchor["note"]),
               "zs_idx": anchor.get("zs_idx")}]
    if index is None or index + 2 >= len(bis):
        return points
    origin, first, pull = bis[index:index+3]
    if (origin.direction != anchor["direction"] or origin.end_value != price
            or first.direction != ("up" if buy else "down")
            or pull.direction != anchor["direction"]
            or origin.end_dt != first.start_dt or price != first.start_value
            or first.end_dt != pull.start_dt or first.end_value != pull.start_value):
        return points
    weak = pull.end_value < price if buy else pull.end_value > price
    if weak:
        basis = "首次回调低于一买，弱二买候选" if buy else "首次反弹高于一卖，弱二卖候选"
    else:
        basis = "一买后第一次回调不破前低" if buy else "一卖后第一次反弹不破前高"
    points.append({"type": 2, "dt": str(pull.end_dt), "price": pull.end_value,
                   "basis": basis, "weak": weak,
                   "zs_idx": anchor.get("zs_idx"), "anchor_dt": anchor["dt"],
                   ("b1_price" if buy else "s1_price"): round(price, 4)})
    return points


def _first_anchor_points(bis, trend_bc, direction):
    """保留直接调用时取首个同向锚点的约定。"""
    for anchor in trend_bc or ():
        if anchor.get("direction") == direction:
            index = next((i for i, bi in enumerate(bis)
                          if str(bi.end_dt) == str(anchor["dt"])), None)
            return _anchored_points(bis, anchor, index)
    return []


def _third_points(bis, zss, min_power_ratio=0):
    """课20、61：同一中枢双向共用首次成立的离开与回试，之后才筛力度。"""
    for zi, zs in enumerate(zss):
        tail = _after_formation(bis, zs)
        leave = next(tail, None)
        for pull in tail:
            # 课18定理三：已完全脱离核心的笔不能再从旧枢发起离开。
            if leave.low > zs.zg or leave.high < zs.zd:
                break
            up = leave.direction == "up"
            if up:
                holds = leave.end_value > zs.zg and pull.low >= zs.zg
            else:
                holds = leave.end_value < zs.zd and pull.high <= zs.zd
            if holds:
                # 比较涨跌幅的比值，按输入十进制价比较，显示舍入不参与判定。
                a, b, c = (Fraction(str(v)) for v in
                           (leave.start_value, leave.end_value, pull.end_value))
                ratio = abs((b - a) * b / ((c - b) * a)) if a and b and c != b else None
                if min_power_ratio is None:
                    if ratio is None or ratio <= 1:
                        break
                elif min_power_ratio and (ratio is None or ratio < Fraction(str(min_power_ratio))):
                    break
                yield up, {"type": 3, "dt": str(pull.end_dt), "price": pull.end_value,
                           "basis": "中枢[{0:.2f},{1:.2f}]{2}".format(
                               zs.zd, zs.zg, "向上离开后回抽不破ZG" if up
                               else "向下离开后回抽不升破ZD"),
                           "zs_idx": zi,
                           "power_ratio": round(float(ratio), 2) if ratio is not None else None,
                           "zs_zd": round(zs.zd, 4), "zs_zg": round(zs.zg, 4),
                           "pull_start_dt": str(pull.start_dt), "pull_end_dt": str(pull.end_dt),
                           "pull_start": round(pull.start_value, 4), "pull_end": round(pull.end_value, 4)}
                break
            leave = pull


def find_buy_points(bis: List[Any], zss: List[Any],
                    trend_bc: Optional[List[Dict[str, Any]]] = None,
                    min_power_ratio: Optional[float] = None) -> List[Dict[str, Any]]:
    """三类买点识别(基于笔列表与笔级中枢)

    参数:
        bis: 笔列表(chan.bi.find_bis 输出)。
        zss: 中枢列表(通常由 find_zs(bis) 生成, 笔级中枢)。
        trend_bc: 趋势底背驰候选列表(可选, 来自 bc.find_trend_bc)。
            不传则只产生第三类买点(一买/二买需要背驰候选作为锚)。
        min_power_ratio: 三买力度过滤下限(离开笔涨幅 / 回抽笔跌幅)。
            None = 保持默认行为(比值必须 > 1.0, 即回拉力度小于离开力度);
            0 只按结构判定。其他数值 n 要求未舍入比值 >= n。

    返回:
        list of dict, 按判定顺序, 每项:
            type: 1 / 2 / 3(一买 / 二买 / 三买);
            dt / price: 信号时间与价格;
            basis: 人类可读的判定依据;
            zs_idx: 依据中枢在 zss 中的下标;
            power_ratio: 三买的离开/回抽力度比(二买无此键);
            二买事件额外携带 weak(是否低于一买)、anchor_dt(一买端点)与 b1_price(一买低点);
            三买事件额外携带 zs_zd / zs_zg / pull_start_dt / pull_end_dt /
            pull_start / pull_end(中枢上下沿与回抽笔端点, 供跨级别确认)。

    规则:
        - 三买: 首三笔形成中枢后，向上离开中枢(笔终点 > ZG)后的第一根回抽笔, 低点不破
          ZG, 且离开力度大于回拉力度(或满足 min_power_ratio); 每个中枢
          只判定第一次回抽;
        - 一买: trend_bc 中第一个 direction='down' 的背驰候选;
        - 二买: 一买事件之后, 紧接的向上笔及其回抽笔结束点, 低于一买标弱。
    """
    out = [point for up, point in _third_points(bis, zss, min_power_ratio) if up]
    out.extend(_first_anchor_points(bis, trend_bc, "down"))
    return out


def find_sell_points(bis: List[Any], zss: List[Any],
                     trend_bc: Optional[List[Dict[str, Any]]] = None,
                     min_power_ratio: Optional[float] = None) -> List[Dict[str, Any]]:
    """三类卖点识别(镜像)

    参数与返回结构同 find_buy_points, 方向取反:
        - 三卖: 首三笔形成中枢后，向下离开中枢(笔终点 < ZD)后的第一根回抽笔, 高点不升破
          ZD, 且离开力度大于回拉力度(或满足 min_power_ratio);
        - 一卖: trend_bc 中第一个 direction='up' 的背驰候选;
        - 二卖: 一卖事件之后, 紧接的向下笔及其回抽笔结束点, 高于一卖标弱;
          事件额外携带 weak、anchor_dt(一卖端点)与 s1_price(一卖高点)。
    """
    out = [point for up, point in _third_points(bis, zss, min_power_ratio) if not up]
    out.extend(_first_anchor_points(bis, trend_bc, "up"))
    return out
