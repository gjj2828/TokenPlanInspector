# Token Plan 限额测试工具 — 实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 实现一个单脚本工具，通过持续调用 MiniMax LLM API 来触发周期配额限制，统计调用次数和 token 消耗。

**Architecture:** 单文件 `token_plan_test.py` 包含所有模块（PromptGenerator、InputPregen、APIClient、Statistics、Reporter、LoadTester），通过 argparse 提供两个子命令：`pregen`（生成测试输入）和 `run`（执行压测）。顺序执行，遇错继续，最后输出汇总报告。

**Tech Stack:** Python 3.8+, Anthropic SDK (with MiniMax compatibility), argparse, statistics (stdlib)

**Dependencies:** anthropic (for MiniMax API via Anthropic endpoint)

---

# Task 1: 项目初始化与框架搭建

**Files:**
- Create: `token_plan_test.py`
- Create: `.env.example`
- Create: `tests/__init__.py`

- [ ] **Step 1: 创建主脚本骨架**

```python
#!/usr/bin/env python3
"""Token Plan Limit Test Tool - Test token quota limits via continuous API calls."""

import argparse
import sys
from datetime import datetime
from typing import Optional
import os
from pathlib import Path
import time


class PromptGenerator:
    """Manages prompt templates and rotation for cache avoidance."""
    pass


class InputPregen:
    """Generates test input files via LLM."""
    pass


class APIClient:
    """Encapsulates MiniMax API calls via Anthropic SDK."""
    pass


class Statistics:
    """Collects and aggregates statistics during load testing."""
    pass


class Reporter:
    """Generates final summary report."""
    pass


class LoadTester:
    """Main load testing loop."""
    pass


def main():
    parser = argparse.ArgumentParser(
        description="Token Plan Limit Test Tool"
    )
    subparsers = parser.add_subparsers(dest="command", help="Subcommands")
    
    # pregen subcommand
    pregen_parser = subparsers.add_parser("pregen", help="Generate test input files")
    pregen_parser.add_argument("--out", required=True, help="Output directory for input files")
    pregen_parser.add_argument("--count", type=int, default=1000, help="Number of files to generate")
    pregen_parser.add_argument("--tokens", type=int, default=100000, help="Target tokens per file")
    pregen_parser.add_argument("--overwrite", action="store_true", help="Overwrite existing output directory")
    pregen_parser.add_argument("--model", default="MiniMax-M2.7", help="Model to use")
    
    # run subcommand
    run_parser = subparsers.add_parser("run", help="Execute load test")
    run_parser.add_argument("--inputs", required=True, help="Input files directory")
    run_parser.add_argument("--max", type=int, default=100, help="Maximum number of requests")
    run_parser.add_argument("--model", default="MiniMax-M2.7", help="Model to use")
    run_parser.add_argument("--max-tokens", type=int, default=2048, help="Output token limit")
    run_parser.add_argument("--base-url", default="https://api.minimaxi.com/anthropic", help="API base URL")
    run_parser.add_argument("--auth-token", help="Auth token (or use MINIMAX_AUTH_TOKEN env var)")
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        sys.exit(1)
    
    if args.command == "pregen":
        # TODO: Call pregen_command
        pass
    elif args.command == "run":
        # TODO: Call run_command
        pass


if __name__ == "__main__":
    main()
```

保存为 `token_plan_test.py`，设置可执行权限。

- [ ] **Step 2: 创建 .env.example**

```
MINIMAX_AUTH_TOKEN=your_auth_token_here
```

- [ ] **Step 3: 创建 tests 目录和 __init__.py**

```bash
mkdir -p tests && touch tests/__init__.py
```

- [ ] **Step 4: 运行脚本验证框架**

```bash
python token_plan_test.py --help
```

Expected output: 显示 pregen 和 run 两个子命令

- [ ] **Step 5: Commit**

