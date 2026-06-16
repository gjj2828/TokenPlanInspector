# Cache Hit 测试模式实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 为 `token_plan_test.py` 添加 `--cache-mode` 参数，支持 fresh 和 full-hit 两种测试模式

**Architecture:** 在 LoadTester 类中添加 cache_mode 属性，根据模式选择不同的文件选择策略。fresh 模式轮询所有输入文件，full-hit 模式重复使用第一个文件。

**Tech Stack:** Python 3.8+, argparse

---

## Task 1: 添加 cache_mode 参数到 LoadTester 类

**Files:**
- Modify: `token_plan_test.py:219-223`

- [ ] **Step 1: 修改 LoadTester 构造函数签名**

在 `token_plan_test.py` 的 `LoadTester.__init__()` 方法中添加 `cache_mode` 参数：

```python
def __init__(self, api_client, stats: Statistics, cache_mode: str = "fresh"):
    self.api_client = api_client
    self.stats = stats
    self.cache_mode = cache_mode
```

- [ ] **Step 2: 验证修改**

运行以下命令确保没有语法错误：

```bash
python -c "import token_plan_test"
```

Expected: 无输出（导入成功）

- [ ] **Step 3: Commit**

```bash
git add token_plan_test.py
git commit -m "refactor: add cache_mode parameter to LoadTester"
```

---

## Task 2: 修改文件选择逻辑

**Files:**
- Modify: `token_plan_test.py:225-286`

- [ ] **Step 1: 在 run() 方法开始处添加 cache mode 提示**

在 `LoadTester.run()` 方法中，在 `print(f"Starting load test with max {max_requests} requests\n")` 之后添加：

```python
# Print cache mode
if self.cache_mode == "full-hit":
    print("Cache mode: full-hit (all requests will reuse the same input)\n")
else:
    print("Cache mode: fresh\n")
```

- [ ] **Step 2: 修改文件选择逻辑**

找到这一行（约在 241 行）：

```python
file_index = (request_id - 1) % len(input_files)
```

替换为：

```python
# Select file based on cache mode
if self.cache_mode == "full-hit":
    file_index = 0  # Always use the first file
else:
    file_index = (request_id - 1) % len(input_files)
```

- [ ] **Step 3: 修改请求输出提示**

找到这一行（约在 259 行）：

```python
print(f"[{request_id}/{max_requests}] {input_file.name}")
```

替换为：

```python
# Print request info with cache mode indicator
file_display = input_file.name
if self.cache_mode == "full-hit" and request_id > 1:
    file_display = f"{input_file.name} (reusing for cache test)"
print(f"[{request_id}/{max_requests}] {file_display}")
```

- [ ] **Step 4: 验证修改**

运行以下命令确保没有语法错误：

```bash
python -c "import token_plan_test"
```

Expected: 无输出（导入成功）

- [ ] **Step 5: Commit**

```bash
git add token_plan_test.py
git commit -m "feat: implement cache mode file selection logic"
```

---

## Task 3: 添加命令行参数

**Files:**
- Modify: `token_plan_test.py:309-322`

- [ ] **Step 1: 添加 --cache-mode 参数**

在 `main()` 函数中，找到参数解析部分（约在 321 行 `args = parser.parse_args()` 之前），添加：

```python
parser.add_argument(
    "--cache-mode",
    choices=["fresh", "full-hit"],
    default="fresh",
    help="Cache testing mode: 'fresh' rotates through all inputs (default), "
         "'full-hit' reuses the same input for all requests"
)
```

- [ ] **Step 2: 传递 cache_mode 参数给 LoadTester**

找到这一行（约在 348 行）：

```python
tester = LoadTester(api_client=api_client, stats=stats)
```

替换为：

```python
tester = LoadTester(api_client=api_client, stats=stats, cache_mode=args.cache_mode)
```

- [ ] **Step 3: 验证修改**

运行帮助命令确认参数已添加：

```bash
python token_plan_test.py --help
```

Expected: 输出中包含 `--cache-mode {fresh,full-hit}` 说明

