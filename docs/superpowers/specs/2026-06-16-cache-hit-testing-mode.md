# Cache Hit 测试模式设计文档

**日期：** 2026-06-16  
**状态：** 待实现

## 背景

现有的 `token_plan_test.py` 主要用于测试 fresh input 场景，每次请求使用不同的输入文件（通过 `gen_test_inputs.py` 生成带唯一 prefix 的变体）。为了测试 API 的 prompt caching 行为和统计 cache hit 情况，需要添加一种模式，让测试工具重复使用相同的 input。

## 目标

为 `token_plan_test.py` 添加 cache hit 测试模式，让用户可以选择：
- **fresh 模式**（默认）：轮询所有输入文件，每次请求使用不同的 input
- **full-hit 模式**：所有请求重复使用同一个 input 文件，测试 100% cache hit 场景

## 设计方案

### 方案选择

**方案 A：生成阶段处理**
- 在 `gen_test_inputs.py` 中生成相同内容的文件
- 优点：无需修改测试逻辑
- 缺点：不灵活，浪费磁盘空间，不符合实际场景

**方案 B：测试阶段处理（采用）**
- 在 `token_plan_test.py` 中添加参数控制文件选择策略
- 优点：灵活、节省资源、符合真实业务场景（后续请求重用相同 prompt）
- 缺点：需要修改测试逻辑（但改动很小）

### 技术设计

#### 1. 命令行参数

在 `token_plan_test.py` 的 `main()` 函数中添加：

```python
parser.add_argument(
    "--cache-mode",
    choices=["fresh", "full-hit"],
    default="fresh",
    help="Cache testing mode: 'fresh' rotates through all inputs (default), "
         "'full-hit' reuses the same input for all requests"
)
```

#### 2. LoadTester 类修改

**构造函数：**
```python
def __init__(self, api_client, stats: Statistics, cache_mode: str = "fresh"):
    self.api_client = api_client
    self.stats = stats
    self.cache_mode = cache_mode
```

**run() 方法修改：**
- 在开始测试前，如果是 `full-hit` 模式，打印提示信息
- 修改文件选择逻辑：

```python
# 现有逻辑（fresh 模式）
file_index = (request_id - 1) % len(input_files)

# 修改为
if self.cache_mode == "full-hit":
    file_index = 0  # 始终使用第一个文件
else:
    file_index = (request_id - 1) % len(input_files)
```

- 在打印请求信息时，如果是 `full-hit` 模式且 `request_id > 1`，添加 `(reusing for cache test)` 提示

#### 3. main() 函数修改

将 `cache_mode` 参数传递给 `LoadTester`：

```python
tester = LoadTester(
    api_client=api_client, 
    stats=stats, 
    cache_mode=args.cache_mode
)
```

### 使用方式

**fresh 模式（默认，现有行为）：**
```bash
python token_plan_test.py --inputs ./inputs --plan my_plan --max 100

# 或显式指定
python token_plan_test.py --inputs ./inputs --plan my_plan --max 100 --cache-mode fresh
```

**full-hit 模式（新增）：**
```bash
python token_plan_test.py --inputs ./inputs --plan my_plan --max 100 --cache-mode full-hit
```

### 预期行为

#### fresh 模式
- 轮询所有输入文件：第 1 次用 `input_00001.txt`，第 2 次用 `input_00002.txt`，以此类推
- 当请求数超过文件数时，循环回到第一个文件
- 如果文件是用 `gen_test_inputs.py` 生成的（带唯一 prefix），则每次请求都不会命中 cache

**输出示例：**
```
Found 1000 input files
Starting load test with max 100 requests
Cache mode: fresh

[1/100] input_00001.txt
  Status: 200
  Input tokens: 172079, Output tokens: 20
    (Fresh: 172079, Cache hit: 0)
  Latency: 33.23s

[2/100] input_00002.txt
  Status: 200
  Input tokens: 172080, Output tokens: 19
    (Fresh: 172080, Cache hit: 0)
  Latency: 31.45s
```

