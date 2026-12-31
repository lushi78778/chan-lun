# 核心库开发与验收

本仓库独立维护 `chan-lun-core`。定位为缠论结构识别与理论辅助计算库，
输入输出与能力边界见 [README](README.md) 和 [API](docs/api.md)。
目录职责与文档分工见 [docs/README.md](docs/README.md)。

## 环境与入口

现代开发和构建使用 Python 3.10+，在本仓库根安装：

```bash
python -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python tools/check_core.py
```

以下命令中的 `python` 指准备好的解释器。运行时兼容目标仍为 Python 3.6、
numpy 1.14、pandas 0.23；现代开发依赖不用于升级聚宽旧环境。
构建后端的 Python 要求与 wheel 的最低运行版本分别验证。

`requirements-dev.txt` 固定现代开发与 CI 的直接依赖，按官方 Python 要求选择
相应 numpy/pandas 基线；CI 日志保留解析后的完整环境。构建使用已准备环境中的
固定后端，`python -m build --no-isolation` 生成一次候选。传递依赖并非哈希锁定，
需要重放时同时保留当次环境清单；运行时依赖范围仍由 pyproject 单独维护。

可选的 Parquet 样本工具另行安装 `python -m pip install -r validation/requirements.txt`。
原页图册还需要 `pdftoppm` 及经 `--pdf` 显式传入的本地 PDF；这些材料和
系统工具不属于包运行依赖。

## 计划与理论依据

- [理论实现计划](docs/缠论理论逐一实现计划.md) §6 是唯一实现进度表。
  协作规则见 [AGENTS.md](AGENTS.md)。
- 108 课 PDF、逐课文本和私有笔记由维护者提供，不随仓库分发；缺原文
  不能完成理论核验。文本存疑时复核原页。
- 源码、包测试、工程工具均在本仓库维护；独立开发和 CI 不读取外层项目。
  仓库级收据、原始输入、资产测试及其工具在 `validation/` 维护，整体排除
  wheel/sdist。证据入口见 [validation/README.md](validation/README.md)。

## 分层与抽象边界

- [架构](docs/architecture.md) 定义数据对象、计算函数和组合入口。
  `bars.py` 负责适配与行情校验；各概念模块拥有自己的完成、延伸和确认语义。
- `analysis.py` 组合既有公开算法，明确区分笔级与线段级字段；原始行情校验
  在输入边界执行。`replay.py`、`availability.py` 管理观察前缀与可用时间。
- `__init__.py` 只组装公开入口与版本号；私有模块不加入 `__all__`。
  共用闭区间交集放 `_intervals.py`，数值序列适配放 `_series.py`。
- 输入复用现有鸭子类型属性，不为每个概念引入行情源或策略依赖。
  跨级别和跨成员接口由调用方显式提供对齐的输入。
- 新行为接入研究脚本与策略需要调用方单独验收，不自动修改冻结脚本。

## 文档同步

变更提交前按[文档职责](docs/README.md)核对受影响的页面，同批完成更新。
公开接口、默认行为和返回值变化须核对 README、API、使用示例、迁移指南和
CHANGELOG。安装或依赖变化须核对安装指南、Notebook、离线 wheel 和诊断命令。
工程入口、CI 或发布流程变化须核对协作规范、工具索引和验收说明。
复用现有页面，保留历史收据和冻结脚本原版本。

## 每个概念的完成条件

1. 核对课程原文，明确输入输出、边界、阈值和理论差异，写入 docstring。
2. 在 `src/chan/` 实现，在 `tests/` 覆盖定义分支与退化输入。时间状态功能
   还须验证确认时间、已完成项前缀一致性和未完成尾部修订。
3. 公开入口加入顶层导出；README 示例保持输入级别和候选/条件判定口径。
4. 完成相应验收，按 API 的 1.x 规则登记版本与公开行为差异，同步双处版本，
   再更新计划 §6。无完整测试、导出和概念登记的草稿不能登记为已实现。
5. 阶段末核对待发布文件，排除未验收草稿；分别核验 tag、push、CI、
   GitHub Release 和 PyPI，不互相替代。

完成按声明范围验收：参数化辅助条件、显式输入的条件接口和已列明的
回归/标注资产分别评价。原文歧义、方法非唯一、真实级别映射和未覆盖样本
须写明适用边界；这些限制不自动等于功能未实现，也不因工程收口变成
理论已证明。待判、无候选和可撤销预警可以是符合契约的正常结果。

新增或重开任务须对应具体契约失败、新输入或明确扩展目标，说明结果如何
影响实现/应用。未变化的负结论不反复扫描；保留数据、因果时间与身份门禁，
不通过放宽测试或隐去失败来应对市场噪声。