- [ ] **Step 4: Commit**

```bash
git add token_plan_test.py
git commit -m "feat: add --cache-mode command line argument"
```

---

## Task 4: 编写单元测试

**Files:**
- Create: `tests/test_cache_mode.py`

- [ ] **Step 1: 创建测试文件**

创建 `tests/test_cache_mode.py` 并写入基础结构：

```python
"""Tests for cache mode functionality in LoadTester."""
import pytest
from unittest.mock import Mock, MagicMock, patch
from pathlib import Path
from token_plan_test import LoadTester, Statistics


class TestCacheMode:
    """Test cache mode file selection logic."""
    
    def test_fresh_mode_rotates_files(self):
        """Test that fresh mode rotates through input files."""
        pass
    
    def test_full_hit_mode_reuses_same_file(self):
        """Test that full-hit mode reuses the same file."""
        pass
```

- [ ] **Step 2: 实现 test_fresh_mode_rotates_files**

```python
def test_fresh_mode_rotates_files(self):
    """Test that fresh mode rotates through input files."""
    # Setup
    api_client = Mock()
    api_client.call.return_value = {
        'status_code': 200,
        'input_tokens': 100,
        'output_tokens': 10,
        'latency': 1.0
    }
    stats = Statistics()
    tester = LoadTester(api_client=api_client, stats=stats, cache_mode="fresh")
    
    # Create mock input files
    with patch('pathlib.Path.glob') as mock_glob, \
         patch('pathlib.Path.read_text') as mock_read:
        mock_files = [
            MagicMock(name='input_00001.txt', spec=Path),
            MagicMock(name='input_00002.txt', spec=Path),
            MagicMock(name='input_00003.txt', spec=Path),
        ]
        for i, f in enumerate(mock_files):
            f.name = f'input_{i+1:05d}.txt'
        
        mock_glob.return_value = mock_files
        mock_read.return_value = "test content"
        
        # Run 5 requests (should rotate: 1, 2, 3, 1, 2)
        tester.run(input_dir="./fake_inputs", max_requests=5)
        
        # Verify rotation: call count should be 5
        assert api_client.call.call_count == 5
        assert stats.total_requests == 5
```

- [ ] **Step 3: 实现 test_full_hit_mode_reuses_same_file**

```python
def test_full_hit_mode_reuses_same_file(self):
    """Test that full-hit mode reuses the same file."""
    # Setup
    api_client = Mock()
    api_client.call.return_value = {
        'status_code': 200,
        'input_tokens': 100,
        'output_tokens': 10,
        'latency': 1.0
    }
    stats = Statistics()
    tester = LoadTester(api_client=api_client, stats=stats, cache_mode="full-hit")
    
    # Create mock input files
    with patch('pathlib.Path.glob') as mock_glob, \
         patch('pathlib.Path.read_text') as mock_read:
        mock_files = [
            MagicMock(name='input_00001.txt', spec=Path),
            MagicMock(name='input_00002.txt', spec=Path),
            MagicMock(name='input_00003.txt', spec=Path),
        ]
        for i, f in enumerate(mock_files):
            f.name = f'input_{i+1:05d}.txt'
        
        mock_glob.return_value = mock_files
        
        # Track which file was read
        read_files = []
        mock_read.side_effect = lambda encoding='utf-8': read_files.append(mock_files[0].name) or "test content"
        
        # Run 5 requests (should all use file 0)
        tester.run(input_dir="./fake_inputs", max_requests=5)
        
        # Verify all requests used the same file
        assert api_client.call.call_count == 5
        assert stats.total_requests == 5
        # All reads should be from the first file
        assert len(read_files) == 5
```

- [ ] **Step 4: 运行测试**

```bash
python -m pytest tests/test_cache_mode.py -v
```

Expected: 2 tests pass

- [ ] **Step 5: Commit**

```bash
git add tests/test_cache_mode.py
git commit -m "test: add unit tests for cache mode functionality"
```

---

## Task 5: 手动集成测试

**Files:**
- Read: `README.md`

- [ ] **Step 1: 准备测试输入文件（如果不存在）**

