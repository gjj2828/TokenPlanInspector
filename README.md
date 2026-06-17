# Token Plan 限额测试工具

通过持续调用 MiniMax LLM API 来触发周期配额限制，统计 API 调用次数和 token 消耗。

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置 token plan

```bash
cp tokenplan.toml.example tokenplan.toml
# 编辑 tokenplan.toml,把 api_key 替换成真实值
```

`tokenplan.toml` 已在 `.gitignore` 中,不会被提交。

### 3. 生成测试输入

**方案一：通过 API 调用生成（推荐用于小批量）**

```bash
python gen_inputs.py --out ./inputs --count 1000 --tokens 100000
```

读取 `tokenplan.toml` 的 `[pregen].plan` 字段,用对应 plan 的凭据调用 MiniMax 生成输入。

**方案二：基于基础文本批量生成变体（推荐用于大批量）**

```bash
# 一步生成：自动调用 API 生成 base.txt + 批量生成变体
python gen_test_inputs.py gen --out ./inputs --count 1000

# 或分两步：
# 1) 先生成基础文本（本地生成，无需 API）
python gen_base_text.py --out base.txt --size 400000

# 2) 基于基础文本生成变体
python gen_test_inputs.py gen --out ./inputs --count 1000 --base-file base.txt
```

方案二通过为每个文件添加唯一语义化 prefix (如 `双十一-支付系统-高性能重构方案#abc12345`)，确保每个请求都不会命中缓存。适合生成大量测试文件且避免 API 调用成本。

### 4. 执行压测

```bash
python token_plan_test.py --inputs ./inputs --plan my_plan --max 100
```

`--plan` 必填,指定要测的 token plan。配置中每个 plan 是一组凭据+模型+URL 的组合,适合在多个账号/模型间切换。

## 命令参考

### `gen_inputs.py` — API 调用输入生成

```bash
python gen_inputs.py \
  --out ./inputs \
  --count 1000 \
  --tokens 100000 \
  [--overwrite] \
  [--config tokenplan.toml]
```

**参数:**
- `--out` (必需): 输出目录
- `--count`: 生成文件数,默认 1000
- `--tokens`: 单文件目标 token 数,默认 100000
- `--overwrite`: 已存在目录是否覆盖
- `--config`: 配置文件路径,默认 `./tokenplan.toml`

**API 配置**:从配置文件读取,通过 `[pregen].plan` 字段选择。

### `gen_base_text.py` — 本地生成基础文本

```bash
python gen_base_text.py \
  [--out base.txt] \
  [--size 400000] \
  [--seed 42]
```

**参数:**
- `--out`: 输出文件路径,默认 `base.txt`
- `--size`: 目标字符数,默认 400000 (约 100k tokens)
- `--seed`: 随机种子,默认 42 (确保可重复性)

**特点**:纯本地生成,无需 API 调用,生成包含技术文章、代码示例的长文本。

### `gen_test_inputs.py` — 基于基础文本批量生成变体

```bash
# 完整流程(生成 base + 变体)
python gen_test_inputs.py gen \
  --out ./inputs \
  --count 1000 \
  [--base-file base.txt] \
  [--base-size 400000] \
  [--plan minimax_anthropic] \
  [--config tokenplan.toml] \
  [--overwrite]

# 仅生成基础文本(通过 API)
python gen_test_inputs.py gen-base \
  --out base.txt \
  [--base-size 400000] \
  [--plan minimax_anthropic] \
  [--config tokenplan.toml]

# 仅生成变体(基于已有 base.txt)
python gen_test_inputs.py gen-variants \
  --base base.txt \
  --out ./inputs \
  --count 1000 \
  [--overwrite]
```

**gen 子命令参数:**
- `--out` (必需): 输出目录
- `--count`: 变体文件数,默认 1000
- `--base-file`: 已有的基础文本文件路径(若指定则不调用 API)
- `--base-size`: 基础文本目标字符数(通过 API 生成时),默认 400000
- `--plan`: 使用的 token plan 名称,默认 `minimax_anthropic`
- `--config`: 配置文件路径,默认 `./tokenplan.toml`
- `--overwrite`: 覆盖已有输出目录

