# -*- coding: utf-8 -*-
"""chan-lun-core：缠论结构识别与理论辅助计算库。

输入单标的、单周期的行情或结构序列，输出结构、点位、多级分解与辅助状态。
算法用 Python 实现，第三方运行依赖为 numpy 与 pandas；MACD 内置计算。
跨周期/跨成员接口由调用方分别提供已对齐的输入，级别不由分钟周期自动推断。
运行时兼容目标为 Python 3.6，开发与构建环境另行准备。

模块:
    bars    - 行情数据归一化
    analysis - 标准行情校验后的批量组合与命名结果
    fx      - 包含处理 + 分型识别
    bi      - 笔识别
    xd      - 线段识别(特征序列两种标准)
    zs      - 中枢识别、走势类型与中枢状态机(课 20/69/70)
    decompose - 同级别分解: 走势类型序列(课 38/39)
    recurse - 级别递归 f2: 三个连续次级别走势类型重叠 = 高一级别中枢,
              逐级上推(课 35/63/84/102)
    bc      - 背驰识别(MACD 辅助: 趋势背驰/盘整背驰)
    bs      - 笔级简化三类买卖点候选
    cross30 - 调用方提供日线事件与 30m 行情的两级条件确认
    gap     - 缺口识别与力度三分类(课 77)
    fxpower - 分型力度与破均线辅助(课79/82)
    macd_guard - MACD双线负区防狼判据(课103)
    bottom  - 基于确认事件的底部/顶部构造(课108)
    sector  - 本轮反弹均线类别与板块强弱(课106)
    strict  - 严格趋势背驰结构条件与四类返回语义(课24/27/37/53/61/101)

顶层 API: 本模块重新导出各子模块的公开入口, 因此:
    from chan import find_zs, confirm_buy3_30m
等价于:
    from chan.zs import find_zs
    from chan.cross30 import confirm_buy3_30m
完整导出清单见 __all__; 私有函数(下划线开头)与内部实现不在此列。

发行名 chan-lun-core，导入名 chan。独立仓库采用 src 布局，本模块位于
仓库根的 src/chan/__init__.py；__version__ 与 pyproject.toml 版本保持一致。
完整分层与职责见 docs/architecture.md，输入输出契约见 docs/api.md。
"""

from chan.bars import BAR_KEYS, bars_to_df, normalize_bars, validate_bars
from chan.fx import FX, NewBar, find_fxs, remove_includes
from chan.bi import (BI, BI_STANDARD_81, BI_STANDARD_106, MIN_K_GAP,
                     chan_fx_bi, find_bis)
from chan.xd import XD, chan_bis_xds, find_xds
from chan.zs import (ZS, ZsEvent, build_expanded_zs, classify_trend,
                     find_zs, track_zs, zs_relation)
from chan.bc import (ema, find_pan_bc, find_trend_bc, macd_series,
                     segment_area)
from chan.bs import find_buy_points, find_sell_points
from chan.cross30 import (confirm_buy2_30m, confirm_buy3_30m,
                          confirm_buy3_event_30m, confirm_sell3_30m,
                          confirm_sell3_event_30m, find_run_exhaustion)
from chan.gap import Gap, classify_gap, find_gaps
from chan.decompose import MoveType, same_level_decompose
from chan.recurse import level_up
from chan.zhongyin import (UPGRADE_UNITS, ZhongYinResult, boll_bands,
                            boll_bs1_hints, boll_events, boll_state,
                            track_zhongyin)
from chan.osc import (OSC_UPGRADE_N, OscReport, WEDGE_MIN_RUN,
                       osc_strength, oscillation_monitor,
                       zn_next_estimate)
from chan.biaoli import (BI_TRANSITIONS, SEVERITY_RANKS, bi_state,
                         bi_transition_valid, disease_stage,
                         followup_quality, zhongyin_health)
from chan.levels import (MAX_LEVELS_DEFAULT, MIN_UNITS_FOR_NEXT,
                         LevelDecomposition, change_starts_low,
                         decompose_levels, level_reading)
from chan.strength import (MaArea, MaStrengthState, avg_strength_state,
                           find_ma_bc, ma_areas, sma_series)
from chan.turn import (TURN_BREAK, TURN_CANDIDATES, TURN_EXPANSION,
                       TURN_SUB_FLOOR, classify_bc_turn,
                       guaranteed_rebound_gap)
from chan.minor_turn import (STAGE_BREAKOUT, STAGE_STRONG, STAGE_SUB_BS3,
                             STAGE_WITHIN, classify_minor_turn)
