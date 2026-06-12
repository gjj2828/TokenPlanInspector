# Token Plan 限额测试工具

通过持续调用 MiniMax LLM API 来触发周期配额限制，统计 API 调用次数和 token 消耗。

## 快速开始

### 安装依赖

```bash
pip install anthropic
```

### 配置认证

```bash
export MINIMAX_AUTH_TOKEN="your_auth_token_here"
```

### 生成测试输入

```bash
python token_plan_test.py pregen --out ./inputs --count 1000 --tokens 100000
```

### 执行压测

```bash
python token_plan_test.py run --inputs ./inputs --max 100
```

## 命令参考

### pregen 子命令

生成多样化的测试输入文件。

```bash
python token_plan_test.py pregen \
  --out ./inputs \
  --count 1000 \
  --tokens 100000 \
  [--overwrite] \
  [--model MiniMax-M2.7] \
  [--auth-token YOUR_TOKEN]
```

**参数：**
- `--out` (必需): 输出目录
- `--count`: 生成文件数，默认 1000
- `--tokens`: 目标 token 数/文件，默认 100000
- `--overwrite`: 覆盖已存在的目录
- `--model`: 使用的模型，默认 MiniMax-M2.7
- `--auth-token`: 认证 token（或使用 MINIMAX_AUTH_TOKEN 环境变量）

### run 子命令

执行压测。

```bash
python token_plan_test.py run \
  --inputs ./inputs \
  --max 100 \
  [--model MiniMax-M2.7] \
  [--max-tokens 2048] \
  [--base-url https://api.minimaxi.com/anthropic] \
  [--auth-token YOUR_TOKEN]
```

**参数：**
- `--inputs` (必需): 输入文件目录
- `--max`: 最大请求数，默认 100
- `--model`: 使用的模型，默认 MiniMax-M2.7
- `--max-tokens`: 输出 token 上限，默认 2048
- `--base-url`: API base URL，默认 https://api.minimaxi.com/anthropic
- `--auth-token`: 认证 token（或使用 MINIMAX_AUTH_TOKEN 环境变量）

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
