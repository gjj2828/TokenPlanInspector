# Token Plan 限额测试工具 — v2.0 最小修复实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让 v1.0 已落地的代码真正可运行:接通 CLI 路由、补全 Statistics 类、把项目拆为两个独立工具(token_plan_test.py + gen_inputs.py),引入 token plan 注册表配置。

**Architecture:** 单仓库双入口。`token_plan_test.py` 是压测工具,API 配置走 CLI(`--plan` 必填无默认);`gen_inputs.py` 是输入准备工具,API 配置从 `tokenplan.toml` 读取。共享代码放 `core.py`(APIClient + 配置加载)。两个脚本各自带 argparse,无 dispatcher。P95 / 中位数手写。

**Tech Stack:** Python 3.8+(3.11+ 用 `tomllib`,3.8-3.10 用 `tomli` 后备)、Anthropic SDK、pytest、TOML

**Spec:** `docs/superpowers/specs/2026-06-16-token-plan-minimal-fix.md`

**依赖:** anthropic、tomli(仅 Python < 3.11)

---

## 文件结构

| 路径 | 状态 | 责任 |
|---|---|---|
| `core.py` | 新建 | APIClient、ConfigError、load_config、get_token_plan、validate_plan |
| `gen_inputs.py` | 新建 | PromptGenerator、InputPregen、argparse + main() |
| `token_plan_test.py` | 改 | Statistics、LoadTester、Reporter、argparse + main() |
| `tokenplan.toml.example` | 新建 | 配置模板(占位 token,提交进 git) |
| `requirements.txt` | 新建 | anthropic + tomli |
| `.gitignore` | 改 | 忽略 `tokenplan.toml` |
| `tests/test_core.py` | 新建 | load_config + get_token_plan + validate_plan 单元测试 |
| `tests/test_statistics.py` | 新建 | Statistics 单元测试 |
| `tests/test_cli_smoke.py` | 新建 | token_plan_test.py CLI smoke test |
| `tests/test_prompts.py` | 改 | import 路径调整 |
| `README.md` | 改 | 新命令入口 + token plan 概念 |
| `design-context.md` | 改 | 项目结构 + 流程位置 |

---

## Task 1: 项目基础设施准备

**Files:**
- Create: `requirements.txt`
- Create: `.gitignore`(若不存在)
- Create: `tokenplan.toml.example`

- [ ] **Step 1: 创建 requirements.txt**

写入 `requirements.txt`:

```
anthropic>=0.9.0
tomli>=2.0;python_version<"3.11"
```

- [ ] **Step 2: 创建/更新 .gitignore**

写入 `.gitignore`(追加,如果文件已存在):

```
# Token plan 配置(包含真实凭据)
tokenplan.toml

# Python
__pycache__/
*.pyc
*.pyo
.pytest_cache/

# 环境
.env
```

如果 `.gitignore` 已存在,检查是否已有 `__pycache__/`、`tokenplan.toml` 等条目,不要重复。

- [ ] **Step 3: 创建 tokenplan.toml.example**

写入 `tokenplan.toml.example`:

```toml
# Token Plan 配置示例
# 1. 复制为 tokenplan.toml: cp tokenplan.toml.example tokenplan.toml
# 2. 替换 auth_token 为真实值(注意 tokenplan.toml 已在 .gitignore 中)
# 3. 按需增删 [token_plans.<name>] 段

[token_plans.example]
auth_token = "your_auth_token_here"
base_url = "https://api.minimaxi.com/anthropic"
model = "MiniMax-M2.7"

# gen_inputs.py 默认用哪个 token plan
[pregen]
plan = "example"
```

