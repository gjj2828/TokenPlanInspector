# Token Plan 限额测试工具 — 完整设计 Spec

**日期**：2026-06-12  
**版本**：1.0  
**设计状态**：架构 + §2 已批准，§3-§6 待完成

---

## 项目目标

构建一个工具，通过持续调用 MiniMax 平台的 LLM API（经 Anthropic Python SDK），触发 Token Plan 的**周期配额（天/月）**，期间统计 API 调用次数和 token 消耗，帮助用户定位自己的 plan 在多少调用/多少 token 处触顶。

---

# §1 架构设计

## 总体架构

**单文件方案**：`token_plan_test.py`

**两个独立子命令**：

```
python token_plan_test.py pregen [options]    # 生成输入文件
python token_plan_test.py run [options]       # 执行压测
```

**内部组织**：

```
token_plan_test.py
├── PromptGenerator        # 提示词库、轮换逻辑
├── InputPregen           # 预生成模块（§2）
├── APIClient             # MiniMax API 调用封装
├── LoadTester            # 压测主循环（§3）
├── Statistics            # 统计计算（§4）
├── Reporter              # 报告生成（§4）
└── main()
    ├── pregen_command()
    └── run_command()
```

## 设计原则

1. **单职责**：每个类/模块独立完成一个功能
2. **独立调用**：两个子命令可单独运行，无依赖
3. **简化**：无 ORM、无配置文件、不输出 JSONL（除非用户要求）
4. **可观测**：实时控制台进度 + 最终汇总报告

## 安全边界

仅"请求数上限"作为停止条件（`--max` 参数）。无速率限制（RPM/TPM）实现。

---

# §2 预生成模块（Input Generation）

## 概述

`pregen` 子命令通过调用 LLM 生成 1000 个多样化文本文件（每个约 100k token），为后续的 `run` 子命令提供输入。

**核心设计目标**：
1. 避免提示词缓存命中 — 每个文件对应不同生成提示词
2. 简化 token 估算 — 粗估可接受
3. 独立文件输出 — 每个文件作为独立 `.txt`

## 设计细节

### 2.1 提示词库与轮换策略

维护内置的多样提示词列表（约 30-50 条），涵盖不同风格：

```python
PROMPTS = [
    "Write a comprehensive technical article about...",
    "Create a detailed tutorial for...",
    "Compose a creative story set in...",
    "Generate API documentation for...",
    "Explain a complex scientific concept...",
    "Write a business case study about...",
    "Produce a philosophical essay on...",
    # ... 共 30-50 条
]
```

**轮换机制**：

```python
selected_prompt = PROMPTS[file_index % len(PROMPTS)]
full_prompt = f"{selected_prompt} Output ~100k tokens."
```

**缓存避免原理**：前 50 个文件的提示词开头完全不同 → 缓存键不同 → 缓存命中概率极低。

### 2.2 生成流程

```
for i in range(1, count + 1):
    prompt = PROMPTS[i % len(PROMPTS)]
    full_prompt = f"{prompt} Output ~{target_tokens} tokens."
    
    response = llm_call(prompt=full_prompt, model=model)
    
    text = response.content
    est_tokens = len(text) // 4  # 粗估
    
    save_file(f"input_{i:05d}.txt", text)
    log_progress(i, est_tokens)
```

### 2.3 Token 估算

- **策略**：`estimated_tokens = len(text_chars) / 4`
- **精度目标**：±10% 以内
- **理由**：快速粗估，避免额外 API 调用

### 2.4 文件存储

```
./inputs/
  input_00001.txt    (~100k token 文本)
  input_00002.txt
  ...
  input_01000.txt
```

- 格式：纯文本（UTF-8）
- 命名：五位补零序号
- 内容：LLM 生成的原始文本

### 2.5 错误处理

| 场景 | 处理 |
|------|------|
| API 失败（网络、超时） | 记录警告，跳过，继续 |
| 文本过短（< 80k token） | 记录警告，接受 |
| 认证错误 | 中止 |
| 磁盘错误 | 中止 |

### 2.6 命令行接口

```bash
python token_plan_test.py pregen \
  --out ./inputs \
  --count 1000 \
  --tokens 100000 \
  [--overwrite]
```

