# -*- coding: utf-8 -*-
"""
chan.zs —— 中枢识别(线段重叠)、走势类型与中枢状态机

理论依据: doc/_extracted/课020.txt / 课069.txt / 课070.txt
          (导航: doc/缠论知识库/03-中枢与走势类型.md)

  中枢: 某级别走势类型中, 至少三个连续次级别走势类型(此处为线段)
        重叠的部分。
     前三个线段: ZG = min(三线段高点), ZD = max(三线段低点);
     (简化公式(课20): [max(a2,c2), min(a1,c1)], 用与中枢方向一致的
      第一、三线段区间重叠确定)
     课20“n 遍历中枢中所有 Zn”。GG/DD 只统计与首段同向的 Z 段高低点。
     笔、线段仅作给定级别的近似输入, 不自动证明其为完整次级别走势。

  中枢延伸(课18定理三、课20中心定理一): 连续交替输入下, 首三段
     A、B、C 中 A、C 是 Z 段。后续反向段可跨沿离开, 先不归入中枢;
     下一同向 Z 段回到或触及核心才确认延伸。完全脱离核心的回试
     参与新中枢搜索, 两中枢之间的连接段不计入任一中枢波动。
     extended_9 只记跨度。课69连续九段全部重合时提示重组候选,
     级别递归另按课35核对三个连续已完成走势类型及其交集。

  中枢新生(课20): 后续线段与中枢区间不重叠 -> 当前中枢完成, 开始
     构造新中枢。前后同级别中枢的方向关系由中枢中心定理二判定:
       后 GG < 前 DD  -> 下跌及其延续;
       后 DD > 前 GG  -> 上涨及其延续;
       区间不重叠但波动区间重叠(或区间自身重叠) -> 更大级别走势中枢。

  中枢扩展(课20/走势级别延续定理二): "更大级别缠中说禅走势中枢产生,
     当且仅当围绕连续两个同级别缠中说禅走势中枢产生的波动区间产生
     重叠"。扩展候选取前后中枢波动交集, 有独立连接段时优先取
     三者重叠。这是工程近似, 不据此确认高级别走势。

  中枢状态机(track_zs, 课70 当下判定): 中枢形成后理论上只有三种
     走势——1、三买后新同级别中枢; 2、三卖后新同级别中枢;
     3、中枢延伸, 或出现三买三卖后扩展成大级别中枢。track_zs
     逐段推进并输出事件流(form/extend/upgrade_9/complete/new),
     最后一个事件即"当下"状态。

find_zs 为鸭子类型: 传入线段(XD)列表得线段级中枢, 传入笔(BI)列表
得笔级中枢——两者都有 direction/high/low/start_dt/end_dt 接口。

兼容: Python 3.6。
"""

from __future__ import print_function

from typing import Any, Dict, List, Optional, Tuple

from chan._intervals import _first_nine_overlap, _range3


class ZS(object):
    """中枢对象

    属性:
        zd / zg: 中枢下沿 / 上沿(区间 [ZD, ZG] = 前三段重叠区间)。
        gg / dd: 普通中枢的 Z 段最高点 / 最低点(含已延伸的 Z 段)。
            扩展候选单独取两侧与已有连接区间的整体高低范围。
            注意: GG >= ZG, DD <= ZD; "破位"通常指价格离开 [DD, GG]
            之外, 而"中枢有效"指重叠区间 [ZD, ZG]。
        start_dt / end_dt: 首段起点 / 最近已纳入的 Z 段终点, 均非实际可见时刻。
        direction: 形成中枢的第一线段方向(记录中枢的"来源方向")。
        xd_count: 首段至最近确认的 Z 段的总段数(含其间反向段)。
            扩展候选则记录参与交集的单元数(2 或 3)。
        extended_9: 是否延伸达到 9 段(仅计数)。
    """

    __slots__ = ["zd", "zg", "gg", "dd", "start_dt", "end_dt",
                 "direction", "xd_count", "extended_9"]

    def __init__(self, zd: float, zg: float, gg: float, dd: float,
                 start_dt: Any, end_dt: Any, direction: str, n: int):
        self.zd = zd          # 中枢下沿
        self.zg = zg          # 中枢上沿
        self.gg = gg          # 构成中枢的 Z 段最高点
        self.dd = dd          # 构成中枢的 Z 段最低点
        self.start_dt = start_dt
        self.end_dt = end_dt
        self.direction = direction   # 形成中枢的第一线段方向
        self.xd_count = n
        self.extended_9 = False      # 是否延伸达到 9 段

    def to_dict(self) -> Dict[str, Any]:
        """转 dict(测试/存档用), dt 统一转字符串"""
        return {"zd": self.zd, "zg": self.zg, "gg": self.gg, "dd": self.dd,
                "start_dt": str(self.start_dt), "end_dt": str(self.end_dt),
                "direction": self.direction, "xd_count": self.xd_count,
                "extended_9": self.extended_9}


