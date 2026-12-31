# -*- coding: utf-8 -*-
"""自动趋势一类候选(课24/27/101), 保守完成确认与MACD辅助证据。

课24、27: B把双线拉回零轴附近。C完成时同方向柱面积小于A,
或黄白线再沿原方向运动而不创新极值。A取末两中枢连接段、C取最后离开段;
课27排除单中枢盘整背驰。输入为真实已完成的相邻次级走势, 先用
confirm_level_up生成完成趋势; 不能把单笔、末段或历史端点当确认。
只覆盖能从f2追溯所有相邻中枢波动严格同向分离及同向连接/离开段的
保守子集。输出method=macd_area或macd_lines, 是辅助候选, 不是严格背驰证明。
"""
from collections import namedtuple
import json

from chan.availability import _available_bars
from chan.bars import _bar_time, validate_bars
from chan.bc import _positive_area, macd_series
from chan.completion import _visible_units, confirm_level_up
from chan.recurse import _level_up_traced
from chan.second import ConfirmedCenter, _price, _time
from chan._series import _finite_number


class FirstPoint(namedtuple('FirstPointBase',
                           'point_id kind level sub_level dt price confirmed_dt '
                           'trend_id center reference_ids leave_ids '
                           'reference_area leave_area zero_axis_ratio method')):
    """自动MACD辅助一类候选及组成证据; center为原趋势最后中枢。

    dt为已完成离开段端点; confirmed_dt取趋势完成与价格证据最晚
    到达时刻。下游自动上下文沿用候选性质, 不赋予交易许可。
    """
    __slots__ = ()

    def to_dict(self):
        out = dict(self._asdict())
        for key in ('dt', 'confirmed_dt'):
            out[key] = str(out[key])
        out['center'] = dict(self.center._asdict())
        out['center']['confirmed_dt'] = str(self.center.confirmed_dt)
        return out


class FirstPointScan(namedtuple('FirstPointScanBase', 'points exclusions completed_types')):
    """辅助扫描结果; exclusions保存完成走势身份和未输出候选的首个原因。

    原因可表示非趋势、不足以判定或当前辅助筛选未通过, 不是严格
    接口的rejected状态。未完成类型不进exclusions; 空列表不证明
    全部理论分支均已判定。points中的method保留辅助方法来源。
    """
    __slots__ = ()

    def to_dict(self):
        """转 dict(存档/序列化用, 0.13.1)。

        points 逐项 FirstPoint.to_dict; exclusions 每项
        (move_id, 原因码) 转 [身份, 原因码] 列表; completed_types
        原样。字段键集为冻结契约, 后续版本不增删改名。
        """
        return {
            'points': [point.to_dict() for point in self.points],
            'exclusions': [[identity, reason]
                           for identity, reason in self.exclusions],
            'completed_types': self.completed_types,
        }


def find_first_points(units, bars, as_of, level, zero_axis_ratio=0.005):
    """自动MACD辅助一类候选列表, 完整契约见scan_first_points。"""
    return scan_first_points(units, bars, as_of, level, zero_axis_ratio).points


def _net(unit):
    return ('up' if unit.end_price > unit.start_price else
            'down' if unit.end_price < unit.start_price else None)


def _tail(units, span, direction):
    """中枢最后反向回试结束为比较边界, 不把跨沿离开腿归入B。"""
    a, formed, extended = span
    opposite = 'down' if direction == 'up' else 'up'
    for i in range(extended, formed-1, -1):
        if _net(units[i]) == opposite:
            return i
    return None


def check_leave_third(leave, kind):
    """c内末中枢次级别三类买卖点判定(课37; 课20三类口径)。

    c由末中枢最后回抽之后的单元组成(_tail保证末中枢覆盖区间内
    其后无反向单元), c内反向单元不与末中枢区间重叠(重叠则该单元
    延伸覆盖或触发提前完成切分), 其前一单元端点必在区间外, 故
    恰构成"离开结束于区间外+首次回试不重回"的三类结构, 触沿不
    发生。返回c是否含三类回试。
    """
    opposite = 'down' if kind == 'up' else 'up'
    for unit in leave:
        if _net(unit) == opposite:
            return True
    return False


