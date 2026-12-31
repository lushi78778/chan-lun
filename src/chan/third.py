# -*- coding: utf-8 -*-
"""已确认次级走势的三类点条件接口(课20, 与课101二三合一配合)。

课20: 次级走势向上离开中枢后的首次回试低点不破ZG是三买; 向下
离开后的首次回抽高点不升破ZD是三卖。必须是第一次, 不设力度比。
走势完成需要更低级别证据(课20末段实例), 不以一笔替代次级走势。
本模块消费外部已确认走势, 不从K线自动推断完成、级别或因果关系。
"""
from collections import namedtuple

from chan._intervals import _overlap_center
from chan.bars import _bar_time
from chan.second import ConfirmedCenter, _move_groups, _price, _text, _time


class ThirdPointContext(namedtuple('ThirdPointContextBase',
                                  'context_id level sub_level center')):
    """一个因果中枢的完整后续次级走势上下文; center须为ConfirmedCenter。

    level与center.level相同, sub_level是调用方明确指定的相邻下级。
    moves必须包含自中枢形成起的完整可见后续走势, 不截取第二次回试
    冒充首次。保守口径要求中枢确认时间不晚于离开走势起点; 若调用方
    只能提供更晚确认信息, 本接口不追认该次离开。一个中枢至多一事件。
    """
    __slots__ = ()


class ThirdPoint(namedtuple('ThirdPointBase',
                           'kind context_id center_id level dt price confirmed_dt leave_move_id pull_move_id')):
    """dt为回试端点, confirmed_dt为全部条件证据的最晚可用时间。

    身份口径(0.13.1 成文): 事件由 (context_id, leave_move_id,
    pull_move_id) 唯一区分; center_id 为所属因果中枢身份, 与
    context_id 分属两套身份体系(一个中枢至多一事件, 两者都不可
    省略), 不可互相替代或混用。
    """
    __slots__ = ()

    def to_dict(self):
        out=dict(self._asdict())
        for key in ['dt','confirmed_dt']:
            out[key]=str(out[key])
        return out


def _endpoints(move):
    # 已确认走势用端点价，笔和线段用端点值。MoveType.direction 只是进入方向。
    return (getattr(move, 'start_price', getattr(move, 'start_value', None)),
            getattr(move, 'end_price', getattr(move, 'end_value', None)))


def _departure_side(leave, center):
    """课20、61：离开段与核心相交，净方向与越沿端点一致。"""
    start, end = _endpoints(leave)
    if start is None or end is None or not _overlap_center(leave, center):
        return None
    if start < end and end > center[1]:
        return 'up'
    if start > end and end < center[0]:
        return 'down'
    return None


def _holds_return(leave, pull, center, side, allow_touch):
    """课20守沿条件含等号。课38延伸结束另要求回试与闭区间无交集。"""
    start, end = _endpoints(pull)
    if (side is None or start is None or end is None or start != _endpoints(leave)[1]
            or getattr(leave, 'end_dt', None) != getattr(pull, 'start_dt', None)):
        return False
    if side == 'up':
        return end < start and (pull.low >= center[1] if allow_touch else pull.low > center[1])
    return end > start and (pull.high <= center[0] if allow_touch else pull.high < center[0])


def _third_side(leave, pull, bounds, structural):
    """课20、37、61：同一中枢的相邻离开和回试。结构结束须严格脱离。"""
    side = _departure_side(leave, bounds)
    if _holds_return(leave, pull, bounds, side, allow_touch=not structural):
        return side
    return None


def check_leave_third(leave, kind, bounds):
    """课37的 c 始于末枢形成后的离开，首个全段脱离单元须为独立回试。

    课61的成枢三段由调用方从 c 中排除。此前仍与核心相交的单元
    可以穿出边界，首个全段脱离单元只能和紧邻前段配对。
    """
    for i, pull in enumerate(leave):
        if not _overlap_center(pull, bounds):
            return i > 0 and _third_side(leave[i-1], pull, bounds, structural=True) == kind
    return False


def find_third_points(moves, contexts, as_of):
    """按观察时点判定首离开/首回试, 上下镜像且触沿允许(课20)。

    moves是ConfirmedMove序列, 校验规则与find_second_points一致。
    未来确认的价格/中枢边界不读取。离开走势整体经过中枢区间且
    结束于ZG上/ ZD下; 紧邻首个相反方向走势的整个区间守沿才成立。
    首回试破沿后本次离开失败, 不跳过首回试挑选第二次; 重新进中枢
    后发生新的离开可以重新检查。已成立后不重复发同一中枢事件。
    从中枢可见起到首个成立点, 已覆盖的相邻走势须时间与端点价连续;
    排除更早尝试所用的走势也计入新离开成立的确认时间。
    不使用未来扩展后的中枢边界; 缺级别邻接/完成证据不能自动补齐。
    """
    cutoff, kind=_bar_time(as_of)
    groups=_move_groups(moves,cutoff,kind)
    out,ids,centers=[],set(),set()
    for context in contexts:
        if not isinstance(context,ThirdPointContext) or not isinstance(context.center,ConfirmedCenter):
            raise ValueError('须ThirdPointContext及ConfirmedCenter')
        center=context.center
        known=_time(center.confirmed_dt,kind)
        if known>cutoff:
            continue
        for value in [context.context_id,context.level,context.sub_level,center.center_id]:
            _text(value)
        if context.context_id in ids or center.center_id in centers:
            raise ValueError('可见上下文和中枢身份须唯一')
        ids.add(context.context_id);centers.add(center.center_id)
        if context.level!=center.level or context.level==context.sub_level:
            raise ValueError('目标级别须与中枢相同且不同于次级别')
        if not _price(center.zd)<=_price(center.zg):
            raise ValueError('中枢须ZD<=ZG')
        group=groups.get(context.sub_level,[])
        point = _first_third(group, context, kind, known, structural=False)
        if point is not None:
            out.append(point)
    return sorted(out,key=lambda point:_time(point.confirmed_dt,kind))


def _first_third(group, context, kind, start, structural):
    """调用方指定可核实的搜索起点，实际可用时间仍包含中枢确认证据。"""
    center = context.center
    bounds = (center.zd, center.zg)
    confirmed = center.confirmed_dt
    for leave, pull in zip(group, group[1:]):
        if _time(leave.end_dt, kind) >= start and (
                leave.end_dt != pull.start_dt or leave.end_price != pull.start_price):
            raise ValueError('中枢已知后的相邻走势时间和价格须连续')
        if _time(leave.start_dt, kind) < start:
            continue
        confirmed = max((confirmed, leave.confirmed_dt, pull.confirmed_dt),
                        key=lambda dt: _time(dt, kind))
        if structural and not _overlap_center(leave, bounds):
            # 已有完整成枢前史。首次整段脱离后，旧枢不能再借后续走势出点。
            break
        side = _third_side(leave, pull, bounds, structural)
        if side is not None:
            return ThirdPoint('buy3' if side == 'up' else 'sell3', context.context_id,
                              center.center_id, context.level, pull.end_dt, pull.end_price,
                              confirmed, leave.move_id, pull.move_id)
    return None