class ZsEvent(object):
    """中枢状态机事件(课20/69/70 当下判定的输出单元)

    kind 取值:
        "form"      中枢成立: 前三个连续次级别段重叠部分确定(课20);
        "extend"    中枢延伸: 后续 Z 段区间与 [ZD,ZG] 有重叠(定理一);
        "upgrade_9" 连续九段有共同交集, 提示重组候选(不确认级别);
        "complete"  中枢完成: 某段完全离开 [ZD,ZG], "必然产生高级别的
                    走势中枢或趋势及延续"(定理一), detail.leave_dir
                    记录离开方向("up"/"down");
        "new"       新中枢成立: detail.relation 为与前中枢的定理二
                    关系("up_continue"/"down_continue"/"expand");
                    relation=="expand" 时 detail.expand_zs 携带按
                    课20 公式构造的更高级别中枢候选。

    延伸时首次触及前枢波动，extend 或 upgrade_9 的 detail 也会携带
    relation="expand" 与 expand_zs。仅触沿时保留单点候选。

    属性:
        kind: 事件类型(上表);
        index: 触发事件的次级别段下标(0 起, 指向 xds 列表; form/new
            为确认重叠的第三段下标, detail.first_index 记录中枢首段
            下标);
        dt: 触发段 end_dt, form/new 取第三段。实际确认时间依赖源单元
            的可见性, 不能按此端点回填信号;
        detail: 事件明细 dict(见上表)。
    """

    __slots__ = ["kind", "index", "dt", "detail"]

    def __init__(self, kind: str, index: int, dt: Any,
                 detail: Optional[Dict[str, Any]] = None):
        self.kind = kind
        self.index = index
        self.dt = dt
        self.detail = detail if detail is not None else {}

    def to_dict(self) -> Dict[str, Any]:
        """转 dict(测试/存档用), dt 统一转字符串"""
        return {"kind": self.kind, "index": self.index, "dt": str(self.dt),
                "detail": self.detail}


def _overlap(xd_a: Any, xd_b: Any) -> bool:
    """两线段区间 [low, high] 是否有重叠(端点相等也算重叠)"""
    return not (xd_a.high < xd_b.low or xd_a.low > xd_b.high)


def _overlap_zs(xd: Any, zs: ZS) -> bool:
    """线段区间与中枢区间 [ZD, ZG] 是否有重叠"""
    return not (xd.high < zs.zd or xd.low > zs.zg)


def zs_relation(prev: ZS, curr: ZS) -> str:
    """前后同级别中枢的方向关系(课20 中枢中心定理二, 纯函数)

    原文: "前后同级别的两个缠中说禅走势中枢, 后 GG<前 DD 等价于下跌
    及其延续; 后 DD>前 GG 等价于上涨及其延续。后 ZG<前 ZD 且后 GG>=
    前 DD, 或后 ZD>前 ZG 且后 DD<=前 GG, 则等价于形成高级别的走势
    中枢。"

    返回:
        "down_continue": 后 GG < 前 DD(严格不等号) —— 下跌及其延续;
        "up_continue":   后 DD > 前 GG —— 上涨及其延续;
        "expand":        其余情形 —— 区间不重叠但波动区间重叠(定理二
                         扩展两分支), 或 [ZD,ZG] 区间自身重叠(课20 开篇:
                         "在趋势里, 同级别的前后中枢是不能有任何重叠的",
                         重叠即非趋势, 归入更大级别中枢情形)。

    穷尽性: [ZD,ZG] 包含于 [DD,GG], 故波动区间不重叠时, 后中枢整体在
    前中枢之下(后 GG<前 DD)或之上(后 DD>前 GG), 三分支穷尽。
    """
    if curr.gg < prev.dd:
        # 严格小于才算下跌延续; 恰好触及(==)落入扩展分支(后 GG>=前 DD)
        return "down_continue"
    if curr.dd > prev.gg:
        return "up_continue"
    return "expand"