def _new_extreme_state(leave, kind, prior):
    """新极值条件(课37/61): c极值超越先验极值为made, c端点即
    极值为at_endpoint; 端点非极值时单元级数据不能定位极值发生
    时刻, 由调用方登记待判, 不把净端点叫背驰极值。
    """
    price = _price(leave[-1].end_price)
    if kind == 'up':
        extreme = max(_price(u.high) for u in leave)
        return extreme > max(_price(u.high) for u in prior), price == extreme
    extreme = min(_price(u.low) for u in leave)
    return extreme < min(_price(u.low) for u in prior), price == extreme


def _trend_waves(units, spans, direction):
    """课18、20、37：逐对核实整段趋势，末两枢的回试边界另供力度比较。

    至少两个同级中枢。沿用各枢起点至最后反向回试的波动范围，
    排除跨沿连接段。触及也算重叠。只有末两枢需要回试边界定位比较段。
    """
    ends = [_tail(units, span, direction) for span in spans]
    if len(ends) < 2 or None in ends[-2:]:
        return None
    ranges = []
    for span, end in zip(spans, ends):
        # 前序中枢若形成后未见反向回试，仍有形成三单元的实际波动。
        if end is None:
            end = span[1]
        wave = units[span[0]:end+1]
        ranges.append((min(u.low for u in wave), max(u.high for u in wave)))
    separated = all(low > prev_high if direction == 'up' else high < prev_low
                    for (prev_low, prev_high), (low, high) in zip(ranges, ranges[1:]))
    return ends[-2], ends[-1], separated


def _lines_hold(dif, dea, sign, a, b, pull, c0, c1):
    """课27：回零后双线再次同向运行，均未超过A段各自极值。

    方向归一后比较 (start,end] 的最大值。C须回到原方向一侧且超过
    B回零时的同线读数，排除零线走平或仅沿用B段残值的情形。
    """
    for line in (dif, dea):
        prev = max(sign * v for v in line[a+1:b+1])
        current = max(sign * v for v in line[c0+1:c1+1])
        if not max(0, sign * line[pull]) < current <= prev:
            return False
    return True


