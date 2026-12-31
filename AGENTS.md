# chan-lun-core 协作规范

本文件适用于独立核心库仓库，不依赖维护者外层项目的目录或测试入口。
开发与验收流程见 [CONTRIBUTING.md](CONTRIBUTING.md)，目录与文档职责见
[docs/README.md](docs/README.md)。

## 真源与范围

- 根目录保留 README、AGENTS、CONTRIBUTING、CHANGELOG；参考正文统一在
  `docs/`，历史治理快照在 `docs/archive/`。测试、工具、验收目录的 README
  只维护本目录入口，不复制开发规则或另设理论进度。
- 长期执行顺序见正式计划 §12。优先复用现有模块、工具、测试、配置和文档；
  已有位置能承载职责时不新增文件。临时日志和构建结果不进入版本管理；
  新原始材料或不可变证据确需独立归档时先说明必要性，不覆盖历史输入。
- `src/chan/` 为算法唯一真源，`tests/` 为包测试唯一真源。
- [理论实现计划](docs/缠论理论逐一实现计划.md) §6 为唯一实现进度表;
  其他文档只链接，不另维护状态。`validation/` 是仓库级资产，排除 wheel/sdist。
  `tests/` 维护自包含包测试，`validation/tests/` 维护资产验收；资产工具在
  `validation/tools/`，工程入口在 `tools/`。
- 理论最终依据为《缠中说禅教你炒股票 108 课》原文。PDF、逐课文本、
  导航知识库和笔记是维护者私有工作区材料，不随本仓库分发。
  文本存疑时复核 PDF 原页; 缺原文不能登记理论核验完成。
- 库不取行情、不调度策略、不下单。新行为接入研究脚本与平台需独立验证。
- 日期和验收记录使用北京时间 UTC+8，本机用 `TZ=Asia/Shanghai`。

## 实现与兼容

- 每概念完成原文核验、规格、实现、边界测试、公开导出和 §6 登记。
  docstring 记录课号、输入输出、边界、量化阈值与理论差异;
  判定分支及测试说明对应的数学含义或原文依据。
- 兼容 Python 3.6、numpy 1.14、pandas 0.23。禁用 walrus、dataclasses、
  match、自描述 f-string、to_numpy、to_markdown。
- 通用闭区间交集放 `_intervals.py`，均线差值放 `_series.py`;
  不同理论的完成和延伸规则保留各自语义。
- 版本号在 `pyproject.toml` 与 `src/chan/__init__.py` 保持一致。
  1.0 后遵循 [API](docs/api.md) 的稳定性契约; 行为变化须说明并验证。
- 观察日截断行情与复权锚点; 端点时间不同于证据确认时间。
  回放采用实际可见前缀，验证已完成项前缀一致性和未完成尾部修订。
- 所有输出使用绝对路径; 冻结输入、历史收据与已交付版本保留，不覆盖。

## 独立验收与交付

```bash
python -m pip install -r requirements-dev.txt  # Python 3.10+ 开发环境
python tools/check_core.py
python tools/check_core.py --pattern test_模块.py
python tools/check_core.py --scope validation
python tools/check_core.py --scope all
python tools/check_core.py --profile fast  # 日常快速层，不能替代完整验收
python tools/check_core.py --docker all --scope all --docker-output /绝对路径/新结果目录
```

- 默认只运行包测试；资产测试在完整仓库显式执行，不静默跳过缺失资产。
- 默认full保留所有测试；日常CI显式fast延后重型回放，选中/延后项和
  耗时须留痕。发版前保留本地全量验收，按 CONTRIBUTING 单独提交验收记录。
  v* 标签推送必须触发 CI。记录匹配时三环境快速验同一发行候选，缺证或
  不匹配时回退全量。手动全量只验不发。全量含双现代环境资产、3.6 旧依赖
  及 3.10 覆盖率 94% 门槛。不把快速或本地通过写成完整 CI 或平台通过。
- 纯文档修订可按 CONTRIBUTING 显式声明，对照上一修订标签，仅验发行物。
  不登记本版全量通过。算法、依赖、工具或测试变化仍须走常规流程。
- 标准 `python -m unittest discover -s tests -p 'test_*.py'` 仍可使用。
  源码入口、Python 3.6 语法、旧环境实跑、原文、真实行情、安装包和平台
  验收分别记录。空测试集或导入失败不能视为成功。
- 外层集成测试、教程、策略和报告由外层项目维护，本仓库 CI 不调用外层工具。
- 修改前检查工作树与 diff，只纳入本次范围。提交、tag、push、CI、
  Release/PyPI 分别核验；工程治理按 API 的 SemVer 规则迭代 1.x，
  版本号与实际发布状态分别登记，不覆盖已发布产物。
- 核心库提交在本仓库完成。外层子模块指针只引用远端已存在的提交;
  不将本地未提交改动登记为外层已交付指针。
- 文档同步属于交付条件。接口、默认行为、安装、验证或发布流程变更时，
  同批更新受影响的 README、指南、示例和 CHANGELOG。候选封存前核对
  随包 README 与安装命令，发布后及时核对渠道并回填主干文档和验收记录。
  具体检查见 CONTRIBUTING 的发版验收与标签 CI。
- 文档和注释只记结论与验证证据，不写决策归因。