检查是否有测试输入：

```bash
ls inputs/ | head -5
```

如果没有，生成少量测试文件：

```bash
python gen_test_inputs.py gen --out ./inputs --count 10 --overwrite
```

Expected: 生成 10 个 input_*.txt 文件

- [ ] **Step 2: 测试 fresh 模式（默认）**

```bash
python token_plan_test.py --inputs ./inputs --plan minimax_anthropic --max 3
```

Expected: 
- 输出包含 "Cache mode: fresh"
- 三次请求使用不同的文件名（input_00001.txt, input_00002.txt, input_00003.txt）

- [ ] **Step 3: 测试 full-hit 模式**

```bash
python token_plan_test.py --inputs ./inputs --plan minimax_anthropic --max 3 --cache-mode full-hit
```

Expected:
- 输出包含 "Cache mode: full-hit (all requests will reuse the same input)"
- 第一次请求：`[1/3] input_00001.txt`
- 后续请求：`[2/3] input_00001.txt (reusing for cache test)`
- 如果使用 Anthropic 协议，第 2、3 次请求应该显示 cache hit

- [ ] **Step 4: 验证参数验证**

测试无效的 cache-mode 值：

```bash
python token_plan_test.py --inputs ./inputs --plan minimax_anthropic --max 1 --cache-mode invalid
```

Expected: 错误信息 "invalid choice: 'invalid' (choose from 'fresh', 'full-hit')"

---

## Task 6: 更新文档

**Files:**
- Modify: `README.md`

- [ ] **Step 1: 在 token_plan_test.py 命令参考部分添加 --cache-mode 说明**

找到 `### token_plan_test.py — 压测运行` 部分（约在 133 行），在参数列表中添加：

```markdown
- `--cache-mode`: Cache 测试模式，可选值：
  - `fresh`（默认）: 轮询所有输入文件，每次请求使用不同的 input
  - `full-hit`: 所有请求重复使用第一个文件，测试 cache hit 场景
```

- [ ] **Step 2: 添加使用示例**

在 `### token_plan_test.py — 压测运行` 部分的示例后添加：

```markdown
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
```

- [ ] **Step 3: 验证文档格式**

检查 markdown 格式：

```bash
python -c "import markdown; markdown.markdown(open('README.md', encoding='utf-8').read())"
```

Expected: 无错误

- [ ] **Step 4: Commit**

```bash
git add README.md
git commit -m "docs: add --cache-mode parameter documentation"
```

---

## Task 7: 最终验证

**Files:**
- Read: `token_plan_test.py`
- Read: `README.md`

- [ ] **Step 1: 运行所有测试**

```bash
python -m pytest tests/ -v
```

Expected: 所有测试通过（包括新增的 test_cache_mode.py）

- [ ] **Step 2: 运行类型检查（如果项目使用）**

```bash
python -m mypy token_plan_test.py --ignore-missing-imports
```

Expected: 无类型错误（或项目当前的类型检查水平）

- [ ] **Step 3: 验证帮助信息完整性**

```bash
python token_plan_test.py --help | grep -A 2 "cache-mode"
```

Expected: 显示 --cache-mode 参数及其说明

- [ ] **Step 4: 最终提交**

检查所有修改：

```bash
git status
git log --oneline -7
```

Expected: 
- 工作目录干净
- 最近 6 个提交对应 Task 1-6

如果有遗漏的文件，添加并提交：

```bash
git add .
git commit -m "chore: final cleanup for cache mode feature"
```

---

## 完成标准

- [ ] LoadTester 类接受 cache_mode 参数
- [ ] fresh 模式轮询所有输入文件（保持现有行为）
- [ ] full-hit 模式重复使用同一个文件
- [ ] 命令行参数 --cache-mode 正常工作
- [ ] 输出提示清晰标识当前使用的 cache mode
- [ ] 单元测试覆盖两种模式
- [ ] 手动测试验证功能正常
- [ ] README.md 文档更新
- [ ] 所有测试通过
- [ ] 代码已提交到 git