#### full-hit 模式
- 所有请求都使用同一个文件（第一个文件）
- 第一次请求：全部是 fresh input，建立 cache
- 后续请求：大部分 token 会命中 cache（具体比例取决于 API 的 cache 策略）

**输出示例：**
```
Found 1000 input files
Starting load test with max 100 requests
Cache mode: full-hit (all requests will reuse the same input)

[1/100] input_00001.txt
  Status: 200
  Input tokens: 172079, Output tokens: 20
    (Fresh: 172079, Cache hit: 0)
  Latency: 33.23s

[2/100] input_00001.txt (reusing for cache test)
  Status: 200
  Input tokens: 172079, Output tokens: 19
    (Fresh: 5000, Cache hit: 167079)
  Latency: 25.67s

[3/100] input_00001.txt (reusing for cache test)
  Status: 200
  Input tokens: 172079, Output tokens: 18
    (Fresh: 5000, Cache hit: 167079)
  Latency: 24.89s
```

**最终报告示例（full-hit 模式）：**
```
========== Token Plan Test Report ==========

Request Statistics:
  Total requests: 100
  Successful: 100
  Failed: 0
  Success rate: 100.0%

Token Consumption:
  Total input tokens: 17,207,900
    - Fresh input: 667,079 (第1次 172079 + 后续99次×5000)
    - Cache hit: 16,540,821 (后续99次×167079)
  Total output tokens: 1,950
  Total tokens: 17,209,850
  Avg tokens/request: 172,099

========== End of Report ==========
```

### 兼容性

- **Anthropic Messages API**：支持 prompt caching，会看到明显的 cache hit 统计
- **OpenAI Completions API**：不支持 cache 统计，cache 相关字段始终为 0，但测试逻辑仍然有效（可以测试重复请求的延迟和行为）

### 测试场景

#### 测试 cache 命中率
```bash
# 先跑 100 次 full-hit，观察 cache hit 比例
python token_plan_test.py --inputs ./inputs --plan minimax_anthropic --max 100 --cache-mode full-hit
```

#### 对比 fresh vs cache hit 的延迟差异
```bash
# 1. fresh 模式
python token_plan_test.py --inputs ./inputs --plan minimax_anthropic --max 100 --cache-mode fresh

# 2. full-hit 模式
python token_plan_test.py --inputs ./inputs --plan minimax_anthropic --max 100 --cache-mode full-hit

# 对比两次测试的 Latency 统计（Avg、Median、P95）
```

#### 测试不同 plan 的 cache 行为
```bash
# Anthropic 协议（支持 cache）
python token_plan_test.py --inputs ./inputs --plan minimax_anthropic --max 50 --cache-mode full-hit

# OpenAI 协议（不支持 cache 统计）
python token_plan_test.py --inputs ./inputs --plan minimax_openai --max 50 --cache-mode full-hit
```

## 实现清单

1. **修改 `LoadTester.__init__()`**：添加 `cache_mode` 参数
2. **修改 `LoadTester.run()`**：
   - 添加 cache mode 提示输出
   - 修改文件选择逻辑（根据 `cache_mode`）
   - 修改请求输出提示（`full-hit` 模式下添加 "reusing for cache test"）
3. **修改 `main()`**：
   - 添加 `--cache-mode` 参数解析
   - 传递 `cache_mode` 给 `LoadTester`
4. **更新 README.md**：添加 `--cache-mode` 参数说明和使用示例

## 未来扩展

如果需要更灵活的 cache 测试场景，可以添加更多模式：
- `mixed` 模式：部分请求 cache hit，部分 fresh（比如每 N 次请求切换一个文件）
- `--cache-ratio 0.5`：指定 cache hit 比例（50% 的请求重用，50% 使用新文件）

但目前 `fresh` 和 `full-hit` 两种模式已经可以覆盖主要测试场景。