**参数**：
- `--out <PATH>` — 输出目录（必须）
- `--count <N>` — 生成文件数，默认 1000
- `--tokens <N>` — 目标 token 数/文件，默认 100000
- `--overwrite` — 覆盖已存在目录（可选）

**控制台输出示例**：

```
[1/1000] Generated input_00001.txt (98765 chars ≈ 24691 tokens)
...
[1000/1000] Generated input_01000.txt (101234 chars ≈ 25308 tokens)

Completed: 1000 files, ~24.8M total tokens estimated
```

### 2.7 Fallback（缓存命中时）

如果实际测试发现缓存仍有命中，启用可选序列号前缀：

```python
if USE_SECTION_PREFIX:
    text = f"Section {i:05d}:\n{generated_text}"
```

---

# §3 压测运行模块（Load Testing）

## 概述

`run` 子命令逐个读取 `./inputs/` 目录下的文件，持续调用 MiniMax API，直到达到请求数上限。期间统计 token 消耗和错误情况。

## 设计细节

### 3.1 主循环结构

```
初始化统计器、API 客户端
列出 inputs/ 下的所有文件（排序）

max_requests = 100  # 可配置

for request_id in range(1, max_requests + 1):
    file_index = (request_id - 1) % len(input_files)
    input_file = input_files[file_index]
    
    read file content
    
    try:
        response = api_call(
            prompt=content,
            max_tokens=2048,
            model=model
        )
        update_stats(
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
            latency=elapsed_time
        )
    except APIError as e:
        record_error(request_id, error_code, error_msg)
        continue  # 遇错继续
    
    print_progress(request_id / max_requests)

print_final_report()
```

### 3.2 API 客户端封装

```python
class APIClient:
    def __init__(self, base_url, auth_token, model):
        self.client = Anthropic(
            api_key=auth_token,
            base_url=base_url
        )
        self.model = model
    
    def call(self, prompt, max_tokens):
        # 调用 create() 方法
        # 返回 response 对象（包含 usage）
        # 捕获异常，返回错误对象
```

### 3.3 输入轮换

- **单向轮换**：请求数 = request_id，输入文件 = `input_files[request_id % len(input_files)]`
- **原因**：可以用少于 1000 个请求测试（`--max 100`），仍覆盖所有输入文件

### 3.4 错误处理与恢复

- **捕获异常**：`anthropic.APIStatusError`（包含 `status_code`、`message`）
- **429 限速**：记录，继续下一请求（不重试）
- **认证错误（401）**：记录，继续
- **服务错误（5xx）**：记录，继续
- **网络错误**：记录，继续

### 3.5 实时输出

```
[1/100] Request to input_00001.txt
  Status: 200
  Input tokens: 25123, Output tokens: 2048
  Latency: 2.34s
  
[2/100] Request to input_00002.txt
  Status: 200
  Input tokens: 25456, Output tokens: 2048
  Latency: 2.41s
  
[3/100] Request to input_00003.txt
  Status: 429 (Rate limited)
  Continuing...

...

[100/100] Complete
```

### 3.6 命令行接口

```bash
python token_plan_test.py run \
  --inputs ./inputs \
  --max 100 \
  --model MiniMax-M2.7 \
  [--max-tokens 2048] \
  [--base-url https://api.minimaxi.com/anthropic] \
  [--auth-token $MINIMAX_AUTH_TOKEN]
```

**参数**：
- `--inputs <PATH>` — 输入文件目录（必须）
- `--max <N>` — 最大请求数，默认 100
- `--model <STR>` — 模型名称，默认 MiniMax-M2.7
- `--max-tokens <N>` — 输出 token 上限，默认 2048
- `--base-url <URL>` — API base URL，默认 https://api.minimaxi.com/anthropic
- `--auth-token <STR>` — 认证 token（环境变量或参数）

---

# §4 统计与报告模块

## 概述

在 `run` 命令完成后，生成一份汇总报告，包含总调用数、总 token 消耗、平均耗时、错误分布等。

## 设计细节

### 4.1 统计指标

在运行过程中收集：

```python
class Statistics:
    total_requests = 0           # 总请求数
    successful_requests = 0      # 成功请求数
    failed_requests = 0          # 失败请求数
    
    total_input_tokens = 0       # 总输入 token
    total_output_tokens = 0      # 总输出 token
    total_tokens = 0             # 总 token（输入+输出）
    
    latencies = []               # 每个请求的耗时列表
    
    error_codes = {}             # 错误码 -> 出现次数
    first_error_request_id = None # 首次错误的请求号
    first_error = None           # 首次错误详情
```