```bash
git add token_plan_test.py .env.example tests/__init__.py
git commit -m "feat: 项目初始化与框架搭建"
```

---

# Task 2: PromptGenerator 类实现

**Files:**
- Modify: `token_plan_test.py`
- Create: `tests/test_prompts.py`

- [ ] **Step 1: 编写 PromptGenerator 单元测试**

```python
# tests/test_prompts.py
import sys
sys.path.insert(0, '.')
from token_plan_test import PromptGenerator


def test_prompt_selection():
    """Test that prompt selection rotates through list."""
    gen = PromptGenerator()
    prompts = [gen.select(i) for i in range(50)]
    # First 50 should be from PROMPTS list
    assert len(prompts) == 50


def test_prompt_diversity():
    """Test that first 50 prompts are unique."""
    gen = PromptGenerator()
    prompts = [gen.select(i) for i in range(50)]
    unique = set(prompts)
    # All first 50 prompts should be different
    assert len(unique) == len(prompts), f"Only {len(unique)} unique out of {len(prompts)}"


def test_prompt_with_length():
    """Test that length hint is added to prompt."""
    gen = PromptGenerator()
    prompt = gen.select_with_length_hint(0, 100000)
    assert "100000" in prompt or "100k" in prompt.lower() or "token" in prompt.lower()
```

运行测试确认失败：

```bash
python -m pytest tests/test_prompts.py -v
```

Expected: FAIL (class not implemented)

- [ ] **Step 2: 实现 PromptGenerator 类**

在 `token_plan_test.py` 中替换 `class PromptGenerator:` 部分：

```python
class PromptGenerator:
    """Manages prompt templates and rotation for cache avoidance."""
    
    PROMPTS = [
        "Write a comprehensive technical article about machine learning algorithms.",
        "Create a detailed tutorial for building a REST API with Python.",
        "Compose a creative story set in a futuristic cyberpunk city.",
        "Generate API documentation for a real-time data streaming service.",
        "Explain a complex scientific concept like quantum entanglement.",
        "Write a business case study about digital transformation in retail.",
        "Produce a philosophical essay on the ethics of artificial intelligence.",
        "Design a complete system architecture for a social media platform.",
        "Translate and localize content for a global software application.",
        "Write comprehensive user guides for enterprise software products.",
        "Compose lyrics for original songs in various genres and styles.",
        "Create detailed travel guides for exotic destinations worldwide.",
        "Develop marketing strategies for emerging technology startups.",
        "Write technical specifications for distributed database systems.",
        "Compose poetry and prose exploring themes of identity and belonging.",
        "Generate financial analysis reports for investment portfolios.",
        "Write scripts for educational videos on computer science topics.",
        "Create detailed game design documents for video game development.",
        "Compose medical research papers on various healthcare topics.",
        "Write investigative journalism articles on contemporary issues.",
        "Generate sports commentary and analysis for various sporting events.",
        "Create children's educational stories with learning objectives.",
        "Write historical narratives exploring significant world events.",
        "Compose technical blog posts on software engineering best practices.",
        "Generate recipes with detailed instructions and nutritional information.",
        "Write product reviews and comparison analyses for consumer goods.",
        "Create dialogue and character development for dramatic scripts.",
        "Compose scholarly articles on philosophy and ethics topics.",
        "Write detailed product specification documents for hardware devices.",
        "Generate social media content strategies for brand engagement.",
        "Write memoir excerpts exploring personal growth and transformation.",
        "Compose legal briefs and contracts with detailed explanations.",
        "Create educational curriculum outlines for academic institutions.",
        "Write environmental impact assessments for development projects.",
        "Generate technology trend analysis and future predictions.",
        "Write detailed biographies of influential historical figures.",
        "Compose user experience design recommendations for applications.",
        "Generate marketing copy and advertising campaigns for brands.",
        "Write detailed architectural design patterns for large systems.",
        "Compose career guidance and professional development resources.",
    ]
    
    def select(self, index: int) -> str:
        """Select a prompt by index, rotating through the list."""
        return self.PROMPTS[index % len(self.PROMPTS)]
    
    def select_with_length_hint(self, index: int, target_tokens: int) -> str:
        """Select a prompt and append length hint."""
        prompt = self.select(index)
        return f"{prompt} The output should be approximately {target_tokens} tokens long."
```

