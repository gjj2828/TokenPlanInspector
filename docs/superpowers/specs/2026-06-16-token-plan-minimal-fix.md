# Token Plan 限额测试工具 — 最小修复设计

**项目**：Token Plan 限额测试工具
**日期**：2026-06-16
**版本**：2.0(基于 2026-06-12 v1.0)
**范围**：最小修复,让已落地的设计真正可运行

---

## 背景

2026-06-12 v1.0 设计已落地为代码,但存在以下问题:

1. `token_plan_test.py` 的 `main()` 子命令路由为空(`pass`),CLI 能解析但 `pregen` / `run` 静默失败
2. `Statistics` 类只有 `pass`,但 `LoadTester` 和 `Reporter` 已按完整 API 调用,运行时立即抛 `AttributeError`
3. 集成测试未实际编写
4. README 中的命令形式与代码中 CLI 形态不一致

本次修复范围**仅**解决 #1 和 #2,顺便完成 README / design-context.md 与代码现状对齐,加一份 smoke test。不修改任何业务逻辑类(PromptGenerator / InputPregen / LoadTester / Reporter)的现有实现。

## 核心架构变更

### 旧架构(v1.0,问题架构)

```
token_plan_test.py
├── PromptGenerator
├── InputPregen
├── APIClient
├── LoadTester
├── Statistics       ← 空壳
├── Reporter
└── main()
    ├── pregen_command()  ← pass
    └── run_command()     ← pass
```

### 新架构(v2.0,本次修复目标)

```
TokenPlan/
├── token_plan_test.py    # 压测工具入口(原 main() 的 run 部分)
├── gen_inputs.py          # 输入生成工具入口(原 main() 的 pregen 部分)
├── core.py                # APIClient + 配置加载(token plan 注册表)
├── tokenplan.toml         # 配置文件(token plan 注册表 + pregen plan 指向)
├── tokenplan.toml.example # 同上但只放占位符(提交进 git)
├── requirements.txt       # anthropic + tomli(Python < 3.11)
├── tests/
│   ├── test_prompts.py    # 现有,改 import
│   └── test_cli_smoke.py  # 新增
└── .gitignore             # 加一条:忽略 tokenplan.toml
```

**两个脚本各自是独立入口**,互不依赖,各自带 argparse。无 dispatcher,无 argparse 子命令。

## token plan 注册表设计

### 为什么需要

压测目标(token plan)在每次测试中**必须显式指定**——这是测试的**因变量**,不能有默认值。同时,API 凭据手输命令行繁琐且容易出错。

解决:**配置文件里维护一份 token plan 列表**,两个脚本都从配置里取,但取法不同:

| 脚本 | 取法 | 默认值 |
|---|---|---|
| `gen_inputs.py` | 配置 `[pregen].plan` 字段 | 配置决定 |
| `token_plan_test.py` | CLI `--plan <name>` | **必填,无默认** |

### 配置文件格式

`tokenplan.toml`(项目根):

```toml
[token_plans.example]
auth_token = "your_auth_token_here"
base_url = "https://api.minimaxi.com/anthropic"
model = "MiniMax-M2.7"

[pregen]
plan = "example"
```

`tokenplan.toml.example`(提交进 git):

```toml
[token_plans.example]
auth_token = "your_auth_token_here"
base_url = "https://api.minimaxi.com/anthropic"
model = "MiniMax-M2.7"

[pregen]
plan = "example"
```

### 解析规则

- 配置文件读不到 → print 期望路径 + `sys.exit(1)`
- `[pregen].plan` 不在 `[token_plans.*]` 里 → print 可用 plan 列表 + `sys.exit(1)`
- `--plan` 不在 `[token_plans.*]` 里 → print 可用 plan 列表 + `sys.exit(1)`
- 一个 token plan 必含三个字段:`auth_token` / `base_url` / `model`;任一缺失 → 报错退出

## 各脚本接口

### `gen_inputs.py`

```
python gen_inputs.py --out DIR [--count 1000] [--tokens 100000] [--overwrite] [--config tokenplan.toml]
```