- [ ] **Step 4: 提交**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
git add requirements.txt .gitignore tokenplan.toml.example
git commit -m "chore: 加 requirements + .gitignore + tokenplan.toml.example"
```

期望输出:`[master <hash>] chore: 加 requirements + .gitignore + tokenplan.toml.example`

---

## Task 2: core.py — ConfigError + load_config(TDD)

**Files:**
- Create: `core.py`
- Create: `tests/test_core.py`

- [ ] **Step 1: 写失败的测试**

写入 `tests/test_core.py`:

```python
"""Tests for core.py configuration loading."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core import ConfigError, load_config  # noqa: E402


def test_load_config_valid(tmp_path: Path):
    """load_config parses a valid TOML file."""
    cfg_file = tmp_path / "tokenplan.toml"
    cfg_file.write_text(
        '[token_plans.example]\n'
        'auth_token = "sk-xxx"\n'
        'base_url = "https://example.com"\n'
        'model = "MiniMax-M2.7"\n'
        '\n[pregen]\n'
        'plan = "example"\n',
        encoding="utf-8",
    )
    config = load_config(str(cfg_file))
    assert config["token_plans"]["example"]["auth_token"] == "sk-xxx"
    assert config["pregen"]["plan"] == "example"


def test_load_config_missing_file(tmp_path: Path):
    """load_config raises ConfigError if file does not exist."""
    missing = tmp_path / "nope.toml"
    with pytest.raises(ConfigError, match="not found"):
        load_config(str(missing))


def test_load_config_invalid_toml(tmp_path: Path):
    """load_config raises ConfigError if TOML syntax is invalid."""
    bad = tmp_path / "bad.toml"
    bad.write_text("this is = not valid toml [[[", encoding="utf-8")
    with pytest.raises(ConfigError, match="Invalid TOML"):
        load_config(str(bad))
```

- [ ] **Step 2: 跑测试,确认失败**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
python -m pytest tests/test_core.py -v
```

期望:3 个测试全部 FAIL,模块 `core` 不存在。

- [ ] **Step 3: 实现 ConfigError + load_config**

写入 `core.py`:

```python
"""Shared utilities: APIClient + token plan configuration loading."""
from __future__ import annotations

try:
    import tomllib
    _TOMLDecodeError = tomllib.TOMLDecodeError
except ImportError:  # Python < 3.11
    import tomli as tomllib
    _TOMLDecodeError = tomllib.TOMLDecodeError

from pathlib import Path
from typing import Any


class ConfigError(Exception):
    """Raised when token plan configuration cannot be loaded or is invalid."""


def load_config(path: str = "tokenplan.toml") -> dict[str, Any]:
    """Load and parse a TOML configuration file.

    Raises ConfigError if the file is missing or contains invalid TOML.
    """
    p = Path(path)
    if not p.exists():
        raise ConfigError(f"Config file not found: {path}")
    try:
        with p.open("rb") as f:
            return tomllib.load(f)
    except _TOMLDecodeError as e:
        raise ConfigError(f"Invalid TOML in {path}: {e}") from e
```

- [ ] **Step 4: 跑测试,确认通过**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
python -m pytest tests/test_core.py -v
```

期望:3 passed。

- [ ] **Step 5: 提交**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
git add core.py tests/test_core.py
git commit -m "feat: core.py — ConfigError + load_config"
```

---

## Task 3: core.py — get_token_plan + validate_plan(TDD)

**Files:**
- Modify: `core.py`
- Modify: `tests/test_core.py`

- [ ] **Step 1: 追加失败的测试**

追加到 `tests/test_core.py`:

```python
from core import (  # noqa: E402
    ConfigError,
    get_token_plan,
    load_config,
    validate_plan,
)


def test_get_token_plan_existing():
    """get_token_plan returns the plan dict when it exists."""
    config = {
        "token_plans": {
            "alpha": {"auth_token": "x", "base_url": "y", "model": "z"},
        }
    }
    plan = get_token_plan(config, "alpha")
    assert plan == {"auth_token": "x", "base_url": "y", "model": "z"}


def test_get_token_plan_missing_returns_none():
    """get_token_plan returns None if the plan name is unknown."""
    config = {"token_plans": {"alpha": {"auth_token": "x"}}}
    assert get_token_plan(config, "beta") is None


def test_validate_plan_complete():
    """validate_plan accepts a plan with all required fields."""
    plan = {"auth_token": "x", "base_url": "y", "model": "z"}
    validate_plan("alpha", plan)  # should not raise


def test_validate_plan_missing_auth_token():
    """validate_plan raises ConfigError when auth_token is missing."""
    plan = {"base_url": "y", "model": "z"}
    with pytest.raises(ConfigError, match="auth_token"):
        validate_plan("alpha", plan)


def test_validate_plan_missing_multiple_fields():
    """validate_plan reports all missing fields."""
    plan = {}
    with pytest.raises(ConfigError, match="auth_token") as exc:
        validate_plan("alpha", plan)
    msg = str(exc.value)
    assert "base_url" in msg
    assert "model" in msg
```

更新文件顶部的 `from core import ...` 导入为新内容(已在上面 patch 里覆盖)。

- [ ] **Step 2: 跑测试,确认失败**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
python -m pytest tests/test_core.py -v
```

期望:5 passed,3 failed(`get_token_plan` / `validate_plan` 还不存在)。

- [ ] **Step 3: 实现 get_token_plan + validate_plan**

追加到 `core.py`(在 `load_config` 函数之后):

```python
REQUIRED_PLAN_FIELDS = ("auth_token", "base_url", "model")


def get_token_plan(config: dict[str, Any], name: str) -> dict[str, Any] | None:
    """Look up a token plan by name. Returns None if not found."""
    plans = config.get("token_plans", {})
    if not isinstance(plans, dict):
        return None
    plan = plans.get(name)
    if isinstance(plan, dict):
        return plan
    return None


def validate_plan(plan_name: str, plan: dict[str, Any]) -> None:
    """Raise ConfigError if the plan is missing any required field."""
    missing = [f for f in REQUIRED_PLAN_FIELDS if not plan.get(f)]
    if missing:
        raise ConfigError(
            f"Token plan '{plan_name}' missing required fields: {', '.join(missing)}"
        )
```

- [ ] **Step 4: 跑测试,确认通过**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
python -m pytest tests/test_core.py -v
```

期望:8 passed。

- [ ] **Step 5: 提交**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
git add core.py tests/test_core.py
git commit -m "feat: core.py — get_token_plan + validate_plan"
```

---

## Task 4: core.py — 搬 APIClient

**Files:**
- Modify: `core.py`
- Modify: `token_plan_test.py`(删除 APIClient 类)

- [ ] **Step 1: 把 APIClient 追加到 core.py**

追加到 `core.py`(在最末尾):

```python
import sys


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
            base_url=base_url,
        )

    def call(self, prompt: str, max_tokens: int = 2048) -> dict:
        """Call the LLM API.

        Returns a dict with keys status_code, content, input_tokens, output_tokens,
        latency on success; or status_code, error_message, latency on failure.
        """
        import time
        from anthropic import APIStatusError

        start_time = time.time()
        try:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=max_tokens,
                messages=[{"role": "user", "content": prompt}],
            )
            latency = time.time() - start_time
            return {
                "status_code": 200,
                "content": response.content[0].text if response.content else "",
                "input_tokens": response.usage.input_tokens,
                "output_tokens": response.usage.output_tokens,
                "latency": latency,
            }
        except APIStatusError as e:
            latency = time.time() - start_time
            return {
                "status_code": e.status_code,
                "error_message": str(e.message) if hasattr(e, "message") else str(e),
                "latency": latency,
            }
        except Exception as e:  # network / parse / unknown
            latency = time.time() - start_time
            return {
                "status_code": 0,
                "error_message": str(e),
                "latency": latency,
            }
```

- [ ] **Step 2: 从 token_plan_test.py 删除 APIClient 类**

在 `token_plan_test.py` 中,删除第 167-233 行整个 `APIClient` 类(包括开头的 `class APIClient:` 和结尾的空行)。

- [ ] **Step 3: 验证文件还能 import**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
python -c "from core import APIClient, ConfigError, load_config, get_token_plan, validate_plan; print('OK')"
```

期望输出:`OK`

- [ ] **Step 4: 提交**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
git add core.py token_plan_test.py
git commit -m "refactor: 把 APIClient 从 token_plan_test.py 搬到 core.py"
```

---

## Task 5: token_plan_test.py — 实现 Statistics 类(TDD)

**Files:**
- Modify: `token_plan_test.py`
- Create: `tests/test_statistics.py`

- [ ] **Step 1: 写失败的测试**

写入 `tests/test_statistics.py`:

```python
"""Tests for Statistics class in token_plan_test.py."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from token_plan_test import Statistics  # noqa: E402