- [ ] **Step 3: 运行测试验证通过**

```bash
python -m pytest tests/test_prompts.py -v
```

Expected: PASS (all three tests pass)

- [ ] **Step 4: Commit**

```bash
git add token_plan_test.py tests/test_prompts.py
git commit -m "feat: 实现 PromptGenerator 类与测试"
```

---

# Task 3: Statistics 类实现

**Files:**
- Modify: `token_plan_test.py`
- Create: `tests/test_statistics.py`

- [ ] **Step 1: 编写 Statistics 单元测试**

```python
# tests/test_statistics.py
import sys
sys.path.insert(0, '.')
from token_plan_test import Statistics


def test_initialization():
    """Test Statistics initializes with zeros."""
    stats = Statistics()
    assert stats.total_requests == 0
    assert stats.successful_requests == 0
    assert stats.failed_requests == 0
    assert stats.total_input_tokens == 0
    assert stats.total_output_tokens == 0


def test_record_success():
    """Test recording a successful request."""
    stats = Statistics()
    stats.record_success(
        input_tokens=1000,
        output_tokens=500,
        latency=2.5
    )
    assert stats.total_requests == 1
    assert stats.successful_requests == 1
    assert stats.total_input_tokens == 1000
    assert stats.total_output_tokens == 500
    assert len(stats.latencies) == 1


def test_record_error():
    """Test recording an error."""
    stats = Statistics()
    stats.record_error(request_id=1, status_code=429, message="Rate limited")
    assert stats.total_requests == 1
    assert stats.failed_requests == 1
    assert stats.error_codes.get(429) == 1
    assert stats.first_error_request_id == 1


def test_avg_latency():
    """Test average latency calculation."""
    stats = Statistics()
    stats.latencies = [1.0, 2.0, 3.0]
    assert stats.get_avg_latency() == 2.0


def test_median_latency():
    """Test median latency calculation."""
    stats = Statistics()
    stats.latencies = [1.0, 2.0, 3.0, 4.0, 5.0]
    assert stats.get_median_latency() == 3.0


def test_percentile_95():
    """Test P95 latency calculation."""
    stats = Statistics()
    stats.latencies = list(range(1, 101))  # 1 to 100
    p95 = stats.get_percentile_latency(95)
    assert 95 <= p95 <= 100
```

运行测试确认失败：

```bash
python -m pytest tests/test_statistics.py -v
```

Expected: FAIL

- [ ] **Step 2: 实现 Statistics 类**

在 `token_plan_test.py` 中替换 `class Statistics:` 部分：