from chan.nest import (BcNestInput, BcNestLevel, NestBcState,
                       REASON_BC, REASON_EMPTY, REASON_EQUAL_PENDING, REASON_NO_EXTREME,
                       REASON_NOT_NESTED, REASON_STRONGER, REASON_WEAK_SIGN,
                       nested_bc)
from chan.kiss import (ALIGN_DOWN, ALIGN_UP, KISS_FLY, KISS_LIP, KISS_WET,
                       KissEvent, alignment_series, classify_kiss,
                       find_kisses)
from chan.analysis import AnalysisResult, analyze_bars
from chan.replay import ObservationChange, ReplaySnapshot, analyze_at, replay_bars
from chan.availability import (AvailableSnapshot, StructureObservation,
                               analyze_available, replay_available)
from chan.second import (ConfirmedCenter, ConfirmedDivergence, ConfirmedMove,
                         SecondPoint, SecondPointContext, find_second_points)
from chan.completion import ConfirmedMoveType, confirm_level_up
from chan.first import FirstPoint, FirstPointScan, find_first_points, scan_first_points
from chan.point_chain import PointContext, PointChain, first_point_contexts, analyze_point_chain
from chan.third import ThirdPoint, ThirdPointContext, find_third_points
from chan.fxpower import (BREAK_EFFECTIVE, BREAK_NONE, BREAK_TESTING,
                          POWER_NEUTRAL, POWER_SEVERE, POWER_STRONG, POWER_WEAK,
                          FxPowerResult, MaBreakState, classify_fx,
                          classify_fx_power, ma_break_state)
from chan.macd_guard import macd_below_zero, macd_guard_series
from chan.bottom import FormationEvent, FormationState, formation_state
from chan.ma_points import MaPoint, MaPointState, find_ma_points, ma_point_state
from chan.fractal_range import (ConfirmedFractalRange, FractalRangeState,
                                fractal_range_state)
from chan.sector import (MA_PERIODS, MaClassResult, SectorStrength,
                         classify_ma_strength, ma_strength_class, sector_strength)
from chan.strict import (STRICT_CANDIDATE, STRICT_CONFIRMED, STRICT_INSUFFICIENT,
                         STRICT_REJECTED, StrictChain, StrictChainLevel,
                         StrictCompletion, StrictCompletionLevel,
                         StrictDivergence, StrictScan,
                         scan_strict_divergence, strict_completion_cascade,
                         strict_nested_chain, travel_force)
from chan.lineage import (CenterEvent, CenterLineage, CenterVersion,
                          track_center_lineage)
from chan.causal_graph import causal_graph_dot
from chan.rounds import Round, RoundChain, track_rounds

__version__ = "1.3.1"