工程维护与概念实现分开登记；兼容的打包和文档修正可纳入修订版本。
按实际影响迭代 1.x，不为每笔内部维护提交机械升版，不覆盖已发布产物。
当前 1.x 的兼容与算法修正规则以 [API](docs/api.md#1x-版本规则) 为准。

发布前在 CHANGELOG 的本版条目写明变更、升级影响与仍成立的证据边界；
工作流直接提取该条目生成 Release 正文，缺条目时失败，不新增逐版本
说明文件。发布结果核验后再登记，不预写为成功。
版本标题和验收索引维护开发/发行状态，CHANGELOG正文保留可直接
用于Release的变更、升级影响与验收事实。

## 两层验收

```bash
python tools/check_core.py                              # 自包含包测试
python tools/check_core.py --pattern test_contracts.py   # 定向包测试
python tools/check_core.py --scope validation            # 完整仓库资产验收
python tools/check_core.py --scope all                   # 两层验收
python tools/check_core.py --profile fast                # 日常快速包测试，明确列出延后数量
python tools/check_core.py --scope validation --profile fast
python tools/check_core.py --timings /绝对路径/新计时收据.json
```

入口自动定位本仓库源码并传递给子进程，可从任意 cwd 通过绝对路径启动。
默认仅发现 `tests/test_*.py`；资产层单独发现 `validation/tests/test_*.py`。
缺目录、空测试集和导入失败明确失败。标准 unittest 包测试入口也可使用：

```bash
python -m unittest discover -s tests -p 'test_*.py'
```

默认`full`与标准unittest仍执行全部测试。显式`fast`只延后现有入口
`DEFERRED`清单中的重型真实行情回放/重编译模块，不删除或改写用例；
新模块默认进入快速层。计时收据记录所选用例、逐项耗时与延后项，
拒绝覆盖；快速通过不等同完整回放、全量覆盖率或理论验收。

本地完整环境验收可使用已有入口和Docker，不维护额外Dockerfile：

```bash
python tools/check_core.py --docker all --scope all --docker-output /绝对路径/全新结果目录
```

宿主需要Python与可用的Docker服务。入口按现有依赖构建缓存镜像，
依次运行3.10、3.13和3.6；现代环境验包/资产两层，旧环境只验包层。
3.6使用linux/amd64保留旧依赖wheel，在ARM宿主仿真运行，耗时单列。
3.10完整包测试另执行94%覆盖率门禁。也可用`--docker 3.10`、
`--docker 3.13`或`--docker 3.6 --scope package`单独验收。
`--docker all --scope validation`只验两个现代环境，不额外执行旧包层；
缺少资产目录时在准备镜像/长回放前直接失败。
源码只读挂载并复制到容器临时目录，测试阶段禁用网络；镜像准备需
下载依赖。结果目录保留实际镜像ID、依赖、源码摘要、日志和逐用例
计时，不覆盖旧结果。该入口验收源码；发行包隔离导入与同一候选
的发版门禁仍由下面的产物流程独立验证，不代替聚宽平台验收。

日常开发按改动执行快速层和定向`--pattern`；Docker三环境完整矩阵
用于阶段/发版前验收，不要求每次commit重跑整套。`--docker all`
顺序运行，各版本也可用独立新目录分别启动，按本机资源安排。

工程契约检查双处版本、公开导出、Python 3.6 语法，以及 README、使用指南与
迁移指南示例；可运行示例和需要调用方输入的模板分别标明。
README 源码版本与元数据一致。开发期安装示例使用最近已核验的发行版。
准备发行候选时按下文切换示例，源码安装按安装指南显式选择。
语法检查、现代运行时、旧依赖实跑、原文核验、真实行情、平台和发布产物
分别记录，任一项通过不代替其他项。

日常CI按上次成功main CI以来的差异或PR基底差异分流，不能只比较
本次push的before而漏掉已取消运行的代码修改。成功基准只读查询
GitHub，API不可用则保守跑所有快速层。说明文档只验基础契约，资产/数据工具
变化增加轻量资产契约；源码、测试、依赖或工程入口变化执行快速算法
回归、3.13及3.6兼容检查。未知路径/diff缺失保守执行所有快速层。
这些检查不采集全量覆盖率；过时日常运行由concurrency取消，tag及
手动完整运行不被后续日常推送取消。稳定`ci`门禁要求应执行的job
成功，失败、取消和必要job被跳过均不能过门禁。

### 纯文档修订

仅修订已发布版本的说明时，递增修订号，并在 `validation/README.md`
独占一行登记 `<!-- chan-docs-v1 vX.Y.Z from vX.Y.P -->`，其中 P 为 Z 减一。
注明沿用的算法基线和本版实际核验范围。仍须更新随包文档、先推代码并核实，
再推标签和核对渠道。可免本地全量回放，不填写本版全量验收声明。

推送时 CI 拉取上一个修订标签，逐文件核对文档路径和两处版本替换。
仅 1.3.1 首次启用时同时更新本工作流。符合条件的标签仅验发行物，
保留版本、说明页、摘要、三环境 wheel 隔离导入和解包 sdist 元数据检查。
差异超出范围按常规规则分流，基线无法读取则停止发布。手动全量仍可用。

### 发版验收与标签 CI

1. **封存前**在 CHANGELOG 标记发布候选。README 同时进入 PyPI 长描述，
   须同步源码版本、安装基线、pip 命令、渠道链接及升级影响，核对安装和
   诊断示例。用候选版本号和适用条件描述用法，避免把“开发中，未发布”
   写入发行物，也不提前宣称发布成功。检查构建后的长描述，
   并运行 `python tools/check_core.py --pattern test_contracts.py`。
   在干净的候选提交上完成本地全量验收。可用上面的 Docker 全矩阵命令。
   3.10、3.13、3.6 跑完整包测试，两个现代环境跑完整资产验收，
   3.10 综合覆盖率须达到 94%。先核对版本、CHANGELOG 与发行物。
2. 维护者复核日志后，单独提交 `validation/README.md`。记录环境、结果及
   候选提交，并独占一行写入 `<!-- chan-local-full-v1 vX.Y.Z SHA -->`。
   用实际标签名与已验收候选的完整提交 SHA 替换占位符。此声明由维护者
   负责，CI 复核提交关系和变更范围，无法独立证明本地日志真实性。
3. 先推送代码并核实远端，再在这笔仅更新验收记录的提交上打标签。
   每次推送 `v*` 都触发 CI。分流和门禁分别核对标签、唯一父提交及差异。
   声明匹配时，三个环境并行执行快速包测试，免重复跑资产、重型回放和
   覆盖率。缺证、历史不全或夹带其他改动时自动执行完整矩阵。
4. 所有发版路径都检查发布说明，集中构建并封存一份 wheel/sdist。
   各环境隔离导入 wheel，从解包 sdist 执行包测试。门禁成功后 GitHub
   Release 和 PyPI 上传前分别复核同一候选。手动 `full=true` 可随时
   运行完整验收，手动选择标签也不发布。
5. **发布后**当次核对标签提交、CI、GitHub Release、PyPI 和两份产物摘要。
   及时在主干同步 README、CHANGELOG、安装指南及验收索引，复跑文档契约。
   若发布核验中断，恢复工作时优先复核并回填。渠道未确认时
   逐项记录状态，不把推送成功视为发布成功。已发布文件和标签不改写。

具体工具见 [tools/README.md](tools/README.md)。

现代环境额外执行名称错误检查和包算法覆盖率，配置统一在 pyproject：

```bash
python -m ruff check --no-cache src/chan tools tests validation/tools validation/tests
python -m coverage run --data-file /tmp/chan-core.coverage tools/check_core.py
python -m coverage report --data-file /tmp/chan-core.coverage
```

覆盖率启用分支测量，门禁指标为语句与分支合并的总体覆盖率，另报告各自计数；
不把该比例解释为理论或真实样本覆盖率。仅按已测基线设置门槛，不通过排除业务
代码提高比例。质量工具只在现代开发环境运行，Python 3.6 仍独立实跑包测试。
候选构建后执行 `python -m twine check --strict dist/*.whl dist/*.tar.gz`，再封存。
还须执行 `python tools/release_artifacts.py check-description`，实际渲染两种产物的
Markdown 并核对链接；缺少 `readme-renderer[md]` 时明确失败，不将元数据通过
写成页面已渲染。
README 导航使用仓库主干绝对链接，并由现有文档契约测试核对本地目标存在。

## 仓库交付

修改前检查工作树和 diff，只提交本次范围。包代码、测试、版本和发布操作
在本仓库完成；外层研究项目独立维护其集成测试、依赖和报告。

外层升级依赖时，先验证集成行为，再提交子模块引用；引用的核心提交必须
已从远端可获得。未提交的源码修改不能作为已交付的指针。
原始输入、历史收据、已发布版本和冻结研究产物保留，不覆盖。

推送标签须精确指定对应版本，如 `git push origin refs/tags/v1.0.0`；
不使用 `git push --tags` 顺带发送历史标签。已有标签保持原名称与指向；
缺少标签的历史提交仅在具有独立交付或复现价值时评估补充，不按提交数量
或远端缺口批量补齐。新增本地标签与推送分别评估，候选名称、提交、理由及
工作流影响明确后执行。后续治理在新的提交中维护，不重发已有版本。