```python
class Statistics:
    """Collects and aggregates statistics during load testing."""
    
    def __init__(self):
        self.total_requests = 0
        self.successful_requests = 0
        self.failed_requests = 0
        self.total_input_tokens = 0
        self.total_output_tokens = 0
        self.latencies = []
        self.error_codes = {}
        self.first_error_request_id = None
        self.first_error_details = None
    
    def record_success(self, input_tokens: int, output_tokens: int, latency: float):
        """Record a successful API call."""
        self.total_requests += 1
        self.successful_requests += 1
        self.total_input_tokens += input_tokens
        self.total_output_tokens += output_tokens
        self.latencies.append(latency)
    
    def record_error(self, request_id: int, status_code: int, message: str):
        """Record a failed API call."""
        self.total_requests += 1
        self.failed_requests += 1
        self.error_codes[status_code] = self.error_codes.get(status_code, 0) + 1
        
        if self.first_error_request_id is None:
            self.first_error_request_id = request_id
            self.first_error_details = {
                'status_code': status_code,
                'message': message,
                'request_id': request_id
            }
    
    def get_avg_latency(self) -> float:
        """Calculate average latency."""
        if not self.latencies:
            return 0.0
        return sum(self.latencies) / len(self.latencies)
    
    def get_median_latency(self) -> float:
        """Calculate median latency."""
        if not self.latencies:
            return 0.0
        sorted_latencies = sorted(self.latencies)
        n = len(sorted_latencies)
        if n % 2 == 0:
            return (sorted_latencies[n // 2 - 1] + sorted_latencies[n // 2]) / 2
        return sorted_latencies[n // 2]
    
    def get_percentile_latency(self, percentile: int) -> float:
        """Calculate latency at given percentile."""
        if not self.latencies:
            return 0.0
        sorted_latencies = sorted(self.latencies)
        index = max(0, int((percentile / 100) * len(sorted_latencies)) - 1)
        return sorted_latencies[index]
    
    def get_success_rate(self) -> float:
        """Calculate success rate as percentage."""
        if self.total_requests == 0:
            return 0.0
        return (self.successful_requests / self.total_requests) * 100
    
    def get_total_tokens(self) -> int:
        """Get sum of input and output tokens."""
        return self.total_input_tokens + self.total_output_tokens
    
    def get_avg_tokens_per_request(self) -> float:
        """Calculate average tokens per request."""
        if self.total_requests == 0:
            return 0.0
        return self.get_total_tokens() / self.total_requests
```

- [ ] **Step 3: 运行测试验证通过**

```bash
python -m pytest tests/test_statistics.py -v
```

Expected: PASS

- [ ] **Step 4: Commit**

```bash
git add token_plan_test.py tests/test_statistics.py
git commit -m "feat: 实现 Statistics 类与测试"
```

---

# Task 4: APIClient 类实现

**Files:**
- Modify: `token_plan_test.py`

- [ ] **Step 1: 实现 APIClient 类**

```python
class APIClient:
    """Encapsulates MiniMax API calls via Anthropic SDK."""
    
    def __init__(self, base_url: str, auth_token: str, model: str):
        try:
            from anthropic import Anthropic
        except ImportError:
            print("Error: anthropic package not found. Install with: pip install anthropic")
            sys.exit(1)
        
        self.base_url = base_url
        self.auth_token = auth_token
        self.model = model
        self.client = Anthropic(
            api_key=auth_token,
            base_url=base_url
        )
    
    def call(self, prompt: str, max_tokens: int = 2048) -> dict:
        """
        Call the LLM API.
        
        Returns:
            dict with keys: status_code, content, input_tokens, output_tokens, latency
                or: status_code, error_message (on failure)
        """
        import time
        from anthropic import APIStatusError
        
        start_time = time.time()
        
        try:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=max_tokens,
                messages=[
                    {
                        "role": "user",
                        "content": prompt
                    }
                ]
            )
            
            latency = time.time() - start_time
            
            return {
                'status_code': 200,
                'content': response.content[0].text if response.content else "",
                'input_tokens': response.usage.input_tokens,
                'output_tokens': response.usage.output_tokens,
                'latency': latency
            }
        
        except APIStatusError as e:
            latency = time.time() - start_time
            return {
                'status_code': e.status_code,
                'error_message': str(e.message) if hasattr(e, 'message') else str(e),
                'latency': latency
            }
        except Exception as e:
            latency = time.time() - start_time
            return {
                'status_code': 0,
                'error_message': str(e),
                'latency': latency
            }
```

- [ ] **Step 2: Commit**

```bash
git add token_plan_test.py
git commit -m "feat: 实现 APIClient 类"
```

---

# Task 5: InputPregen 类实现

**Files:**
- Modify: `token_plan_test.py`

- [ ] **Step 1: 实现 InputPregen 类**

