# Token Plan 限额测试工具 — §3 压测运行模块

**日期**：2026-06-12  
**阶段**：§3 压测运行模块  
**设计状态**：待确认

---

## 概述

`run` 子命令逐个读取 `./inputs/` 目录下的文件，持续调用 MiniMax API，直到达到请求数上限。期间统计 token 消耗和错误情况。

---

## 主循环结构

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

---

## API 客户端封装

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
        # 捕获异常，返回错误对象或抛出
```

---

## 输入轮换策略

- **轮换机制**：`file_index = (request_id - 1) % len(input_files)`
- **效果**：即使只执行 100 个请求，也能循环覆盖所有 1000 个输入文件
- **示例**：
  - 请求 1 → input_00001.txt
  - 请求 2 → input_00002.txt
  - ...
  - 请求 100 → input_00100.txt
  - （如果 --max 1500）请求 101 → input_00001.txt（重新开始）

---

## 实时输出格式

控制台进度显示（每个请求一行）：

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

---

## 命令行接口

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
- `--base-url <URL>` — API base URL，默认 `https://api.minimaxi.com/anthropic`
- `--auth-token <STR>` — 认证 token（环境变量或参数）

---

## 实现检查清单

- [ ] 实现文件列表读取与排序
- [ ] 实现 API 客户端封装（基于 Anthropic SDK）
- [ ] 实现轮换逻辑和循环主体
- [ ] 实现耗时统计
- [ ] 实现错误捕获与记录
- [ ] 实现进度输出
- [ ] 实现 argparse 子命令与参数解析
- [ ] 集成 Statistics（§4）模块
- [ ] 集成 Reporter（§4）模块