def scan_first_points(units, bars, as_of, level, zero_axis_ratio=0.005):
    """从已确认次级类型自动构造MACD辅助一类候选, 买卖镜像。

    units与confirm_level_up同契约。bars须标准OHLCV且有closed_dt和
    available_dt, dt与走势端点精确对应、价格坐标一致。仅消费已到达
    连续前缀; 固定EMA从所给历史首根起算, 不猜供应历史版本。
    零轴“附近”量化为同一B行情上max(abs(DIF),abs(DEA))/close
    <=zero_axis_ratio(默认0.5%, 可配置, 原文没有数值)。A/C面积用
    同方向柱的正幅值用math.fsum求和, 区间(start,end], 共用端点不重复计数。
    对已计算浮点柱保留小项贡献，不随内置sum的解释器版本改变。
    完成趋势、中枢波动严格分离、同向比较段及B回零为前提。
    课37要求离开段含末枢三类回试并刷新本趋势极值。
    优先记录同向正面积减弱(macd_area)。否则按课27比较双线各自
    极值(macd_lines)，两条线都须满足，等值算未创新极值。
    端点不在行情显式报错。走势极值不要求等于
    对应行情close; 同标的/复权坐标由调用方保证。

    zero_axis_ratio入参为筛选阈值; FirstPoint同名字段记录B区间
    实测的最小双线幅值/收盘价, 不是把阈值原样回传。exclusions
    包含待补证原因, 不可统一解释为严格背驰被否决。
    """
    ratio = _finite_number(zero_axis_ratio)
    if ratio is None or ratio < 0:
        raise ValueError('zero_axis_ratio须为有限非负数')
    visible, time_kind = _visible_units(units, as_of, level)
    rows = _available_bars(bars, as_of)
    # 迟到的历史缺口不能改变此前EMA; 须由调用方提交新的输入版本。
    if any(a is not b for a, b in zip(rows, bars[:len(rows)])):
        raise ValueError('可见行情须为连续前缀, 不允许跳过迟到历史行')
    validate_bars(rows)
    if not rows or not visible:
        return FirstPointScan([], (), 0)
    for a, b in zip(rows, rows[1:]):
        if _time(a['available_dt'], time_kind) > _time(b['available_dt'], time_kind):
            raise ValueError('行情到达时间须按序非递减')
    dt_map = {row['dt']: i for i, row in enumerate(rows)}
    dif, dea, hist = macd_series(rows)
    out, excluded = [], []
    completed = confirm_level_up(visible, as_of, level)
    for trend in completed:
        if trend.kind not in ('up', 'down'):
            excluded.append((trend.move_id, 'not_trend'))
            continue
        prefix = [u for u in visible if u.move_id in trend.evidence_ids]
        decomposed, traces = _level_up_traced(prefix)
        pair = next((m, spans) for m, spans in zip(decomposed, traces)
                    if m.complete and m.start_dt == trend.start_dt)
        move, spans = pair
        last = spans[-1]
        waves = _trend_waves(prefix, spans, trend.kind)
        if waves is None:
            excluded.append((trend.move_id, 'no_comparable_center_tail'))
            continue
        prev_end, last_end, separated = waves
        reference = prefix[prev_end+1:last[0]]
        leave = prefix[last_end+1:move.seg_end+1]
        if not reference or not leave or _net(reference[0]) != trend.kind:
            excluded.append((trend.move_id, 'no_directional_compare_legs'))
            continue
        c = prefix[last[0]:last_end+1]
        up = trend.kind == 'up'
        if not separated:
            excluded.append((trend.move_id, 'center_waves_overlap'))
            continue
        prior = prefix[move.seg_start:last_end+1]
        made, at_endpoint = _new_extreme_state(leave, trend.kind, prior)
        if not made:
            excluded.append((trend.move_id, 'no_new_extreme'))
            continue
        if not at_endpoint:
            excluded.append((trend.move_id, 'internal_extreme_time_unknown'))
            continue  # 内部极值不猜发生时刻, 不把净端点叫背驰极值。
        if _net(leave[-1]) != trend.kind:
            excluded.append((trend.move_id, 'no_directional_compare_legs'))
            continue
        if not check_leave_third(leave, trend.kind):
            excluded.append((trend.move_id, 'no_third_point_in_leave'))
            continue
        price = _price(leave[-1].end_price)
        boundaries = [reference[0].start_dt, reference[-1].end_dt,
                      c[0].start_dt, c[-1].end_dt, leave[0].start_dt, leave[-1].end_dt]
        if any(_time(dt, time_kind) > _time(rows[-1]['dt'], time_kind) for dt in boundaries):
            excluded.append((trend.move_id, 'waiting_price_evidence'))
            continue  # 结构先到、末端行情尚未到达, 等待价格证据。
        if any(dt not in dt_map for dt in boundaries):
            raise ValueError('比较段与中枢端点须有精确行情, 不近似匹配')
        a, b, z0, z1, c0, c1 = [dt_map[dt] for dt in boundaries]
        sign = 1 if up else -1
        area_a = _positive_area(hist[a+1:b+1], sign)
        area_c = _positive_area(hist[c0+1:c1+1], sign)
        zero, pull = min((max(abs(float(dif[i])), abs(float(dea[i])))/rows[i]['close'], i)
                         for i in range(z0, z1+1))
        if 0 < area_c < area_a:
            method = 'macd_area'
        elif _lines_hold(dif, dea, sign, a, b, pull, c0, c1):
            method = 'macd_lines'
        else:
            excluded.append((trend.move_id, 'area_not_positive_and_weaker'))
            continue
        if zero > ratio:
            excluded.append((trend.move_id, 'no_zero_axis_pull'))
            continue
        formed = prefix[last[1]].confirmed_dt
        center = ConfirmedCenter(json.dumps([level, prefix[last[0]].move_id],
                    ensure_ascii=False, separators=(',', ':')), level,
                    trend.centers[-1][0], trend.centers[-1][1], formed)
        known = max([trend.confirmed_dt]+[r['available_dt'] for r in rows[:c1+1]],
                    key=lambda v: _time(v, time_kind))
        identity = json.dumps([level, trend.move_id, 'first'], ensure_ascii=False, separators=(',', ':'))
        out.append(FirstPoint(identity, 'sell1' if up else 'buy1', level,
                             visible[0].level, leave[-1].end_dt, price, known,
                             trend.move_id, center, tuple(u.move_id for u in reference),
                             tuple(u.move_id for u in leave), area_a, area_c, zero, method))
    return FirstPointScan(out, tuple(excluded), len(completed))