def build_expanded_zs(prev: ZS, curr: ZS, conn_low: float, conn_high: float,
                      start_dt: Any = None,
                      end_dt: Any = None) -> Optional[ZS]:
    """扩展时构造更高级别中枢候选(课20 中枢公式, 纯函数)

    原文依据(课20): 中枢由前三个连续次级别走势类型的重叠部分确定,
    区间 = [max(各单元低点), min(各单元高点)]。扩展发生时, 工程上将前中枢、
    独立连接段、后中枢作为三个单元, 两侧取整个波动区间 [DD, GG]。
    此近似只生成候选, 不证明三者均为完整的次级别走势。

    参数:
        prev / curr: 前后两个同级别中枢(zs_relation 应为 "expand");
        conn_low / conn_high: 两中枢之间连接段的最低/最高价(多段时取
            最低点与最高点, 不含两侧中枢成员);
        start_dt / end_dt: 高级别中枢起止时间(默认取 prev.start_dt /
            curr.end_dt)。

    返回:
        ZS 或 None。优先用三单元重叠公式: zd = max(prev.dd, conn_low,
        curr.dd), zg = min(prev.gg, conn_high, curr.gg); 若无交集
        (zd > zg, 连接段区间撑破了重叠), 退回两中枢波动区间重叠口径
        (定理二): zd = max(prev.dd, curr.dd), zg = min(prev.gg,
        curr.gg); 仍无交集则返回 None，单点交集保留。
    """
    return _expanded_candidate(prev, curr, (conn_low, conn_high), start_dt, end_dt)


def _expanded_candidate(prev, curr, connector, start_dt=None, end_dt=None):
    """两侧波动有闭区间交集时保留候选。没有独立连接段时不借用后中枢首段。"""
    zd, zg = max(prev.dd, curr.dd), min(prev.gg, curr.gg)
    if zd > zg:
        return None
    dd, gg = min(prev.dd, curr.dd), max(prev.gg, curr.gg)
    n = 2
    if connector is not None:
        low, high = connector
        dd, gg = min(dd, low), max(gg, high)
        if max(zd, low) <= min(zg, high):
            zd, zg = max(zd, low), min(zg, high)
            n = 3
    # 扩展方向: 后中枢在前中枢之下为 down, 之上为 up(区间不重叠时),
    # 区间重叠时以中点相对位置定方向
    if curr.zd > prev.zg:
        direction = "up"
    elif curr.zg < prev.zd:
        direction = "down"
    else:
        direction = "up" if (curr.zd + curr.zg) > (prev.zd + prev.zg) \
            else "down"
    return ZS(zd, zg, gg, dd,
              start_dt if start_dt is not None else prev.start_dt,
              end_dt if end_dt is not None else curr.end_dt,
              direction, n)


def _expansion_detail(prev, curr, connector):
    """课20：仅取两枢之间的独立连接段，候选按触发当时的波动冻结。"""
    bounds = None
    if connector:
        bounds = min(x.low for x in connector), max(x.high for x in connector)
    expanded = _expanded_candidate(prev, curr, bounds)
    return {"relation": "expand",
            "expand_zs": expanded.to_dict() if expanded is not None else None}