### 4.2 计算聚合指标

```python
def compute_report():
    avg_latency = mean(latencies)
    median_latency = median(latencies)
    p95_latency = percentile(latencies, 95)
    
    avg_tokens_per_request = total_tokens / total_requests
    
    error_summary = format_error_distribution(error_codes)
    
    return Report(...)
```

### 4.3 汇总报告格式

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
  
Latency:
  Avg: 2.38s
  Median: 2.35s
  P95: 2.98s
  Min: 1.84s
  Max: 4.12s
  
Error Distribution:
  429 (Rate Limited): 2 times
  500 (Server Error): 1 time
  
First Error:
  Request #15: 429 - "Rate limit exceeded"
  
========== End of Report ==========
```

### 4.4 输出目标

- **默认**：控制台输出
- **可选**：保存到 `report.txt` 或 JSON（用户选择）

---

# §5 错误处理与重试策略

## 原则

- **持续运行**：遇错不停，继续下一个请求
- **无重试机制**：单次失败就记录，不重试（简化设计）
- **完整错误日志**：记录错误码、消息、请求号

## 错误分类

| 错误码 | 含义 | 处理 |
|--------|------|------|
| 400 | 请求格式错误 | 记录，继续 |
| 401 | 认证失败 | 记录，继续 |
| 429 | 限速/配额 | 记录，继续 |
| 500+ | 服务错误 | 记录，继续 |
| 网络/超时 | 连接问题 | 记录，继续 |

## 异常捕获

```python
try:
    response = api_client.call(...)
except anthropic.APIStatusError as e:
    error_record = {
        'request_id': req_id,
        'status_code': e.status_code,
        'message': str(e),
        'timestamp': now()
    }
    stats.record_error(error_record)
except Exception as e:
    # 其他未知异常
    stats.record_error({
        'request_id': req_id,
        'error': 'UNKNOWN',
        'message': str(e)
    })
```

---

# §6 测试策略

## 单元测试

### 6.1 PromptGenerator

```python
test_prompt_selection()      # 验证轮换逻辑
test_prompt_diversity()      # 验证前 N 个提示词不同
```

### 6.2 InputPregen

```python
test_token_estimation()      # 验证字符/4 的合理性
test_file_naming()           # 验证五位补零
test_error_handling()        # 网络失败时的跳过
```

### 6.3 Statistics

```python
test_aggregation()           # 验证平均值、百分位等计算
test_error_recording()       # 验证错误分类统计
```

## 集成测试

### 6.4 完整流程（可选，需要真实 API）

```python
test_full_pregen_run()       # 生成 10 个文件，验证数量、大小
test_full_load_test_run()    # 运行 10 个请求，验证统计
```

## 手动验证清单

- [ ] `pregen --count 10` 生成 10 个文件，检查大小和内容
- [ ] `run --inputs ./inputs --max 10` 运行 10 个请求，检查控制台输出
- [ ] 观察最终报告格式是否清晰
- [ ] 验证错误处理（模拟 API 错误，观察是否继续）

---

## 设计总结表

| 项 | 取值 |
|---|---|
| API 目标 | MiniMax（经 Anthropic Python SDK） |
| Base URL | `https://api.minimaxi.com/anthropic` |
| 模型 | CLI 参数指定，默认 `MiniMax-M2.7` |
| 限额目标 | 周期配额（天/月），不是 RPM/TPM |
| 停止条件 | 持续运行，遇错继续，达到请求数上限停止 |
| 并发模型 | 顺序执行 |
| 输入来源 | 1000 条预生成 ~100k token 文件 |
| 输出 token | `max_tokens=2048` |
| 实时输出 | 控制台进度 + 错误告警 |
| 收尾输出 | 汇总报告（总调用/总 token/平均耗时/错误码分布） |
| 日志文件 | 不写 JSONL（用户选择时另行考虑） |
| 项目结构 | 单脚本 + argparse 子命令 |
| 安全边界 | 仅"请求数上限" |

---

**设计状态**：§1-§6 已完成  
**下一步**：用户审查 spec，然后推进实现计划