**工作原理:**为每个变体文件添加唯一语义化 prefix (如 `<!-- [双十一-高性能重构方案#abc12345] -->`),确保每个请求都不会命中 API 缓存。适合大批量生成测试输入。

### `token_plan_test.py` — 压测运行

```bash
python token_plan_test.py \
  --inputs ./inputs \
  --plan my_plan \
  --max 100 \
  [--max-tokens 2048] \
  [--config tokenplan.toml]
```

**参数:**
- `--inputs` (必需): 输入文件目录
- `--plan` (必需,无默认): token plan 名,对应 `tokenplan.toml` 中 `[token_plans.<name>]` 段
- `--max`: 最大请求数,默认 100
- `--max-tokens`: 输出 token 上限,默认 2048
- `--cache-mode`: Cache 测试模式,可选值:
  - `fresh`(默认): 轮询所有输入文件,每次请求使用不同的 input
  - `full-hit`: 所有请求重复使用第一个文件,测试 cache hit 场景
- `--token-info`: 打印 API 返回的完整 `usage` 对象结构(调试用,输出到 stderr),默认关闭
- `--config`: 配置文件路径,默认 `./tokenplan.toml`

**API 配置**:全部从配置文件的 `[token_plans.<--plan>]` 段读取。**没有任何默认值**——必须显式指定 plan,避免误测。

**中断处理:** 按 `Ctrl+C` 可随时中断测试。程序会优雅退出并基于已完成的请求生成统计报告，不会显示堆栈跟踪。

**测试 cache hit:**

```bash
# 测试 cache hit 模式（重复使用同一个 input）
python token_plan_test.py --inputs ./inputs --plan my_plan --max 100 --cache-mode full-hit
```

**对比 fresh vs cache hit:**

```bash
# 1. 测试 fresh 模式
python token_plan_test.py --inputs ./inputs --plan my_plan --max 50 --cache-mode fresh

# 2. 测试 full-hit 模式
python token_plan_test.py --inputs ./inputs --plan my_plan --max 50 --cache-mode full-hit

# 对比两次测试的 Latency 和 Cache hit 统计
```

**调试 token 统计问题:**

如果某个 plan 在 full-hit 模式下没有 cache 统计,可以用 `--token-info` 打印 API 返回的完整 `usage` 对象,对比两个 plan 的数据结构差异:

```bash
# 对比 plan A 和 plan B 的 API 返回 token 数据结构
python token_plan_test.py --inputs ./inputs --plan my_plan_a --max 3 --cache-mode full-hit --token-info
python token_plan_test.py --inputs ./inputs --plan my_plan_b --max 3 --cache-mode full-hit --token-info
```

debug 输出会写到 stderr(不会混入正常的请求日志),便于重定向查看。

## Token Plan 配置

`tokenplan.toml`(项目根):

```toml
# type 字段必填: anthropic-messages(Anthropic 协议) | openai-completions(OpenAI Chat Completions 协议)
# 注:"openai-completions" 指 /v1/chat/completions,非 OpenAI legacy /v1/completions

[token_plans.minimax_anthropic]
type = "anthropic-messages"
api_key = "sk-..."
base_url = "https://api.minimaxi.com/anthropic"
model = "MiniMax-M2.7"

[token_plans.minimax_openai]
type = "openai-completions"
api_key = "sk-..."
base_url = "https://api.minimaxi.com/v1"
model = "MiniMax-M2.7"

[pregen]
plan = "minimax_anthropic"
```

**必填字段:**
- `type` — 端点协议(`anthropic-messages` / `openai-completions`)
- `api_key` — 平台 API key
- `base_url` — API 端点 base URL
- `model` — 模型名

多 plan 设计便于:
- 测试不同账号(每个账号一个 plan)
- 测试不同模型(同 token、不同 model)
- 测试不同端点协议(同账号,anthropic vs openai)
- 切换 base URL(私有部署 vs 官方)

`gen_inputs.py` 用 `[pregen].plan` 指定的 plan,`token_plan_test.py` 用 `--plan` 指定的 plan。两者互不干扰。