__all__ = [
    "FirstPoint", "FirstPointScan", "find_first_points", "scan_first_points", "PointContext", "PointChain",
    "first_point_contexts", "analyze_point_chain",
    "ConfirmedMoveType", "confirm_level_up",
    "MaPoint", "MaPointState", "find_ma_points", "ma_point_state",
    "ConfirmedFractalRange", "FractalRangeState", "fractal_range_state",
    "ThirdPoint", "ThirdPointContext", "find_third_points",
    "AvailableSnapshot", "StructureObservation", "analyze_available", "replay_available",
    # chan.bars 行情归一化
    "BAR_KEYS", "normalize_bars", "bars_to_df", "validate_bars",
    # chan.analysis 批量组合入口
    "AnalysisResult", "analyze_bars",
    "ObservationChange", "ReplaySnapshot", "analyze_at", "replay_bars",
    # chan.second 已确认次级走势的二类点条件判定
    "ConfirmedMove", "SecondPointContext", "ConfirmedCenter",
    "ConfirmedDivergence", "SecondPoint", "find_second_points",
    # chan.fx 包含处理 + 分型
    "NewBar", "FX", "remove_includes", "find_fxs",
    # chan.bi 笔
    "BI", "MIN_K_GAP", "BI_STANDARD_81", "BI_STANDARD_106", "find_bis", "chan_fx_bi",
    # chan.xd 线段
    "XD", "find_xds", "chan_bis_xds",
    # chan.zs 中枢与走势类型 + 中枢状态机(课 20/69/70)
    "ZS", "ZsEvent", "find_zs", "track_zs", "zs_relation",
    "build_expanded_zs", "classify_trend",
    # chan.bc 背驰(MACD 辅助)
    "ema", "macd_series", "segment_area", "find_trend_bc", "find_pan_bc",
    # chan.bs 笔级简化三类买卖点候选
    "find_buy_points", "find_sell_points",
    # chan.cross30 30m 两级条件确认
    "find_run_exhaustion", "confirm_buy3_30m", "confirm_sell3_30m",
    "confirm_buy2_30m", "confirm_buy3_event_30m",
    "confirm_sell3_event_30m",
    # chan.gap 缺口识别与力度三分类(课 77)
    "Gap", "find_gaps", "classify_gap",
    # chan.decompose 同级别分解(课 38/39)
    "MoveType", "same_level_decompose",
    # chan.recurse 级别递归 f2(课 35/63/84/102)
    "level_up",
    # chan.zhongyin 中阴阶段 + 布林通道辅助判断(课 89/90)
    "ZhongYinResult", "track_zhongyin", "boll_bands", "boll_state",
    "boll_events", "boll_bs1_hints", "UPGRADE_UNITS",
    # chan.osc 中枢震荡监视器(课 92)
    "OscReport", "oscillation_monitor", "osc_strength", "zn_next_estimate",
    "OSC_UPGRADE_N", "WEDGE_MIN_RUN",
    # chan.biaoli 走势结构的两重表里关系(课 91/93/99)
    "bi_state", "BI_TRANSITIONS", "bi_transition_valid", "disease_stage",
    "SEVERITY_RANKS", "followup_quality", "zhongyin_health",
    # chan.levels 多级唯一分解——记数法(课 102)
    "LevelDecomposition", "decompose_levels", "level_reading",
    "change_starts_low", "MAX_LEVELS_DEFAULT", "MIN_UNITS_FOR_NEXT",
    # chan.strength 趋势力度与平均力度(课 15)
    "sma_series", "MaArea", "ma_areas", "find_ma_bc",
    "MaStrengthState", "avg_strength_state",
    # chan.turn 背驰-转折定理三分类(课 29)
    "TURN_EXPANSION", "TURN_BREAK", "TURN_SUB_FLOOR", "TURN_CANDIDATES",
    "classify_bc_turn", "guaranteed_rebound_gap",
    # chan.minor_turn 小级别背驰引发大级别转折(课 44/53)
    "STAGE_WITHIN", "STAGE_STRONG", "STAGE_SUB_BS3", "STAGE_BREAKOUT",
    "classify_minor_turn",
    # chan.nest 多级区间套定位(课 61/37)
    "BcNestInput", "BcNestLevel", "NestBcState", "nested_bc",
    "REASON_BC", "REASON_STRONGER", "REASON_EQUAL_PENDING", "REASON_NO_EXTREME",
    "REASON_WEAK_SIGN", "REASON_NOT_NESTED", "REASON_EMPTY",
    # chan.kiss 均线吻系统(课 11/12)
    "KISS_FLY", "KISS_LIP", "KISS_WET", "ALIGN_UP", "ALIGN_DOWN",
    "KissEvent", "alignment_series", "find_kisses", "classify_kiss",
    # chan.bottom 精确走势的底部/顶部构造(课108)
    "FormationEvent", "FormationState", "formation_state",
    # chan.sector 本轮反弹均线类别与板块强弱(课106)
    "MA_PERIODS", "MaClassResult", "SectorStrength", "classify_ma_strength",
    "ma_strength_class", "sector_strength",
    # chan.fxpower 分型力度与破均线辅助(课79/82)
    "POWER_WEAK", "POWER_NEUTRAL", "POWER_STRONG", "POWER_SEVERE",
    "BREAK_NONE", "BREAK_TESTING", "BREAK_EFFECTIVE",
    "FxPowerResult", "MaBreakState", "classify_fx_power", "classify_fx",
    "ma_break_state",
    # chan.macd_guard MACD零轴防狼术(课103)
    "macd_below_zero", "macd_guard_series",
    # chan.strict 严格趋势背驰结构条件与四类返回语义(课24/27/37/53/61/101)
    "STRICT_CANDIDATE", "STRICT_CONFIRMED", "STRICT_INSUFFICIENT",
    "STRICT_REJECTED", "StrictDivergence", "StrictScan",
    "StrictChain", "StrictChainLevel",
    "StrictCompletion", "StrictCompletionLevel",
    "scan_strict_divergence", "strict_completion_cascade",
    "strict_nested_chain", "travel_force",
    # chan.rounds 反转轮次与移交(课101/108)
    "Round", "RoundChain", "track_rounds",
    # chan.lineage 中枢演化谱系(课20/35)
    "CenterEvent", "CenterLineage", "CenterVersion",
    "track_center_lineage",
    # chan.causal_graph 可视因果图(§11.7 R4)
    "causal_graph_dot",
    # 版本号
    "__version__",
]