def track_zs(xds: List[Any]) -> Tuple[List[ZS], List[ZsEvent]]:
    """中枢状态机: 逐段推进, 输出中枢列表 + 事件流(课20/69/70)

    参数:
        xds: find_xds 输出的线段列表(最后一个可能未完成);
            鸭子类型, 传笔(BI)列表即得笔级中枢。

    返回:
        (zss, events):
        zss: 与 find_zs 完全一致的中枢列表(按时间顺序, 最后一个可能
             仍在延伸中);
        events: ZsEvent 事件流, 按触发顺序; 最后一个事件即"当下"
             状态(课70: 形成中枢后理论上只有三种走势, 走势自然选择,
             只需要观察)。

    状态机转移(课18、20; 以给定单元为准, 未确认的输入尾部可能修订):
        1. 滑动窗口取连续三段 a/b/c, 重叠(ZD<=ZG) -> emit form;
        2. 触及核心的反向段待定。下一同向 Z 段触及核心时, 跨度
           含其间反向段, 只在 Z 段时点 emit extend, 不回填事件。
           首次发现连续九段共同重叠 -> emit upgrade_9(每枢一次);
        3. 某段与 [ZD,ZG] 完全不重叠 -> 中枢完成, emit complete
           (leave_dir=离开方向; 定理一: "必然产生高级别的走势中枢
           或趋势及延续"), 该段参与下一中枢构造;
        4. 新中枢成立(其第三段完成) -> emit new, relation =
           zs_relation(前, 新)(定理二); relation=="expand" 时按课20
           公式构造高级别中枢候选(build_expanded_zs, 连接段取前中枢
           末段与后中枢首段之间全部段的高低范围, 为空时仅取两侧波动区间
           的重叠候选)。
    """
    zss: List[ZS] = []
    events: List[ZsEvent] = []
    spans: List[Tuple[int, int]] = []  # 每个中枢的(首段下标, 末段下标)
    if len(xds) < 3:
        return zss, events
    i = 0
    n = len(xds)
    while i + 2 < n:
        a, b, c = xds[i], xds[i + 1], xds[i + 2]
        zd, zg = _range3(xds, i)  # 课35：含单点交集
        if zd > zg:
            # 前三段无重叠: 不构成中枢, 向后滑动
            i += 1
            continue
        # 核心须满足三段交集。波动统计另按课20的 Zn 取同向段；
        # 非连续输入仍检查中间段对核心的约束, 不把它的越界极值算入 Zn。
        z_units = [unit for unit in (a, b, c) if unit.direction == a.direction]
        gg = max(unit.high for unit in z_units)
        dd = min(unit.low for unit in z_units)
        zs = ZS(zd, zg, gg, dd, a.start_dt, c.end_dt, a.direction, 3)
        first_index = i
        relation = None
        if zss:
            # 新中枢与前中枢的定理二关系 + 扩展时构造高级别候选
            prev = zss[-1]
            relation = zs_relation(prev, zs)
            detail: Dict[str, Any] = {"relation": relation,
                                      "first_index": first_index,
                                      "zd": zd, "zg": zg, "gg": gg,
                                      "dd": dd, "direction": a.direction}
            if relation == "expand":
                detail.update(_expansion_detail(prev, zs, xds[spans[-1][1]+1:first_index]))
            # 确认时点 = 第三段完成(中枢当下可知, 事件流时间单调)
            events.append(ZsEvent("new", i + 2, c.end_dt, detail))
        else:
            events.append(ZsEvent(
                "form", i + 2, c.end_dt,
                {"first_index": first_index, "zd": zd, "zg": zg,
                 "gg": gg, "dd": dd, "direction": a.direction}))
        i += 3
        # 中枢延伸/完成
        last_index = i - 1
        hinted = False
        while i < n:
            xd = xds[i]
            if _overlap_zs(xd, zs):
                if xd.direction != zs.direction:
                    # 尚不能区分内部摆动和两中枢之间的连接。last_index 留在
                    # 上一个 Z 段, 保证未回试时 end_dt、波动范围和事件均不变。
                    i += 1
                    continue
                # 同向回试触沿也算延伸。仅在此时一次纳入中间段的跨度。
                zs.gg = max(zs.gg, xd.high)
                zs.dd = min(zs.dd, xd.low)
                zs.end_dt = xd.end_dt
                zs.xd_count = i - first_index + 1
                zs.extended_9 = zs.xd_count >= 9
                # 一次确认可能纳入多个单元, 只检查本次新增的九段窗口。
                window = None
                if zs.extended_9 and not hinted:
                    window = _first_nine_overlap(xds, first_index, i + 1, last_index + 1)
                last_index = i
                if window is not None:
                    hinted = True
                    events.append(ZsEvent("upgrade_9", i, xd.end_dt,
                                          {"xd_count": zs.xd_count, "window_start": window}))
                else:
                    events.append(ZsEvent(
                        "extend", i, xd.end_dt,
                        {"seg_low": xd.low, "seg_high": xd.high,
                         "xd_count": zs.xd_count}))
                # 定理二：波动范围只扩不缩，首次触及即改变关系，不改写 new。
                if zss and relation != "expand" and zs_relation(prev, zs) == "expand":
                    relation = "expand"
                    events[-1].detail.update(_expansion_detail(
                        prev, zs, xds[spans[-1][1]+1:first_index]))
                i += 1
                continue
            # 课18定理三。连续交替输入下，前段离开、此段回试未归。
            # 跳价输入也沿用完全脱离判据，不能由此推断回试的实际级别。
            leave_dir = "up" if xd.low > zs.zg else "down"
            events.append(ZsEvent("complete", i, xd.end_dt,
                                  {"leave_dir": leave_dir}))
            break
        zss.append(zs)
        spans.append((first_index, last_index))
    return zss, events