```python
class InputPregen:
    """Generates test input files via LLM."""
    
    def __init__(self, prompt_gen: PromptGenerator, api_client: APIClient):
        self.prompt_gen = prompt_gen
        self.api_client = api_client
        self.generated_count = 0
        self.error_count = 0
    
    def generate_inputs(self, output_dir: str, count: int, target_tokens: int, overwrite: bool = False):
        """Generate test input files."""
        output_path = Path(output_dir)
        
        # Check if directory exists
        if output_path.exists() and not overwrite:
            print(f"Error: {output_dir} already exists. Use --overwrite to replace.")
            return False
        
        # Create or clear directory
        if output_path.exists():
            import shutil
            shutil.rmtree(output_path)
        output_path.mkdir(parents=True, exist_ok=True)
        
        total_chars = 0
        total_est_tokens = 0
        
        for i in range(1, count + 1):
            # Get prompt with length hint
            prompt = self.prompt_gen.select_with_length_hint(i - 1, target_tokens)
            
            # Call API
            result = self.api_client.call(prompt, max_tokens=target_tokens // 2)
            
            if result['status_code'] == 200:
                text = result['content']
                est_tokens = len(text) // 4  # Rough estimate
                
                # Save file
                filename = f"input_{i:05d}.txt"
                filepath = output_path / filename
                filepath.write_text(text, encoding='utf-8')
                
                total_chars += len(text)
                total_est_tokens += est_tokens
                self.generated_count += 1
                
                print(f"[{i}/{count}] Generated {filename} ({len(text)} chars ≈ {est_tokens} tokens)")
            else:
                self.error_count += 1
                error_msg = result.get('error_message', 'Unknown error')
                print(f"[{i}/{count}] Error: {result['status_code']} - {error_msg}")
        
        print(f"\nCompleted: {self.generated_count} files, {self.error_count} errors")
        print(f"  Total chars: {total_chars:,}")
        print(f"  Est. total tokens: {total_est_tokens:,}")
        print(f"  Avg tokens/file: {total_est_tokens // max(self.generated_count, 1):,}")
        
        return True
```

- [ ] **Step 2: Commit**

```bash
git add token_plan_test.py
git commit -m "feat: 实现 InputPregen 类"
```

---

# Task 6: Reporter 类实现

**Files:**
- Modify: `token_plan_test.py`

- [ ] **Step 1: 实现 Reporter 类**