def test_initial_state():
    s = Statistics()
    assert s.total_requests == 0
    assert s.successful_requests == 0
    assert s.failed_requests == 0
    assert s.total_input_tokens == 0
    assert s.total_output_tokens == 0
    assert s.latencies == []
    assert s.error_codes == {}
    assert s.first_error_request_id is None
    assert s.first_error_details is None


def test_record_success_updates_counters():
    s = Statistics()
    s.record_success(input_tokens=100, output_tokens=50, latency=1.5)
    assert s.total_requests == 1
    assert s.successful_requests == 1
    assert s.failed_requests == 0
    assert s.total_input_tokens == 100
    assert s.total_output_tokens == 50
    assert s.latencies == [1.5]


def test_record_error_sets_first_error_only_once():
    s = Statistics()
    s.record_error(request_id=3, status_code=429, message="rate limit")
    assert s.failed_requests == 1
    assert s.error_codes == {429: 1}
    assert s.first_error_request_id == 3
    assert s.first_error_details == {
        "request_id": 3,
        "status_code": 429,
        "message": "rate limit",
    }
    # Second error must not overwrite first_error_*
    s.record_error(request_id=7, status_code=500, message="oops")
    assert s.failed_requests == 2
    assert s.error_codes == {429: 1, 500: 1}
    assert s.first_error_request_id == 3


def test_get_success_rate_zero_requests():
    assert Statistics().get_success_rate() == 0.0


def test_get_success_rate_normal():
    s = Statistics()
    for _ in range(7):
        s.record_success(10, 5, 0.1)
    for _ in range(3):
        s.record_error(99, 429, "x")
    assert s.get_success_rate() == 70.0


def test_get_total_tokens_and_avg():
    s = Statistics()
    s.record_success(100, 50, 1.0)
    s.record_success(200, 100, 1.0)
    assert s.get_total_tokens() == 450
    assert s.get_avg_tokens_per_request() == 225.0


def test_get_avg_latency_zero():
    assert Statistics().get_avg_latency() == 0.0


def test_percentile_latency_empty():
    assert Statistics().get_percentile_latency(95) == 0.0


def test_percentile_latency_single():
    s = Statistics()
    s.record_success(0, 0, latency=2.5)
    assert s.get_percentile_latency(95) == 2.5


def test_median_latency_even():
    s = Statistics()
    for v in [1.0, 2.0, 3.0, 4.0]:
        s.record_success(0, 0, latency=v)
    # Linear interp at rank 1.5 → 2.5
    assert s.get_median_latency() == 2.5


def test_percentile_p95_linear_interp():
    s = Statistics()
    for v in range(1, 101):  # 1..100
        s.record_success(0, 0, latency=float(v))
    # rank = 0.95 * 99 = 94.05 → sorted[94] + 0.05 * (sorted[95] - sorted[94])
    # sorted[94] = 95, sorted[95] = 96 → 95.05
    assert s.get_percentile_latency(95) == pytest.approx(95.05)
