# Token Plan 限额测试工具 — §4 统计与报告模块

**日期**：2026-06-12  
**阶段**：§4 统计与报告模块  
**设计状态**：待确认

---

## 概述

在 `run` 命令执行过程中持续收集统计数据，完成后生成一份汇总报告，包含总调用数、总 token 消耗、平均耗时、错误分布等。

---

## 统计指标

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

---

## 聚合指标计算

```python
def compute_report():
    avg_latency = mean(latencies)
    median_latency = median(latencies)
    p95_latency = percentile(latencies, 95)
    
    avg_tokens_per_request = total_tokens / total_requests
    
    error_summary = format_error_distribution(error_codes)
    
    return Report(...)
```

---

## 汇总报告格式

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

---

## 输出目标

- **默认**：输出到控制台
- **可选**：保存到 `report.txt`（用户选择）
- **不支持**：JSONL 输出（除非用户明确需要）

---

## Reporter 类

```python
class Reporter:
    def __init__(self, stats: Statistics):
        self.stats = stats
    
    def generate(self):
        # 构建报告字符串
        return report_text
    
    def print(self):
        # 输出到控制台
        pass
    
    def save(self, filepath):
        # 保存到文件
        pass
```

---

## 实现检查清单

- [ ] 实现 Statistics 类，支持 update_success/update_error 方法
- [ ] 实现聚合计算（平均值、百分位、最值）
- [ ] 实现 Reporter 类
- [ ] 实现报告生成、格式化
- [ ] 实现可选的文件保存
- [ ] 单元测试：聚合计算正确性

