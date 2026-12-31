# 工程工具

本目录维护开发、安装诊断、产物核验和性能基准入口。这五个脚本随 sdist
分发，不依赖仓库的 `validation/`。包运行时不加载这些工具。

从核心库仓库根运行：

| 工具 | 用途 | 命令 |
|---|---|---|
| `check_core.py` | 检查源码归属/版本，选择完整或快速层，记录耗时，运行本地Docker验收 | `python tools/check_core.py`；`--scope all`；`--profile fast`；`--timings /新收据.json`；`--docker all --scope all --docker-output /全新目录` |
| `release_artifacts.py` | 核验版本、产物描述与摘要；封存同一候选 | `python tools/release_artifacts.py check-source`；`check-description`；`seal --commit <SHA>`；`verify --commit <SHA>` |
| `diagnose_chan.py` | 诊断目标解释器实际导入的包及安装元数据 | `python tools/diagnose_chan.py --expect 1.3.1 --json` |
| `verify_installed.py` | 在隔离模式核验已安装 wheel 的导入路径、版本与公开入口 | `python -I tools/verify_installed.py` |
| `benchmark.py` | 对显式输入测量批量与回放耗时、内存、结构规模 | `python tools/benchmark.py --help` |

`check_core.py` 支持从其他 cwd 通过绝对路径启动，并将本仓库源码路径
传给测试子进程。选择资产层时，完整仓库必须存在 `validation/tests/`；
缺目录或空测试集明确失败。安装诊断不注入源码、不自动安装。

`full`为默认，保留完整回放；`fast`只延后入口内显式列出的重型模块，
不将其登记为跳过后通过，也不改变默认发现范围。收据列出实际选中
用例及延后项，逐用例计时不替代理论覆盖率。`--ci-plan`和`--ci-gate`
由现有工作流调用，分别按事件分流和核对必要检查，不用于伪造本地
验收结论。纯文档修订由工作流对照上一标签后只验发行物。常规标签按[发版验收规则](../CONTRIBUTING.md#发版验收与标签-ci)
核对本地全量声明，缺证时执行全量。手动验收不发布。

Docker用法与环境边界统一见[CONTRIBUTING](../CONTRIBUTING.md#两层验收)。
镜像准备与容器源码验收复用此入口、现有依赖和测试，不新增管理文件。

`release_artifacts.py` 只核验和封存，不构建、不发布。标签参数仅在对应
版本发布时填写；日常治理不使用已有发布标签创建新产物。

真实行情验收、独立标注、候选扫描、图册与样本准备共 23 个工具位于
[validation/tools/](../validation/tools/README.md)，不进入 wheel/sdist。
`benchmark.py` 读取 Parquet 时同样需要可选 `pyarrow`，CSV 输入不需要。
诊断目标为聚宽时，必须使用目标环境的解释器，不能用本地结果替代。

## 现代开发质量检查

安装现有 `requirements-dev.txt` 后复用标准工具，不另加包装脚本：

```bash
python -m ruff check --no-cache src/chan tools tests validation/tools validation/tests
python -m coverage run --data-file /tmp/chan-core.coverage tools/check_core.py
python -m coverage report --data-file /tmp/chan-core.coverage
python -m build --no-isolation
python -m twine check --strict dist/*.whl dist/*.tar.gz
python tools/release_artifacts.py check-description
```

配置和覆盖率门槛统一在 pyproject。ruff 只检查未定义名称、无效导出及局部名称
错误，Python 3.6 语法继续由包契约检查。覆盖率、环境清单和临时日志放临时目录
或 CI 附件，不新增受版本管理的结果文件；验证结论追加既有验收索引。
`check-description` 在现代环境实际渲染 wheel/sdist 的 Markdown 描述并检查
HTTPS 链接及有效页内锚点；渲染器不可用时失败。旧运行时的版本/摘要验收
不依赖该开发工具。