```

文件末尾追加:

```python
import pytest  # noqa: E402
```

(放到顶部 imports 区域;上面代码块已有结构)。

更干净的版本 — 用这个完整文件替换:

```python
"""Tests for Statistics class in token_plan_test.py."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from token_plan_test import Statistics  # noqa: E402


def test_initial_state():
    s = Statistics()
    assert s.total_requests == 0
    assert s.successful_requests == 0
    assert s.failed_requests == 0
    assert s.total_input_tokens == 0
    assert s.total_output_tokens == 0
    assert s.latencies == []
    assert s.error_codes == {}
    assert s.first_error_request_id is None
    assert s.first_error_details is None


def test_record_success_updates_counters():
    s = Statistics()
    s.record_success(input_tokens=100, output_tokens=50, latency=1.5)
    assert s.total_requests == 1
    assert s.successful_requests == 1
    assert s.failed_requests == 0
    assert s.total_input_tokens == 100
    assert s.total_output_tokens == 50
    assert s.latencies == [1.5]


def test_record_error_sets_first_error_only_once():
    s = Statistics()
    s.record_error(request_id=3, status_code=429, message="rate limit")
    assert s.failed_requests == 1
    assert s.error_codes == {429: 1}
    assert s.first_error_request_id == 3
    assert s.first_error_details == {
        "request_id": 3,
        "status_code": 429,
        "message": "rate limit",
    }
    s.record_error(request_id=7, status_code=500, message="oops")
    assert s.failed_requests == 2
    assert s.error_codes == {429: 1, 500: 1}
    assert s.first_error_request_id == 3


def test_get_success_rate_zero_requests():
    assert Statistics().get_success_rate() == 0.0


def test_get_success_rate_normal():
    s = Statistics()
    for _ in range(7):
        s.record_success(10, 5, 0.1)
    for _ in range(3):
        s.record_error(99, 429, "x")
    assert s.get_success_rate() == 70.0


def test_get_total_tokens_and_avg():
    s = Statistics()
    s.record_success(100, 50, 1.0)
    s.record_success(200, 100, 1.0)
    assert s.get_total_tokens() == 450
    assert s.get_avg_tokens_per_request() == 225.0


def test_get_avg_latency_zero():
    assert Statistics().get_avg_latency() == 0.0


def test_percentile_latency_empty():
    assert Statistics().get_percentile_latency(95) == 0.0


def test_percentile_latency_single():
    s = Statistics()
    s.record_success(0, 0, latency=2.5)
    assert s.get_percentile_latency(95) == 2.5


def test_median_latency_even():
    s = Statistics()
    for v in [1.0, 2.0, 3.0, 4.0]:
        s.record_success(0, 0, latency=v)
    assert s.get_median_latency() == 2.5


def test_percentile_p95_linear_interp():
    s = Statistics()
    for v in range(1, 101):
        s.record_success(0, 0, latency=float(v))
    assert s.get_percentile_latency(95) == pytest.approx(95.05)
```

- [ ] **Step 2: 跑测试,确认失败**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
python -m pytest tests/test_statistics.py -v
```

期望:11 failed,`Statistics` 类还是空壳。

- [ ] **Step 3: 实现 Statistics 类**

替换 `token_plan_test.py` 中第 236-238 行的 `class Statistics: pass`,改为:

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

    def record_success(self, input_tokens: int, output_tokens: int, latency: float) -> None:
        self.total_requests += 1
        self.successful_requests += 1
        self.total_input_tokens += input_tokens
        self.total_output_tokens += output_tokens
        self.latencies.append(latency)

    def record_error(self, request_id: int, status_code: int, message: str) -> None:
        self.total_requests += 1
        self.failed_requests += 1
        self.error_codes[status_code] = self.error_codes.get(status_code, 0) + 1
        if self.first_error_request_id is None:
            self.first_error_request_id = request_id
            self.first_error_details = {
                "request_id": request_id,
                "status_code": status_code,
                "message": message,
            }

    def get_success_rate(self) -> float:
        if self.total_requests == 0:
            return 0.0
        return (self.successful_requests / self.total_requests) * 100

    def get_total_tokens(self) -> int:
        return self.total_input_tokens + self.total_output_tokens

    def get_avg_tokens_per_request(self) -> float:
        if self.total_requests == 0:
            return 0.0
        return self.get_total_tokens() / self.total_requests

    def get_avg_latency(self) -> float:
        if not self.latencies:
            return 0.0
        return sum(self.latencies) / len(self.latencies)

    def get_median_latency(self) -> float:
        return self.get_percentile_latency(50)

    def get_percentile_latency(self, p: int) -> float:
        if not self.latencies:
            return 0.0
        sorted_lat = sorted(self.latencies)
        n = len(sorted_lat)
        if n == 1:
            return sorted_lat[0]
        rank = (p / 100) * (n - 1)
        lower = int(rank)
        fraction = rank - lower
        if lower + 1 >= n:
            return sorted_lat[-1]
        return sorted_lat[lower] + fraction * (sorted_lat[lower + 1] - sorted_lat[lower])
```

- [ ] **Step 4: 跑测试,确认通过**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
python -m pytest tests/test_statistics.py -v
```

期望:11 passed。

- [ ] **Step 5: 提交**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
git add token_plan_test.py tests/test_statistics.py
git commit -m "feat: 实现 Statistics 类(11 个属性 + 8 个方法)"
```

---

## Task 6: token_plan_test.py — 重写 main()

**Files:**
- Modify: `token_plan_test.py`(替换 main 函数 + 删除 InputPregen / PromptGenerator)

- [ ] **Step 1: 从 token_plan_test.py 删除 PromptGenerator + InputPregen**

删除整个 `PromptGenerator` 类(第 40-103 行)和整个 `InputPregen` 类(第 106-164 行)。

- [ ] **Step 2: 在文件顶部添加 import**

在 `token_plan_test.py` 第 35 行附近(其他 import 之间),追加:

```python
from core import APIClient, ConfigError, get_token_plan, load_config, validate_plan
```

- [ ] **Step 3: 重写 main()**

替换 `token_plan_test.py` 第 386-424 行的 `def main():` ... `if __name__ == "__main__":` 整段为:

```python
def main():
    parser = argparse.ArgumentParser(
        description="Token Plan Load Tester — run sequential API calls against MiniMax to find quota limits.",
    )
    parser.add_argument("--inputs", required=True, help="Input files directory")
    parser.add_argument("--plan", required=True, help="Token plan name from tokenplan.toml")
    parser.add_argument("--max", type=int, default=100, help="Maximum number of requests")
    parser.add_argument("--max-tokens", type=int, default=2048, help="Output token limit")
    parser.add_argument(
        "--config",
        default="tokenplan.toml",
        help="Path to tokenplan.toml (default: ./tokenplan.toml)",
    )

    args = parser.parse_args()

    # Load config
    try:
        config = load_config(args.config)
    except ConfigError as e:
        print(f"Error: {e}")
        sys.exit(1)

    # Look up plan
    plan = get_token_plan(config, args.plan)
    if plan is None:
        available = sorted((config.get("token_plans") or {}).keys())
        print(f"Error: token plan '{args.plan}' not found in {args.config}.")
        print(f"Available plans: {available if available else '(none)'}")
        sys.exit(1)
    try:
        validate_plan(args.plan, plan)
    except ConfigError as e:
        print(f"Error: {e}")
        sys.exit(1)

    # Build clients
    api_client = APIClient(
        base_url=plan["base_url"],
        auth_token=plan["auth_token"],
        model=plan["model"],
    )
    stats = Statistics()
    tester = LoadTester(api_client=api_client, stats=stats)

    start_time = datetime.now()
    ok = tester.run(input_dir=args.inputs, max_requests=args.max)
    end_time = datetime.now()

    if not ok:
        sys.exit(1)

    Reporter(stats=stats, start_time=start_time, end_time=end_time).print()


if __name__ == "__main__":
    main()
```

- [ ] **Step 4: 手动验证 — help 工作**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
python token_plan_test.py --help
```

期望:打印 usage + 列出 5 个参数。

- [ ] **Step 5: 手动验证 — 缺 --plan 报错退出码 2**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
python token_plan_test.py --inputs /tmp/nope 2>&1; echo "exit=$?"
```

期望:argparse 报 `the following arguments are required: --plan`,退出码 2。

- [ ] **Step 6: 提交**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
git add token_plan_test.py
git commit -m "feat: 重写 token_plan_test.py main() — 接入 token plan 配置 + Statistics"
```

---

## Task 7: 创建 gen_inputs.py

**Files:**
- Create: `gen_inputs.py`

- [ ] **Step 1: 写入 gen_inputs.py**

写入 `gen_inputs.py`:

```python
#!/usr/bin/env python3
"""Token Plan Input Generator — generate test input files via MiniMax API."""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

from core import APIClient, ConfigError, get_token_plan, load_config, validate_plan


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
        "Write comprehensive cybersecurity threat analysis reports.",
        "Create detailed blockchain architecture documentation.",
        "Compose original poetry collections on modern themes.",
        "Generate comparative analysis of cloud computing platforms.",
        "Write detailed DevOps implementation strategies.",
        "Create comprehensive API testing frameworks and documentation.",
        "Compose critical analysis of emerging programming languages.",
        "Generate detailed machine learning model evaluation reports.",
        "Write comprehensive database optimization guidelines.",
        "Create detailed microservices architecture case studies.",
    ]

    def select(self, index: int) -> str:
        return self.PROMPTS[index % len(self.PROMPTS)]

    def select_with_length_hint(self, index: int, target_tokens: int) -> str:
        prompt = self.select(index)
        return f"{prompt} The output should be approximately {target_tokens} tokens long."


class InputPregen:
    """Generates test input files via LLM."""

    def __init__(self, prompt_gen: PromptGenerator, api_client: APIClient):
        self.prompt_gen = prompt_gen
        self.api_client = api_client
        self.generated_count = 0
        self.error_count = 0

    def generate_inputs(
        self,
        output_dir: str,
        count: int,
        target_tokens: int,
        overwrite: bool = False,
    ) -> bool:
        output_path = Path(output_dir)
        if output_path.exists() and not overwrite:
            print(f"Error: {output_dir} already exists. Use --overwrite to replace.")
            return False

        if output_path.exists():
            shutil.rmtree(output_path)
        output_path.mkdir(parents=True, exist_ok=True)

        total_chars = 0
        total_est_tokens = 0

        for i in range(1, count + 1):
            prompt = self.prompt_gen.select_with_length_hint(i - 1, target_tokens)
            result = self.api_client.call(prompt, max_tokens=target_tokens // 2)

            if result["status_code"] == 200:
                text = result["content"]
                est_tokens = len(text) // 4

                filename = f"input_{i:05d}.txt"
                filepath = output_path / filename
                filepath.write_text(text, encoding="utf-8")

                total_chars += len(text)
                total_est_tokens += est_tokens
                self.generated_count += 1

                print(f"[{i}/{count}] Generated {filename} ({len(text)} chars ≈ {est_tokens} tokens)")
            else:
                self.error_count += 1
                error_msg = result.get("error_message", "Unknown error")
                print(f"[{i}/{count}] Error: {result['status_code']} - {error_msg}")

        print(f"\nCompleted: {self.generated_count} files, {self.error_count} errors")
        print(f"  Total chars: {total_chars:,}")
        print(f"  Est. total tokens: {total_est_tokens:,}")
        print(f"  Avg tokens/file: {total_est_tokens // max(self.generated_count, 1):,}")
        return True


def main():
    parser = argparse.ArgumentParser(
        description="Token Plan Input Generator — pre-generate test input files via MiniMax.",
    )
    parser.add_argument("--out", required=True, help="Output directory for input files")
    parser.add_argument("--count", type=int, default=1000, help="Number of files to generate")
    parser.add_argument("--tokens", type=int, default=100000, help="Target tokens per file")
    parser.add_argument("--overwrite", action="store_true", help="Overwrite existing output directory")
    parser.add_argument(
        "--config",
        default="tokenplan.toml",
        help="Path to tokenplan.toml (default: ./tokenplan.toml)",
    )

    args = parser.parse_args()

    # Load config
    try:
        config = load_config(args.config)
    except ConfigError as e:
        print(f"Error: {e}")
        sys.exit(1)

    # Resolve pregen plan
    pregen_section = config.get("pregen") or {}
    if not isinstance(pregen_section, dict) or "plan" not in pregen_section:
        print(f"Error: [pregen].plan missing in {args.config}")
        sys.exit(1)
    plan_name = pregen_section["plan"]

    plan = get_token_plan(config, plan_name)
    if plan is None:
        available = sorted((config.get("token_plans") or {}).keys())
        print(f"Error: pregen plan '{plan_name}' not found in {args.config}.")
        print(f"Available plans: {available if available else '(none)'}")
        sys.exit(1)
    try:
        validate_plan(plan_name, plan)
    except ConfigError as e:
        print(f"Error: {e}")
        sys.exit(1)

    api_client = APIClient(
        base_url=plan["base_url"],
        auth_token=plan["auth_token"],
        model=plan["model"],
    )
    prompt_gen = PromptGenerator()
    pregen = InputPregen(prompt_gen=prompt_gen, api_client=api_client)

    ok = pregen.generate_inputs(
        output_dir=args.out,
        count=args.count,
        target_tokens=args.tokens,
        overwrite=args.overwrite,
    )
    if not ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: 手动验证 — help 工作**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
python gen_inputs.py --help
```

期望:打印 usage + 列出 5 个参数。

- [ ] **Step 3: 手动验证 — 配置错时退出码 1**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
python gen_inputs.py --out /tmp/test_inputs --config /tmp/nonexistent.toml 2>&1; echo "exit=$?"
```

期望:打印 `Error: Config file not found: ...`,退出码 1。

- [ ] **Step 4: 提交**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
git add gen_inputs.py
git commit -m "feat: 创建 gen_inputs.py — 输入生成独立脚本 + 配 pregen.plan"
```

---

## Task 8: 改 tests/test_prompts.py 的 import

**Files:**
- Modify: `tests/test_prompts.py`

- [ ] **Step 1: 替换 import**

把 `tests/test_prompts.py` 第 3 行:

```python
from token_plan_test import PromptGenerator
```

改为:

```python
from gen_inputs import PromptGenerator
```

(注意:`sys.path.insert(0, '.')` 那行可以保留或删除 — pytest 默认从项目根跑,不需要;但留着也无害。)

- [ ] **Step 2: 跑测试,确认通过**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
python -m pytest tests/test_prompts.py -v
```

期望:3 passed。

- [ ] **Step 3: 提交**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
git add tests/test_prompts.py
git commit -m "test: test_prompts import 路径调整 — PromptGenerator 在 gen_inputs.py"
```

---

## Task 9: 创建 tests/test_cli_smoke.py

**Files:**
- Create: `tests/test_cli_smoke.py`

- [ ] **Step 1: 写 smoke test**

写入 `tests/test_cli_smoke.py`:

```python
"""End-to-end smoke test for token_plan_test.py CLI."""
import subprocess
import sys
from pathlib import Path

import pytest


def _write_minimal_config(path: Path) -> None:
    """Write a tokenplan.toml with one example plan."""
    path.write_text(
        '[token_plans.example]\n'
        'auth_token = "smoke-test-token-not-real"\n'
        'base_url = "https://api.minimaxi.com/anthropic"\n'
        'model = "MiniMax-M2.7"\n'
        '\n[pregen]\n'
        'plan = "example"\n',
        encoding="utf-8",
    )


def test_token_plan_test_exits_1_on_empty_inputs(tmp_path: Path):
    """token_plan_test.py exits 1 and prints 'No input files found' when --inputs is empty."""
    config_path = tmp_path / "tokenplan.toml"
    _write_minimal_config(config_path)

    empty_inputs = tmp_path / "empty_inputs"
    empty_inputs.mkdir()

    repo_root = Path(__file__).resolve().parents[1]
    script = repo_root / "token_plan_test.py"

    result = subprocess.run(
        [
            sys.executable,
            str(script),
            "--inputs", str(empty_inputs),
            "--plan", "example",
            "--config", str(config_path),
            "--max", "1",
        ],
        capture_output=True,
        text=True,
        cwd=str(repo_root),
    )

    assert result.returncode == 1, (
        f"Expected exit 1, got {result.returncode}\n"
        f"stdout: {result.stdout}\nstderr: {result.stderr}"
    )
    combined = result.stdout + result.stderr
    assert "No input files found" in combined, (
        f"Expected 'No input files found' in output, got:\n{combined}"
    )


def test_token_plan_test_exits_1_on_unknown_plan(tmp_path: Path):
    """token_plan_test.py exits 1 when --plan name doesn't exist in config."""
    config_path = tmp_path / "tokenplan.toml"
    _write_minimal_config(config_path)

    repo_root = Path(__file__).resolve().parents[1]
    script = repo_root / "token_plan_test.py"

    result = subprocess.run(
        [
            sys.executable,
            str(script),
            "--inputs", str(tmp_path),
            "--plan", "nonexistent",
            "--config", str(config_path),
        ],
        capture_output=True,
        text=True,
        cwd=str(repo_root),
    )

    assert result.returncode == 1
    combined = result.stdout + result.stderr
    assert "nonexistent" in combined
    assert "Available plans" in combined
