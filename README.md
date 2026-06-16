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
# 编辑 tokenplan.toml,把 auth_token 替换成真实值
```

`tokenplan.toml` 已在 `.gitignore` 中,不会被提交。

### 3. 生成测试输入

```bash
python gen_inputs.py --out ./inputs --count 1000 --tokens 100000
```

读取 `tokenplan.toml` 的 `[pregen].plan` 字段,用对应 plan 的凭据调用 MiniMax 生成输入。

### 4. 执行压测

```bash
python token_plan_test.py --inputs ./inputs --plan my_plan --max 100
```

`--plan` 必填,指定要测的 token plan。配置中每个 plan 是一组凭据+模型+URL 的组合,适合在多个账号/模型间切换。

## 命令参考

### `gen_inputs.py` — 输入生成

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
- `--config`: 配置文件路径,默认 `./tokenplan.toml`

**API 配置**:全部从配置文件的 `[token_plans.<--plan>]` 段读取。**没有任何默认值**——必须显式指定 plan,避免误测。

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

## 输出示例

### pregen 输出

```
[1/1000] Generated input_00001.txt (98765 chars ≈ 24691 tokens)
[2/1000] Generated input_00002.txt (99234 chars ≈ 24808 tokens)
...

Completed: 1000 files, 0 errors
  Total chars: 99,234,567
  Est. total tokens: 24,808,641
  Avg tokens/file: 24,808
```

### run 输出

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
  Total output tokens: 204,800
  Total tokens: 2,717,100
  Avg tokens/request: 27,171

========== End of Report ==========
```

## 设计文档

详见 `docs/superpowers/specs/` 目录下的 §1-§6 设计文档。

## 测试

```bash
python -m pytest tests/ -v
```

## License

MIT
