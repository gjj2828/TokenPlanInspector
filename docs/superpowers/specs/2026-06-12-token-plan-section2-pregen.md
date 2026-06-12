# Token Plan 限额测试工具 — §2 预生成模块设计

**日期**：2026-06-12  
**阶段**：§2 预生成模块（输入文本生成）  
**设计状态**：已用户批准，待实现

---

## 概述

`pregen` 子命令通过调用 LLM 生成 1000 个多样化文本文件（每个约 100k token），为后续的 `run` 子命令提供输入。核心设计目标：

1. **避免提示词缓存命中** — 每个文件对应不同的生成提示词
2. **简化 token 估算** — 粗估可接受，无需精确 tokenizer
3. **独立文件输出** — 每个文件作为独立 `.txt`

---

## 设计细节

### 1. 提示词库与轮换策略

维护一个内置的多样提示词列表（约 30-50 条），涵盖不同风格：

- "Write a comprehensive technical article about..."
- "Create a detailed tutorial for..."
- "Compose a creative story set in..."
- "Generate API documentation for..."
- "Explain a complex scientific concept..."
- "Write a business case study about..."
- "Produce a philosophical essay on..."
- ...（共 30-50 条不同风格）

**轮换机制**：

```
selected_prompt = PROMPTS[file_index % len(PROMPTS)]
```

每个提示词后追加长度指示：

```
"{selected_prompt} The output should be approximately 100000 tokens long."
```

**缓存避免原理**：前 50 个文件的提示词开头完全不同，第 51 个开始重复。由于缓存粒度是完整的上下文窗口，不同的提示词 → 不同的缓存键 → 缓存命中概率极低。

---

### 2. 生成流程

```
for i in range(1, 1001):
    selected_prompt = PROMPTS[i % len(PROMPTS)]
    full_prompt = f"{selected_prompt} Output ~100k tokens."
    
    response = call_llm(
        system_prompt="You are a helpful content generator.",
        user_message=full_prompt,
        model=config.model  # 如 MiniMax-M2.7
    )
    
    output_text = response.content
    estimated_tokens = len(output_text) // 4  # 粗估
    
    filename = f"input_{i:05d}.txt"
    save_to_file(filename, output_text)
    
    log_progress(i, estimated_tokens, len(output_text))
```

---

### 3. Token 估算方法

- **策略**：`estimated_tokens = len(text_chars) / 4`
- **精度目标**：±10% 以内可接受
- **理由**：英文平均每个 token 约 4 个字符；快速粗估避免额外 API 调用和 tokenizer 复杂度

---

### 4. 文件存储结构

```
./inputs/
  input_00001.txt    (100k+ token 文本)
  input_00002.txt
  input_00003.txt
  ...
  input_01000.txt
```

- **格式**：纯文本（UTF-8）
- **命名**：五位补零序号
- **内容**：LLM 生成的原始文本，无元数据
- **独立性**：每个文件可独立被 `run` 子命令读取

---

### 5. 错误处理

| 场景 | 处理 |
|------|------|
| API 调用失败（网络、超时） | 记录警告，跳过此文件，继续下一个 |
| 生成文本过短（< 80k token）| 记录警告，接受现有内容（不重试） |
| 认证错误（无效 token） | 中止生成，退出程序 |
| 磁盘写入失败 | 中止生成，报错退出 |

---

### 6. 命令行接口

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
- `--overwrite` — 若输出目录已存在，覆盖（可选）

**控制台输出示例**：

```
[1/1000] Generated input_00001.txt (98765 chars ≈ 24691 tokens)
[2/1000] Generated input_00002.txt (99234 chars ≈ 24808 tokens)
...
[1000/1000] Generated input_01000.txt (101234 chars ≈ 25308 tokens)

Completed: 1000 files
  Total chars: 99,234,567
  Est. total tokens: 24,808,641
  Avg tokens/file: 24,808
```

---

### 7. Fallback 策略（可选）

如果实际压测中发现提示词缓存仍有命中，启用序列号前缀：

```python
if USE_SECTION_PREFIX:
    output_text = f"Section {i:05d}:\n{generated_text}"
```

这样每个文件的第一行都被唯一化，彻底避免缓存。但先不用这个 — 方案 A 应该就够了。

---

## 实现检查清单

- [ ] 定义 30-50 条多样提示词常量
- [ ] 实现轮换选择逻辑
- [ ] 实现 LLM 调用封装（复用 `run` 中的 API 层）
- [ ] 实现粗估 token 数
- [ ] 实现文件写入与进度日志
- [ ] 实现错误处理与重试
- [ ] 实现 argparse 子命令
- [ ] 单元测试：轮换逻辑、token 估算
- [ ] 集成测试：生成 10 个文件验证

---

## 与其他模块的关联

- **§1 架构**：`pregen` 作为一个 argparse 子命令，单独可调用
- **§3 压测模块**：`run` 子命令读取这些文件，逐个调用 API
- **§4 统计报告**：汇总 pregen 阶段的 est. tokens + run 阶段的 actual tokens

---

## 已验证的设计决策

1. ✅ **LLM 生成 vs 随机词** — 用户确认完全自由生成（LLM）避免缓存命中
2. ✅ **提示词轮换 vs 唯一标识** — 优先用提示词轮换（方案 A），fallback 时再加序号
3. ✅ **粗估 token 数** — 用户确认 ±10% 粗估可接受
4. ✅ **独立 .txt 文件** — 无 JSONL、无元数据