```

- [ ] **Step 2: 跑测试,确认通过**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
python -m pytest tests/test_cli_smoke.py -v
```

期望:2 passed。

- [ ] **Step 3: 提交**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
git add tests/test_cli_smoke.py
git commit -m "test: 加 CLI smoke test — empty inputs + unknown plan 都退出码 1"
```

---

## Task 10: 更新 README.md

**Files:**
- Modify: `README.md`

- [ ] **Step 1: 替换"快速开始"段**

把 `README.md` 第 5-29 行(从 `## 快速开始` 到 `python token_plan_test.py run --inputs ./inputs --max 100` 末尾)整段替换为:

````markdown
## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置 token plan

```bash
cp tokenplan.toml.example tokenplan.toml
# 编辑 tokenplan.toml,把 auth_token 替换成真实值
```

`tokenplan.toml` 已在 `.gitignore` 中,不会被提交。

### 3. 生成测试输入

```bash
python gen_inputs.py --out ./inputs --count 1000 --tokens 100000
```

读取 `tokenplan.toml` 的 `[pregen].plan` 字段,用对应 plan 的凭据调用 MiniMax 生成输入。

### 4. 执行压测

```bash
python token_plan_test.py --inputs ./inputs --plan my_plan --max 100
```

`--plan` 必填,指定要测的 token plan。配置中每个 plan 是一组凭据+模型+URL 的组合,适合在多个账号/模型间切换。
````