| 参数 | 必填 | 默认 | 说明 |
|---|---|---|---|
| `--out` | 是 | — | 输出目录 |
| `--count` | 否 | 1000 | 生成文件数 |
| `--tokens` | 否 | 100000 | 单文件目标 token 数 |
| `--overwrite` | 否 | False | 已存在目录是否覆盖 |
| `--config` | 否 | `tokenplan.toml`(CWD) | 配置文件路径 |

行为:读 `tokenplan.toml` → 取 `[pregen].plan` → 查 token plan → 构造 APIClient + PromptGenerator + InputPregen → 执行 `InputPregen.generate_inputs()`。

### `token_plan_test.py`

```
python token_plan_test.py --inputs DIR --plan NAME [--max 100] [--max-tokens 2048] [--config tokenplan.toml]
```

| 参数 | 必填 | 默认 | 说明 |
|---|---|---|---|
| `--inputs` | 是 | — | 输入文件目录 |
| `--plan` | **是** | **无默认** | token plan 名字 |
| `--max` | 否 | 100 | 最大请求数 |
| `--max-tokens` | 否 | 2048 | 输出 token 上限 |
| `--config` | 否 | `tokenplan.toml`(CWD) | 配置文件路径 |

行为:读 `tokenplan.toml` → 查 `[token_plans.<--plan>]` → 构造 APIClient + Statistics → LoadTester.run() → Reporter.print()。

**显式无默认**的参数:`--plan`。`MINIMAX_AUTH_TOKEN` 环境变量在 `token_plan_test.py` 中**不读**(避免隐式默认值)。

### `core.py`

公开 API:

```python
class APIClient:
    """封装 MiniMax API 调用。构造签名与 v1.0 一致。"""
    def __init__(self, base_url: str, auth_token: str, model: str): ...
    def call(self, prompt: str, max_tokens: int = 2048) -> dict: ...

def load_config(path: str = "tokenplan.toml") -> dict:
    """读 TOML 配置并解析,返回 dict。失败抛 ConfigError。"""

def get_token_plan(config: dict, name: str) -> dict | None:
    """查 [token_plans.<name>],找不到返回 None。"""

class ConfigError(Exception):
    """配置相关错误的统一异常类型。"""
```

## Statistics 类 API

放在 `token_plan_test.py` 里,实现按 `LoadTester` 和 `Reporter` 现有调用反推:

### 状态属性

| 属性 | 类型 | 说明 |
|---|---|---|
| `total_requests` | int | 总请求数 |
| `successful_requests` | int | 成功数 |
| `failed_requests` | int | 失败数 |
| `total_input_tokens` | int | 输入 token 总数 |
| `total_output_tokens` | int | 输出 token 总数 |
| `latencies` | list[float] | 每次请求延迟(秒) |
| `error_codes` | dict[int, int] | {状态码: 次数},含 0 表示非 APIStatusError |
| `first_error_request_id` | int \| None | 首次失败的请求 ID |
| `first_error_details` | dict \| None | 首次失败的详情 `{request_id, status_code, message}` |

### 方法

| 方法 | 返回 | 说明 |
|---|---|---|
| `record_success(input_tokens, output_tokens, latency)` | None | 累计成功计数和延迟 |
| `record_error(request_id, status_code, message)` | None | 累计失败计数,首次失败时设置 `first_error_*` |
| `get_success_rate()` | float | 成功率百分比(0-100) |
| `get_total_tokens()` | int | `total_input_tokens + total_output_tokens` |
| `get_avg_tokens_per_request()` | float | 平均每请求 token |
| `get_avg_latency()` | float | 平均延迟(秒) |
| `get_median_latency()` | float | 中位延迟(秒) |
| `get_percentile_latency(p: int)` | float | P 分位延迟(秒) |

P95 / 中位数**手写**(避免引入 numpy),算法用 sorted + linear interpolation。

## 错误处理