```python
class Reporter:
    """Generates final summary report."""
    
    def __init__(self, stats: Statistics, start_time: datetime, end_time: datetime):
        self.stats = stats
        self.start_time = start_time
        self.end_time = end_time
    
    def generate(self) -> str:
        """Generate report text."""
        duration = self.end_time - self.start_time
        duration_str = self._format_duration(duration)
        
        report = []
        report.append("========== Token Plan Test Report ==========\n")
        
        # Execution Summary
        report.append("Execution Summary:")
        report.append(f"  Start time: {self.start_time.strftime('%Y-%m-%d %H:%M:%S')}")
        report.append(f"  Duration: {duration_str}")
        report.append("")
        
        # Request Statistics
        report.append("Request Statistics:")
        report.append(f"  Total requests: {self.stats.total_requests}")
        report.append(f"  Successful: {self.stats.successful_requests}")
        report.append(f"  Failed: {self.stats.failed_requests}")
        report.append(f"  Success rate: {self.stats.get_success_rate():.1f}%")
        report.append("")
        
        # Token Consumption
        report.append("Token Consumption:")
        report.append(f"  Total input tokens: {self.stats.total_input_tokens:,}")
        report.append(f"  Total output tokens: {self.stats.total_output_tokens:,}")
        report.append(f"  Total tokens: {self.stats.get_total_tokens():,}")
        report.append(f"  Avg tokens/request: {self.stats.get_avg_tokens_per_request():,.0f}")
        report.append("")
        
        # Latency
        report.append("Latency:")
        report.append(f"  Avg: {self.stats.get_avg_latency():.2f}s")
        report.append(f"  Median: {self.stats.get_median_latency():.2f}s")
        report.append(f"  P95: {self.stats.get_percentile_latency(95):.2f}s")
        if self.stats.latencies:
            report.append(f"  Min: {min(self.stats.latencies):.2f}s")
            report.append(f"  Max: {max(self.stats.latencies):.2f}s")
        report.append("")
        
        # Error Distribution
        if self.stats.error_codes:
            report.append("Error Distribution:")
            for code, count in sorted(self.stats.error_codes.items()):
                report.append(f"  {code}: {count} times")
            report.append("")
        
        # First Error
        if self.stats.first_error_request_id:
            report.append("First Error:")
            details = self.stats.first_error_details
            report.append(f"  Request #{details['request_id']}: {details['status_code']} - {details['message']}")
            report.append("")
        
        report.append("========== End of Report ==========")
        
        return "\n".join(report)
    
    def print(self):
        """Print report to console."""
        print(self.generate())
    
    @staticmethod
    def _format_duration(td) -> str:
        """Format timedelta as readable string."""
        total_seconds = int(td.total_seconds())
        hours = total_seconds // 3600
        minutes = (total_seconds % 3600) // 60
        seconds = total_seconds % 60
        
        if hours > 0:
            return f"{hours}h {minutes}m {seconds}s"
        elif minutes > 0:
            return f"{minutes}m {seconds}s"
        else:
            return f"{seconds}s"
```

- [ ] **Step 2: Commit**

```bash
git add token_plan_test.py
git commit -m "feat: 实现 Reporter 类"
```

---

# Task 7: LoadTester 类实现

**Files:**
- Modify: `token_plan_test.py`

- [ ] **Step 1: 实现 LoadTester 类**

```python
class LoadTester:
    """Main load testing loop."""
    
    def __init__(self, api_client: APIClient, stats: Statistics):
        self.api_client = api_client
        self.stats = stats
    
    def run(self, input_dir: str, max_requests: int):
        """Execute load test."""
        input_path = Path(input_dir)
        
        # List all input files
        input_files = sorted(input_path.glob("input_*.txt"))
        
        if not input_files:
            print(f"Error: No input files found in {input_dir}")
            return False
        
        print(f"Found {len(input_files)} input files")
        print(f"Starting load test with max {max_requests} requests\n")
        
        for request_id in range(1, max_requests + 1):
            # Rotate through input files
            file_index = (request_id - 1) % len(input_files)
            input_file = input_files[file_index]
            
            # Read content
            content = input_file.read_text(encoding='utf-8')
            
            # Call API
            result = self.api_client.call(content)
            
            # Record result
            if result['status_code'] == 200:
                self.stats.record_success(
                    input_tokens=result['input_tokens'],
                    output_tokens=result['output_tokens'],
                    latency=result['latency']
                )
                print(f"[{request_id}/{max_requests}] {input_file.name}")
                print(f"  Status: 200")
                print(f"  Input tokens: {result['input_tokens']}, Output tokens: {result['output_tokens']}")
                print(f"  Latency: {result['latency']:.2f}s")
            else:
                self.stats.record_error(
                    request_id=request_id,
                    status_code=result['status_code'],
                    message=result.get('error_message', 'Unknown error')
                )
                print(f"[{request_id}/{max_requests}] {input_file.name}")
                print(f"  Status: {result['status_code']} ({result.get('error_message', 'Unknown error')})")
                print(f"  Continuing...")
            
            print()
        
        print(f"[{max_requests}/{max_requests}] Complete")
        return True
```

- [ ] **Step 2: Commit**

```bash
git add token_plan_test.py
git commit -m "feat: 实现 LoadTester 类"
```

---

# Task 8: pregen 子命令实现