- [ ] **Step 2: 替换"命令参考"段**

把 `README.md` 第 31-76 行(从 `## 命令参考` 到末尾的 `--auth-token` 描述)整段替换为:

````markdown
## 命令参考

### `gen_inputs.py` — 输入生成

```bash
python gen_inputs.py \
  --out ./inputs \
  --count 1000 \
  --tokens 100000 \
  [--overwrite] \
  [--config tokenplan.toml]
```

**参数:**
- `--out` (必需): 输出目录
- `--count`: 生成文件数,默认 1000
- `--tokens`: 单文件目标 token 数,默认 100000
- `--overwrite`: 已存在目录是否覆盖
- `--config`: 配置文件路径,默认 `./tokenplan.toml`

**API 配置**:从配置文件读取,通过 `[pregen].plan` 字段选择。

### `token_plan_test.py` — 压测运行

```bash
python token_plan_test.py \
  --inputs ./inputs \
  --plan my_plan \
  --max 100 \
  [--max-tokens 2048] \
  [--config tokenplan.toml]
```

**参数:**
- `--inputs` (必需): 输入文件目录
- `--plan` (必需,无默认): token plan 名,对应 `tokenplan.toml` 中 `[token_plans.<name>]` 段
- `--max`: 最大请求数,默认 100
- `--max-tokens`: 输出 token 上限,默认 2048
- `--config`: 配置文件路径,默认 `./tokenplan.toml`

