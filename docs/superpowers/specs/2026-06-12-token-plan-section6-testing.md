# Token Plan 限额测试工具 — §6 测试策略

**日期**：2026-06-12  
**阶段**：§6 测试策略  
**设计状态**：待确认

---

## 概述

涵盖单元测试、集成测试、手动验证三个层次，确保各模块功能正确、端到端流程完整。

---

## 单元测试

### PromptGenerator

```python
def test_prompt_selection():
    # 验证轮换逻辑：前 N 个请求选中不同的提示词
    gen = PromptGenerator()
    prompts_selected = [gen.select(i) for i in range(50)]
    assert len(set(prompts_selected)) == min(50, len(gen.PROMPTS))

def test_prompt_diversity():
    # 验证前 50 个提示词不重复
    gen = PromptGenerator()
    prompts = [gen.select(i) for i in range(50)]
    assert len(prompts) == len(set(prompts))
```

### InputPregen

```python
def test_token_estimation():
    # 验证字符数 / 4 的粗估逻辑
    text = "a" * 400  # 400 字符
    est = estimate_tokens(text)
    assert est == 100  # 400 / 4 = 100

def test_file_naming():
    # 验证五位补零命名
    assert format_filename(1) == "input_00001.txt"
    assert format_filename(1000) == "input_01000.txt"

def test_error_handling():
    # 模拟网络失败，验证是否跳过并继续
    # （需要 mock API 调用）
    pass
```

### Statistics

```python
def test_aggregation():
    # 验证平均值、中位数、百分位计算
    stats = Statistics()
    stats.latencies = [1.0, 2.0, 3.0, 4.0, 5.0]
    assert stats.avg_latency == 3.0
    assert stats.median_latency == 3.0
    assert stats.p95_latency >= 4.0

def test_error_recording():
    # 验证错误分类和统计
    stats = Statistics()
    stats.record_error({'status_code': 429})
    stats.record_error({'status_code': 429})
    stats.record_error({'status_code': 500})
    assert stats.error_codes[429] == 2
    assert stats.error_codes[500] == 1
```

### Reporter

```python
def test_report_generation():
    # 验证报告格式包含必要字段
    stats = Statistics()
    stats.total_requests = 100
    stats.successful_requests = 97
    report = Reporter(stats).generate()
    assert "100" in report
    assert "97" in report
    assert "Success rate" in report
```

---

## 集成测试（可选，需要真实 API）

### 完整流程

```python
def test_full_pregen_run():
    # 生成 10 个文件，验证数量、大小、内容
    # 需要真实 LLM API 调用
    pass

def test_full_load_test_run():
    # 运行 10 个请求，验证统计数据完整性
    # 需要真实 LLM API 调用
    pass
```

---

## 手动验证清单

### 预生成阶段

- [ ] 运行 `pregen --count 10 --out ./test_inputs`
- [ ] 验证生成 10 个文件
- [ ] 验证文件命名：`input_00001.txt` - `input_00010.txt`
- [ ] 验证每个文件大小 > 50KB（粗估 > 10k tokens）
- [ ] 验证控制台进度显示正确
- [ ] 验证最后的汇总（总文件数、总 token）

### 压测阶段

- [ ] 运行 `run --inputs ./test_inputs --max 5`
- [ ] 验证发出 5 个请求
- [ ] 验证每个请求的进度输出（状态、token、耗时）
- [ ] 验证最终报告包含：总请求数、成功率、token 统计、耗时分布

### 错误处理

- [ ] 故意输入错误的 `--inputs` 路径，验证错误提示
- [ ] 故意使用无效的 token，验证认证错误处理
- [ ] （可选）模拟 API 限速（429），验证继续运行

### 报告格式

- [ ] 验证报告包含所有关键字段
- [ ] 验证数字计算正确（总 token = 输入 + 输出）
- [ ] 验证汇总清晰易读

---

## 实现检查清单

- [ ] 编写单元测试（PromptGenerator、InputPregen、Statistics、Reporter）
- [ ] 配置测试运行器（pytest 或内置 unittest）
- [ ] 编写集成测试框架（标记为 `@pytest.mark.integration`，需 API 调用）
- [ ] 编写手动验证脚本或清单
- [ ] CI/CD 集成：单元测试必须通过