**Files:**
- Modify: `token_plan_test.py`

- [ ] **Step 1: 实现 pregen_command 函数**

在主函数之前添加：

```python
def pregen_command(args):
    """Execute pregen subcommand."""
    auth_token = args.auth_token or os.getenv("MINIMAX_AUTH_TOKEN")
    
    if not auth_token:
        print("Error: MINIMAX_AUTH_TOKEN not provided. Set via --auth-token or MINIMAX_AUTH_TOKEN env var.")
        sys.exit(1)
    
    api_client = APIClient(
        base_url="https://api.minimaxi.com/anthropic",
        auth_token=auth_token,
        model=args.model
    )
    
    prompt_gen = PromptGenerator()
    input_pregen = InputPregen(prompt_gen, api_client)
    
    print(f"Generating {args.count} input files with ~{args.tokens} tokens each...")
    print(f"Model: {args.model}\n")
    
    success = input_pregen.generate_inputs(
        output_dir=args.out,
        count=args.count,
        target_tokens=args.tokens,
        overwrite=args.overwrite
    )
    
    if success:
        print("\nPregen complete!")
    else:
        sys.exit(1)
```

- [ ] **Step 2: 修改 main 函数添加 auth_token 参数到 pregen**

在 `pregen_parser.add_argument("--model", ...)` 后添加：

```python
    pregen_parser.add_argument("--auth-token", help="Auth token (or use MINIMAX_AUTH_TOKEN env var)")
```

- [ ] **Step 3: 修改 main 函数中的 pregen 分支**

替换：

```python
    if args.command == "pregen":
        # TODO: Call pregen_command
        pass
```

为：

```python
    if args.command == "pregen":
        pregen_command(args)
```

- [ ] **Step 4: Commit**

```bash
git add token_plan_test.py
git commit -m "feat: 实现 pregen 子命令"
```

---

# Task 9: run 子命令实现

**Files:**
- Modify: `token_plan_test.py`

- [ ] **Step 1: 实现 run_command 函数**

在主函数之前添加（在 pregen_command 之后）：

```python
def run_command(args):
    """Execute run subcommand."""
    auth_token = args.auth_token or os.getenv("MINIMAX_AUTH_TOKEN")
    
    if not auth_token:
        print("Error: MINIMAX_AUTH_TOKEN not provided. Set via --auth-token or MINIMAX_AUTH_TOKEN env var.")
        sys.exit(1)
    
    api_client = APIClient(
        base_url=args.base_url,
        auth_token=auth_token,
        model=args.model
    )
    
    stats = Statistics()
    load_tester = LoadTester(api_client, stats)
    
    print(f"Running load test...")
    print(f"Model: {args.model}")
    print(f"Max requests: {args.max}")
    print(f"Max tokens per request: {args.max_tokens}\n")
    
    start_time = datetime.now()
    
    success = load_tester.run(
        input_dir=args.inputs,
        max_requests=args.max
    )
    
    end_time = datetime.now()
    
    if success:
        print("\nGenerating report...")
        reporter = Reporter(stats, start_time, end_time)
        reporter.print()
    else:
        sys.exit(1)
```

- [ ] **Step 2: 修改 main 函数中的 run 分支**

替换：

```python
    elif args.command == "run":
        # TODO: Call run_command
        pass
```

为：

```python
    elif args.command == "run":
        run_command(args)
```

- [ ] **Step 3: Commit**

```bash
git add token_plan_test.py
git commit -m "feat: 实现 run 子命令"
```

---

# Task 10: 依赖检查与脚本可执行性

**Files:**
- Modify: `token_plan_test.py`

- [ ] **Step 1: 在文件开头添加导入检查**

在 `#!/usr/bin/env python3` 下添加：

```python
"""Token Plan Limit Test Tool - Test token quota limits via continuous API calls."""

import sys

# Check Python version
if sys.version_info < (3, 8):
    print("Error: Python 3.8+ required")
    sys.exit(1)
```

