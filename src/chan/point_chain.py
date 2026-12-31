# -*- coding: utf-8 -*-
"""一类点后的因果中枢与二/三类点组合(课18/101/108)。

课101的二三合一使用原趋势最后中枢; 课108底部完成使用该一买
引发的中枢。这里分别保留previous_center和causal_center, 不将时间
最近的任意中枢指派给点位。引发中枢取锚点起连续已完成次级走势
中首次三段交集, 形成边界和身份冻结; 后续扩展不回写此中枢。课38延伸结束须回试全段不触核心，
单独的课20守沿价格条件允许相等。
不处理更大级别中枢重组的身份继承, 不自动证明基础走势的真实性。
"""
from collections import namedtuple
from chan._intervals import _find_center, _range3
import json

from chan.bars import _bar_time
from chan.bottom import FormationEvent, formation_state
from chan.completion import _visible_units
from chan.first import FirstPoint, find_first_points
from chan.second import (ConfirmedCenter, ConfirmedMove, SecondPointContext,
                         _price, _text, _time, find_second_points)
from chan.third import ThirdPointContext, _first_third


class PointContext(namedtuple('PointContextBase',
                             'first_point second_context previous_center causal_center')):
    """同一轮反转的两个中枢身份; causal_center未形成时为None。"""
    __slots__ = ()


class PointChain(namedtuple('PointChainBase', 'first_points contexts second_points third_points formations unresolved_move_ids')):
    """组合结果; unresolved_move_ids为不可表达方向的平端点类型。

    平端点前的已确认点保留, 本轮其后的有向条件等待, 不跳段拼接。
    自动一类点继续保留MACD辅助候选性质。二/三类点以context_id
    回溯first_points的point_id/method; formations与contexts同序
    对应, 经该上下文的一类候选核对来源。不能只凭kind或phase
    把整链改称严格理论证明。
    """
    __slots__ = ()

    def to_dict(self):
        """转 dict(存档/序列化用, 0.13.1)。

        嵌套对象逐项转 dict: 一/二/三类点用各自 to_dict;
        contexts 拆为 first_point/second_context/previous_center/
        causal_center 四键(中枢为 None 保持 None); formations 逐项
        FormationState.to_dict; unresolved_move_ids 转 list。
        字段键集为冻结契约, 后续版本不增删改名。
        """
        return {
            'first_points': [point.to_dict() for point in self.first_points],
            'contexts': [_context_dict(context) for context in self.contexts],
            'second_points': [point.to_dict() for point in self.second_points],
            'third_points': [point.to_dict() for point in self.third_points],
            'formations': [state.to_dict() for state in self.formations],
            'unresolved_move_ids': list(self.unresolved_move_ids),
        }


def _center_dict(center):
    """ConfirmedCenter 转 dict; None 保持 None(0.13.1)。"""
    if center is None:
        return None
    out = dict(center._asdict())
    out['confirmed_dt'] = str(out['confirmed_dt'])
    return out


def _context_dict(context):
    """PointContext 四键嵌套转 dict; 时间字段统一 str()(0.13.1)。"""
    second = dict(context.second_context._asdict())
    for key in ('anchor_dt', 'confirmed_dt', 'ended_dt'):
        second[key] = None if second[key] is None else str(second[key])
    return {
        'first_point': context.first_point.to_dict(),
        'second_context': second,
        'previous_center': _center_dict(context.previous_center),
        'causal_center': _center_dict(context.causal_center),
    }


def _moves(units):
    """不丢平端点走势; 二三类有向接口无法表达则明确报错。"""
    return [u if isinstance(u, ConfirmedMove) else u.to_confirmed_move() for u in units]


def _directed_prefix(units, anchor):
    """每轮锚点以后遇首个平端点就停止, 不能删掉该段串接两侧。"""
    out = []
    for u in units:
        if u.start_dt < anchor:
            continue
        if u.start_price == u.end_price:
            break
        out.append(u)
    return _moves(out)