| 情况 | 行为 | 退出码 |
|---|---|---|
| 配置文件不存在 | print 期望路径 + ConfigError | 1 |
| 配置文件 TOML 语法错 | print 错误 + ConfigError | 1 |
| `[pregen].plan` / `--plan` 找不到 | print 可用 plan 列表 + ConfigError | 1 |
| token plan 缺字段 | print 哪个 plan 缺哪个字段 + ConfigError | 1 |
| `token_plan_test.py` 缺 `--plan` 或 `--inputs` | argparse 报错 | 2(argparse 默认) |
| `token_plan_test.py` `--inputs` 目录无 `input_*.txt` | LoadTester print 错误,返回 False → main 退出 | 1 |
| API 调用失败(网络 / 限速) | 记录到 Statistics,继续跑 | 不退出 |
| `gen_inputs.py` `--out` 已存在无 `--overwrite` | InputPregen 处理,返回 False | 1 |

## 测试

### 已有 `tests/test_prompts.py`

调整 import 指向新模块位置:`from gen_inputs import PromptGenerator`。

### 新增 `tests/test_cli_smoke.py`

**目标**:验证 `token_plan_test.py` 端到端能跑通(从 CLI 入口到错误退出)。

**步骤**:
1. 在 `tmp_path` 写一份最小 `tokenplan.toml`,含一个 `[token_plans.example]`
2. `subprocess.run([sys.executable, "token_plan_test.py", "--inputs", str(tmp_empty), "--plan", "example", "--config", str(tmp_path / "tokenplan.toml")])`
3. 断言:退出码 1
4. 断言:stdout 或 stderr 包含 "No input files found"

**不依赖网络**:因 inputs 目录空,LoadTester 在发请求前就 fail。

**其他 smoke test 不写**:`gen_inputs.py` 跑通需要真实 API 调用,不做网络依赖的集成测试。

## 实施顺序

1. 加 `requirements.txt`(`anthropic` + `tomli`)
2. 改 `.gitignore`(忽略 `tokenplan.toml`)
3. 写 `tokenplan.toml.example`
4. 创建 `core.py`(搬 APIClient + 加配置加载)
5. 创建 `gen_inputs.py`(搬 PromptGenerator + InputPregen + main)
6. 改 `token_plan_test.py`(删 PromptGenerator / InputPregen / APIClient;补 Statistics;改 main)
7. 改 `tests/test_prompts.py`(改 import)
8. 创建 `tests/test_cli_smoke.py`
9. 改 `README.md`(命令入口、token plan 概念)
10. 改 `design-context.md`(项目结构 + 流程位置)
11. 跑一遍:`pytest tests/ -v`

## 明确**不做**的事

- ❌ 修改 PromptGenerator / InputPregen / LoadTester / Reporter 的现有实现
- ❌ 集成测试(用 mock APIClient 跑完整流程)
- ❌ 修改 §1-§6 spec 正文(已落地为代码,不动)
- ❌ 引入除 `tomli` 之外的新依赖
- ❌ 实现 `${ENV_VAR}` 占位符展开(配置里直接写字符串)
- ❌ Bump Python 最低版本(保持 3.8+,`tomli` 做 3.8-3.10 后备)
- ❌ 把 `gen_inputs.py` 改成可选接受 CLI 覆盖 API 配置

## 设计决策记录

| 决定 | 理由 |
|---|---|
| 拆 `pregen` 为独立脚本而非子命令 | 用户明确:token_plan_test 是测试工具,gen_inputs 是输入准备工具,生命周期不同 |
| token plan 注册表(配置多份)而非单份配置 | 用户提出:命令行传 API 信息繁琐;注册表 + 命名引用更清爽 |
| `--plan` 无默认 | 用户明确:测试目标不能有隐式默认值,避免"自动选了某个模型" |
| `token_plan_test.py` 不读 `MINIMAX_AUTH_TOKEN` 环境变量 | 同上:任何形式的隐式默认都违反原则 |
| 配置文件用 TOML 格式 | 用户确认;主流 Python 项目标准;易手写 |
| 项目本地 `./tokenplan.toml` 而非 `~/.config/...` | 与项目绑定,不在系统上堆配置 |
| 真实 token 不提交进 git | 通过 `.gitignore` 忽略 + `.example` 模板实现 |

---

**设计状态**:已通过用户评审,等待实现
**下一步**:实现计划 → 用户评审计划 → 实施