**API 配置**:全部从配置文件的 `[token_plans.<--plan>]` 段读取。**没有任何默认值**——必须显式指定 plan,避免误测。

## Token Plan 配置

`tokenplan.toml`(项目根):

```toml
[token_plans.default]
auth_token = "sk-..."
base_url = "https://api.minimaxi.com/anthropic"
model = "MiniMax-M2.7"

[token_plans.test]
auth_token = "sk-..."
base_url = "https://api.minimaxi.com/anthropic"
model = "MiniMax-M3"

[pregen]
plan = "default"
```

多 plan 设计便于:
- 测试不同账号(每个账号一个 plan)
- 测试不同模型(同 token、不同 model)
- 切换 base URL(私有部署 vs 官方)

`gen_inputs.py` 用 `[pregen].plan` 指定的 plan,`token_plan_test.py` 用 `--plan` 指定的 plan。两者互不干扰。
````

(注意:原 README 第 78-115 行的"输出示例"段保留不动。)

- [ ] **Step 3: 跑测试 + 检查渲染**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
python -m pytest tests/ -v
```

期望:全部测试通过(目前应至少 8 + 11 + 3 + 2 = 24 个)。

目视检查 `README.md` 渲染:命令块、表格、配置示例都可读。

- [ ] **Step 4: 提交**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
git add README.md
git commit -m "docs: README — 双入口命令 + token plan 配置概念"
```

