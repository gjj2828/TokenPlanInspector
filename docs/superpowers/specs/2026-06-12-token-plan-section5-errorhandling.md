# Token Plan 限额测试工具 — §5 错误处理与重试策略

**日期**：2026-06-12  
**阶段**：§5 错误处理与重试策略  
**设计状态**：待确认

---

## 原则

- **持续运行**：遇错不停，继续下一个请求
- **无重试机制**：单次失败就记录，不重试（简化设计）
- **完整错误日志**：记录错误码、消息、请求号、时间戳

---

## 错误分类

| 错误码 | 含义 | 处理 |
|--------|------|------|
| 400 | 请求格式错误 | 记录，继续 |
| 401 | 认证失败 | 记录，继续 |
| 429 | 限速/配额 | 记录，继续 |
| 500+ | 服务错误 | 记录，继续 |
| 网络/超时 | 连接问题 | 记录，继续 |

---

## 异常捕获与处理

```python
try:
    response = api_client.call(prompt=content, max_tokens=2048)
    
    # 成功路径
    stats.update_success(
        input_tokens=response.usage.input_tokens,
        output_tokens=response.usage.output_tokens,
        latency=elapsed_time
    )
    
except anthropic.APIStatusError as e:
    # API 错误
    error_record = {
        'request_id': req_id,
        'status_code': e.status_code,
        'message': str(e),
        'timestamp': now()
    }
    stats.record_error(error_record)
    
except Exception as e:
    # 其他未知异常（网络、超时等）
    error_record = {
        'request_id': req_id,
        'error_type': 'UNKNOWN',
        'message': str(e),
        'timestamp': now()
    }
    stats.record_error(error_record)

# 无论成功或失败，继续下一个请求
```

---

## 错误恢复策略

- **不中止**：除认证错误外，不中止运行
- **不重试**：单次失败不重试，直接记录
- **汇总**：最后在报告中统计错误分布
- **记录首次**：捕捉第一次错误的请求号和详情

---

## 实现检查清单

- [ ] 实现异常捕获与分类
- [ ] 实现 record_error 方法
- [ ] 实现错误分布统计
- [ ] 实现首次错误记录
- [ ] 单元测试：错误捕获和统计