def find_zs(xds: List[Any]) -> List[ZS]:
    """从线段序列识别中枢(增量式)——track_zs 的薄包装

    参数:
        xds: find_xds 输出的线段列表(最后一个可能未完成);
            鸭子类型, 传笔(BI)列表即得笔级中枢。

    返回:
        list of ZS, 按时间顺序(与 track_zs(xds)[0] 完全一致)。

    算法(即 track_zs 状态机, 详见其 docstring):
        1. 滑动窗口取连续三个线段 a/b/c, 若区间重叠(ZD=max(三低点) <
           ZG=min(三高点))则中枢成立, 记录 GG/DD 与前三个线段的边界;
        2. 中枢成立后逐个检查后续线段: 同向 Z 段与 [ZD, ZG] 重叠 -> 延伸
           (更新 GG/DD/end_dt/xd_count, >=9 段标记 extended_9);
           不重叠 -> 中枢完成, 该线段参与下一中枢的构造;
        3. 前三线段无重叠 -> 窗口后移一位继续找。
    """
    return track_zs(xds)[0]


def classify_trend(zss: List[ZS]) -> List[Dict[str, Any]]:
    """走势类型粗分类(基于中枢列表)

    参数:
        zss: find_zs 输出的中枢列表(按时间顺序)。

    返回:
        list of dict, 每个元素描述一组连续的"走势":
            type: '趋势'(组内 >= 2 个中枢) / '盘整'(单中枢);
            zs_count: 组内中枢个数;
            start_dt / end_dt: 组内首个中枢开始 / 末个中枢结束时间;
            zd / zg: 组内首个中枢的上下沿(历史字段, 向后兼容);
            zs_list: 组内全部中枢的 to_dict() 明细(新增, 含各自的
                zd/zg/gg/dd/start_dt/end_dt/xd_count/extended_9),
                需要"第 k 个中枢边界"的调用方不再只能拿到第一个。

    按课20定理二以波动区间严格分离的方向分组。首段方向表示
    中枢形成方向, 不代表趋势方向。扩展、触沿或移动反向时另起一组。
    每个中枢只归一组; 不推断更高级别中枢或转折的完成时刻。
    """
    if not zss:
        return []
    groups = [[zss[0]]]
    movement = None
    for zs in zss[1:]:
        relation = zs_relation(groups[-1][-1], zs)
        if relation != "expand" and movement in (None, relation):
            groups[-1].append(zs)
            movement = relation
        else:
            groups.append([zs])
            movement = None
    out = []
    for g in groups:
        out.append({
            "type": "趋势" if len(g) >= 2 else "盘整",
            "zs_count": len(g),
            "start_dt": str(g[0].start_dt),
            "end_dt": str(g[-1].end_dt),
            "zd": g[0].zd, "zg": g[0].zg,
            "zs_list": [z.to_dict() for z in g],
        })
    return out