---

## Task 11: 更新 design-context.md

**Files:**
- Modify: `design-context.md`

- [ ] **Step 1: 替换"项目结构"行**

把 `design-context.md` 第 26 行(项目结构行):

```
| 项目结构 | **单脚本** + `argparse` 子命令 |
```

改为:

```
| 项目结构 | 两个独立工具:`token_plan_test.py`(压测)+ `gen_inputs.py`(输入生成)+ `core.py`(共享)+ `tokenplan.toml`(配置) |
```

- [ ] **Step 2: 更新"架构"段**

把 `design-context.md` 第 29-35 行的"## 架构(已展示 §1,待确认)"段,改为:

```markdown
## 架构(已落地)

- `token_plan_test.py` — 压测工具,独立 argparse 入口,API 配置通过 `--plan` 从 `tokenplan.toml` 取,**无默认值**
- `gen_inputs.py` — 输入生成工具,独立 argparse 入口,API 配置通过 `[pregen].plan` 从 `tokenplan.toml` 取
- `core.py` — 共享 `APIClient` + `load_config` + `get_token_plan` + `validate_plan` + `ConfigError`
- `tokenplan.toml` — token plan 注册表(配置多组凭据 + 模型)
- `tests/` — `test_core.py`(配置加载)+ `test_statistics.py`(统计)+ `test_prompts.py`(prompt 池)+ `test_cli_smoke.py`(CLI 端到端)
```

- [ ] **Step 3: 更新"brainstorming 流程位置"段**

把 `design-context.md` 第 58-60 行:

```markdown
已完成: §1 探索 / §2 澄清(8 问)/ §3 方案 / §4 设计(§1 通过,§2 被打回)
未完成: §5 写 spec / §6 spec 自审 / §7 用户审 spec / §8 调 writing-plans
```

改为:

```markdown
已完成: §1 探索 / §2 澄清(8 问)/ §3 方案 / §4 设计(§1 通过,§2 后续按用户决定实现为 LLM 生成方案)/ §5 spec / §6 spec 自审 / §7 用户审 spec / §8 writing-plans
当前: v2.0 最小修复设计中(详见 `docs/superpowers/specs/2026-06-16-token-plan-minimal-fix.md`)
```

- [ ] **Step 4: 提交**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
git add design-context.md
git commit -m "docs: design-context.md — 项目结构改为双入口 + 流程位置更新"
```

---

## Task 12: 最终验证

**Files:** 无新增/修改(纯验证)

- [ ] **Step 1: 跑全测试套件**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
python -m pytest tests/ -v
```

期望:全部通过(应该至少 24 个:test_core 8 + test_statistics 11 + test_prompts 3 + test_cli_smoke 2)。

- [ ] **Step 2: 手动 smoke — gen_inputs.py 错误路径**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
python gen_inputs.py --out /tmp/test_smoke --config /tmp/nope.toml 2>&1; echo "exit=$?"
```

期望:打印 `Error: Config file not found`,退出码 1。

- [ ] **Step 3: 手动 smoke — token_plan_test.py 错误路径**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
# 准备一个最小配置 + 空 inputs 目录
TMPDIR=$(mktemp -d)
cat > "$TMPDIR/tokenplan.toml" <<EOF
[token_plans.example]
auth_token = "fake"
base_url = "https://x"
model = "y"

[pregen]
plan = "example"
EOF
mkdir "$TMPDIR/inputs"
python token_plan_test.py --inputs "$TMPDIR/inputs" --plan example --config "$TMPDIR/tokenplan.toml" 2>&1; echo "exit=$?"
```

期望:打印 `No input files found`,退出码 1。

- [ ] **Step 4: 检查 git 状态**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
git status
git log --oneline -15
```

期望:
- `git status` 干净(无 uncommitted 改动,`__pycache__/` 等已在 `.gitignore` 中)
- `git log` 显示本次修复的 8-10 个新提交,按 Task 顺序排列

- [ ] **Step 5: 完成**

无需提交 — 这是验收步骤。如果任何 verification 失败,回到对应 Task 排查。