`gen_test_inputs.py` 在生成基础文本时也使用 `--plan` 参数（或通过 `[pregen].plan`），但主要用途是批量生成带唯一 prefix 的变体文件。

## 输出示例

### gen_inputs.py 输出

```
[1/1000] Generated input_00001.txt (98765 chars ≈ 24691 tokens)
[2/1000] Generated input_00002.txt (99234 chars ≈ 24808 tokens)
...

Completed: 1000 files, 0 errors
  Total chars: 99,234,567
  Est. total tokens: 24,808,641
  Avg tokens/file: 24,808
```

### gen_base_text.py 输出

```
正在生成基础文本 (目标 400000 字符)...

[OK] 基础文本已生成: base.txt
   字符数: 401,234
   预估Token数: ~100,308
   行数: 1,523
   约 0.4 MB (文本)
```

### gen_test_inputs.py 输出

```
正在生成基础文本(目标约 400000 字符)...
  生成完成: 401234 字符 (约 100308 tokens)

开始生成 1000 个变体文件...
  [1/1000] input_00001.txt (401334 字符)
  [2/1000] input_00002.txt (401289 字符)
  ...
  [1000/1000] input_01000.txt (401312 字符)

完成! 共生成 1000 个文件
  输出目录: ./inputs
  每个文件大小: ~100328 tokens
```

### token_plan_test.py 输出

测试过程中，每次 API 调用后会显示实时累计统计：

```
[1/100] input_00001.txt
  Status: 200
  Input tokens: 172079, Output tokens: 20
  Latency: 33.23s

--- Cumulative Statistics ---
Requests: 1 successful, 0 failed, 1 total (100.0% success rate)
Tokens: 172,099 total (In: 172,079 [Fresh: 172,079, Cache: 0], Out: 20)
-----------------------------

[2/100] input_00002.txt
  Status: 200
  Input tokens: 5000, Output tokens: 19
    (Total input: 172080, Fresh: 5000, Cache hit: 167080)
  Latency: 25.67s

--- Cumulative Statistics ---
Requests: 2 successful, 0 failed, 2 total (100.0% success rate)
Tokens: 344,198 total (In: 344,159 [Fresh: 177,079, Cache: 167,080], Out: 39)
-----------------------------

...
```

测试完成后会生成完整报告：

```
========== Token Plan Test Report ==========

Execution Summary:
  Start time: 2026-06-12 14:30:00
  Duration: 5m 32s

Request Statistics:
  Total requests: 100
  Successful: 97
  Failed: 3
  Success rate: 97.0%

Token Consumption:
  Total input tokens: 2,512,300
    - Fresh input: 512,300
    - Cache hit: 2,000,000
  Total output tokens: 204,800
  Total tokens: 2,717,100
  Avg tokens/request: 27,171

Latency:
  Avg: 28.45s
  Median: 26.30s
  P95: 42.10s
  Min: 15.20s
  Max: 58.90s

========== End of Report ==========
```

**中断测试：** 按 `Ctrl+C` 可随时停止测试。程序会立即退出并生成基于已完成请求的统计报告：

```
[Interrupted by user]
Generating report based on completed requests...

========== Token Plan Test Report ==========
...
```

**Cache 统计说明：**
- **API Token 字段定义**（遵循 Anthropic API 标准）：
  - `input_tokens`: 仅包含 fresh tokens（未命中缓存的输入）
  - `cache_read_input_tokens`: 从 prompt cache 命中的 tokens
  - `cache_creation_input_tokens`: 写入 cache 的 tokens（首次请求）
- **统计计算**：
  - `Fresh input` = `input_tokens`（API 返回值）
  - `Cache hit` = `cache_read_input_tokens`（API 返回值）
  - `Total input tokens` = `input_tokens` + `cache_read_input_tokens`
- OpenAI 协议的 plan 不支持 cache 统计，cache 相关字段为 0

## 设计文档

详见 `docs/superpowers/specs/` 目录下的 §1-§6 设计文档。

## 测试

```bash
python -m pytest tests/ -v
```

## License

MIT