- [ ] **Step 2: 设置脚本可执行权限**

```bash
chmod +x token_plan_test.py
```

- [ ] **Step 3: 运行帮助命令验证**

```bash
python token_plan_test.py --help
```

Expected: 显示 pregen 和 run 的完整帮助文本

- [ ] **Step 4: Commit**

```bash
git add token_plan_test.py
git commit -m "feat: 添加依赖检查与完成脚本"
```

---

# Task 11: 集成测试与验证

**Files:**
- Modify: `tests/test_prompts.py`, `tests/test_statistics.py`

- [ ] **Step 1: 运行所有单元测试**

```bash
python -m pytest tests/ -v
```

Expected: All tests PASS

- [ ] **Step 2: 创建小规模端到端测试脚本（可选）**

```bash
# Test pregen with 3 files (requires valid MINIMAX_AUTH_TOKEN)
export MINIMAX_AUTH_TOKEN="your_token_here"
python token_plan_test.py pregen --out ./test_inputs --count 3 --tokens 50000

# Verify files were created
ls -la test_inputs/
```

Expected: 3 files created (input_00001.txt, input_00002.txt, input_00003.txt)

- [ ] **Step 3: 测试 run 子命令**

```bash
python token_plan_test.py run --inputs ./test_inputs --max 2
```

Expected: 2 API requests with stats report

- [ ] **Step 4: 清理测试文件**

```bash
rm -rf test_inputs/
```

- [ ] **Step 5: Commit**

```bash
git add tests/
git commit -m "test: 完成集成测试与验证"
```

---

# Task 12: 文档与最终清理

**Files:**
- Modify: `token_plan_test.py` (docstrings)
- Create: `README.md`

- [ ] **Step 1: 添加模块级文档**

在 `token_plan_test.py` 开头的模块文档后添加使用说明：

```python
"""
Token Plan Limit Test Tool - Test token quota limits via continuous API calls.

Usage:
    python token_plan_test.py pregen --out ./inputs --count 1000 --tokens 100000
    python token_plan_test.py run --inputs ./inputs --max 100 --model MiniMax-M2.7

Requirements:
    - Python 3.8+
    - anthropic >= 0.9.0
    - MINIMAX_AUTH_TOKEN environment variable or --auth-token parameter

Examples:
    # Generate 1000 test files
    python token_plan_test.py pregen --out ./inputs --count 1000
    
    # Run 100 requests
    python token_plan_test.py run --inputs ./inputs --max 100
    
    # With custom model
    python token_plan_test.py run --inputs ./inputs --max 50 --model MiniMax-M3
"""
```

- [ ] **Step 2: 创建 README.md**

```markdown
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
```

- [ ] **Step 3: 最终测试**

```bash
python -m pytest tests/ -v
python token_plan_test.py --help
```

Expected: All tests pass, help text displays correctly

- [ ] **Step 4: 最终 commit**

```bash
git add token_plan_test.py README.md .env.example
git commit -m "docs: 添加文档与 README"
```

---

## 实现总结

| 任务 | 文件 | 行数 | 状态 |
|-----|------|------|------|
| 1 | token_plan_test.py | ~80 | 框架 |
| 2 | PromptGenerator | ~45 | 提示词轮换 |
| 3 | Statistics | ~60 | 统计收集 |
| 4 | APIClient | ~45 | API 封装 |
| 5 | InputPregen | ~50 | 预生成 |
| 6 | Reporter | ~70 | 报告生成 |
| 7 | LoadTester | ~60 | 压测循环 |
| 8-9 | pregen/run | ~40 | 子命令 |
| 单元测试 | tests/ | ~80 | 测试套件 |
| **总计** | **~540 行** | | **完整** |

---

**计划完成。所有 §1-§6 设计需求已映射到具体实现任务。**