def first_point_contexts(units, first_points, as_of, level):
    """自动关联原趋势末中枢、反转锚点与锚点后首次形成中枢。

    只接受FirstPoint及确认次级类型。锚点须与反转首走势起点价格/
    时间一致; 可见末段已跨过锚点时拒绝混用输入版本。每轮身份取
    point_id, 不使用数组下标。形成时间为三段
    证据最晚确认时间, 不使用第三段端点; 未来点位/价格不读取。
    """
    visible, kind = _visible_units(units, as_of, level)
    cutoff, _ = _bar_time(as_of)
    if not isinstance(first_points, (list, tuple)):
        raise TypeError('first_points须为list或tuple')
    out, ids = [], set()
    for point in first_points:
        if not isinstance(point, FirstPoint):
            raise ValueError('点位须为FirstPoint')
        known = _time(point.confirmed_dt, kind)
        if known > cutoff:
            continue
        _text(point.point_id)
        if point.point_id in ids:
            raise ValueError('可见点位身份不能重复')
        ids.add(point.point_id)
        if point.kind not in ('buy1', 'sell1') or point.level != level or (
                visible and point.sub_level != visible[0].level):
            raise ValueError('一类点类型和相邻级别须匹配输入')
        anchor = _time(point.dt, kind)
        price = _price(point.price)
        if anchor > known:
            raise ValueError('点位确认不能早于端点')
        previous = point.center
        if not isinstance(previous, ConfirmedCenter) or previous.level != level:
            raise ValueError('原趋势中枢级别须匹配')
        _text(previous.center_id)
        if not _price(previous.zd) <= _price(previous.zg) or _time(previous.confirmed_dt, kind) > known:
            raise ValueError('原趋势中枢须已形成且ZD<=ZG')
        post = [u for u in visible if _time(u.start_dt, kind) >= anchor]
        if not post and visible and _time(visible[-1].end_dt, kind) > anchor:
            raise ValueError('反转锚点不能位于已确认走势内部')
        causal = None
        if post:
            if post[0].start_dt != point.dt or post[0].start_price != price:
                raise ValueError('不能跳过锚点后未接线走势或使用不一致价格')
            for i in range(len(post)-2):
                triple = post[i:i+3]
                zd, zg = _range3(post, i)
                if zd <= zg:  # 课35：首个交集可以是单点。
                    identity = json.dumps([level, point.point_id, triple[0].move_id],
                                          ensure_ascii=False, separators=(',', ':'))
                    causal = ConfirmedCenter(identity, level, zd, zg,
                                             max([u.confirmed_dt for u in triple]+[point.confirmed_dt],
                                                 key=lambda v: _time(v, kind)))
                    break
        second = SecondPointContext(point.point_id, 'buy' if point.kind == 'buy1' else 'sell',
                                    level, point.sub_level, point.dt, price, point.confirmed_dt)
        out.append(PointContext(point, second, previous, causal))
    return out


def _formation_third(moves, context, kind):
    """课38、61、108：成枢三段之后首次不回核心，按最晚证据结束构造。"""
    center = context.causal_center
    if center is None:
        return []
    first = _find_center(moves, 0)
    if first is None:
        return []  # 有向前缀被平端点截断。
    p = context.first_point
    ctx = ThirdPointContext(p.point_id, p.level, p.sub_level, center)
    start = _time(moves[first + 2].end_dt, kind)
    third = _first_third(moves[first + 3:], ctx, kind, start, allow_touch=False)
    return [third] if third is not None else []


def _handover_dt(points, point):
    """同侧后继一类点的最早确认时刻; 课101新锚点接管中阴的移交点。

    只认锚点时间更晚的同类一类点, 取其确认时刻最早者; 跨侧移交与
    同锚点并存保持显式待判, 不自动停发。返回None表示尚无移交。
    """
    out = None
    for other in points:
        if other.kind != point.kind or not point.dt < other.dt:
            continue
        if out is None or other.confirmed_dt < out:
            out = other.confirmed_dt
    return out


def analyze_point_chain(units, bars, as_of, level, zero_axis_ratio=0.005):
    """自动一类候选→上下文→二三类条件→底/顶构造的薄组合入口。

    基础类型由调用方声明; level是递归相邻名, 不推断分钟周期。
    一类由MACD辅助法产生, 因果中枢由确认次级前缀形成。三类输出
    使用一买/一卖后首次中枢; 二三合一另用原趋势中枢。未知中枢时
    底/顶保持构造中; 更大级别重组身份继承不在本入口中。
    新一类开启新轮次; 同侧后继一类点确认后旧轮中阴被新锚点接管
    (移交), 其二类点停发, 已确认点位不回写; 三类点与构造判定独立
    继续(课101中阴结束后只剩三类点)。
    输出的buy2/sell2、三类点及completed/failed是给定辅助锚点下的
    条件与构造状态, 不升级上游一类候选的证据性质; 力度来源保留
    在对应context.first_point.method, 不新增严格证明。
    """
    points = find_first_points(units, bars, as_of, level, zero_axis_ratio)
    contexts = first_point_contexts(units, points, as_of, level)
    visible, kind = _visible_units(units, as_of, level)
    thirds, second_points, formations, adjusted = [], [], [], []
    for c in contexts:
        p = c.first_point
        moves = _directed_prefix(visible, p.dt)
        related = _formation_third(moves, c, kind)
        thirds.extend(related)
        event = FormationEvent(p.kind, p.confirmed_dt, level,
                               c.causal_center.center_id if c.causal_center else None)
        events = [FormationEvent(t.kind, t.confirmed_dt, t.level, t.center_id)
                  for t in related]
        state = formation_state(event, event.center_id, events, as_of)
        formations.append(state)
        ended = state.end_dt
        handover = _handover_dt(points, p)
        if handover is not None and handover < p.confirmed_dt:
            handover = p.confirmed_dt  # 退化到达序: 移交不早于本轮可见。
        if handover is not None and (ended is None or _time(handover, kind) < _time(ended, kind)):
            ended = handover  # 课101: 回升/回落中阴被新锚点接管后停发二类点。
        second = c.second_context._replace(ended_dt=ended)
        adjusted.append(c._replace(second_context=second))
        centers = {}
        if c.previous_center.confirmed_dt <= p.dt:
            centers[p.point_id] = c.previous_center
        second_points.extend(find_second_points(moves, [second], as_of, centers=centers))
    unresolved = tuple(u.move_id for u in visible if u.start_price == u.end_price)
    return PointChain(points, adjusted, second_points, thirds, formations, unresolved)
