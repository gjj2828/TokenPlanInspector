# Token Plan 多端点协议支持实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在 `tokenplan.toml` 引入端点类型字段(`type`),`core.py` 拆出两个独立 client 类(AnthropicMessages + OpenAICompletions),`token_plan_test.py` / `gen_inputs.py` 通过 `make_client(plan)` 工厂按 type 选对应 SDK 调用,字段名从 `auth_token` 统一改成 `api_key`。

**Architecture:** 单仓库扩展。`core.py` 是改动核心 —— 删旧 `APIClient`,新增两个独立 client 类(无共同基类,鸭子类型)+ `make_client(plan)` 工厂 + `SUPPORTED_PLAN_TYPES` 白名单常量。`validate_plan` 扩展校验 `type` 字段(必填 + 值必须在白名单内)。两个调用方文件(`token_plan_test.py` / `gen_inputs.py`)只改一行(`APIClient(...)` → `make_client(plan)`)。`Statistics` / `Reporter` / `LoadTester` / `InputPregen` / `PromptGenerator` 零改动。所有 client 测试用 `unittest.mock` 替换 SDK,无网络依赖。

**Tech Stack:** Python 3.8+(3.11+ 用 `tomllib`,3.8-3.10 用 `tomli` 后备)、Anthropic SDK、OpenAI SDK 1.x、pytest、TOML、unittest.mock

**Spec:** `docs/superpowers/specs/2026-06-16-tokenplan-multi-endpoint.md`

**依赖:** `anthropic`(已有)、`tomli`(已有,仅 Python < 3.11)、`openai>=1.0.0`(新增)

---

## 文件结构

| 路径 | 状态 | 责任 |
|---|---|---|
| `core.py` | 改 | 删除 `APIClient`;新增 `SUPPORTED_PLAN_TYPES`、`AnthropicMessagesClient`、`OpenAICompletionsClient`、`make_client()`;`validate_plan` 扩展校验 `type` |
| `token_plan_test.py` | 改 | `main()` 把 `APIClient(...)` 改为 `make_client(plan)` |
| `gen_inputs.py` | 改 | `main()` 同上 |
| `tokenplan.toml.example` | 改 | `auth_token` → `api_key`;现有示例 plan 加 `type = "anthropic-messages"`;新增 openai 示例 plan 段 |
| `requirements.txt` | 改 | 加 `openai>=1.0.0` |
| `tests/test_core.py` | 改 | 加 3 个新失败路径测试 |
| `tests/test_anthropic_messages_client.py` | 新建 | 5 个 mock 测试 |
| `tests/test_openai_completions_client.py` | 新建 | 5 个 mock 测试 |
| `tests/test_cli_smoke.py` | 改 | fixture 字段调整 |
| `README.md` | 改 | 配置示例章节加 `type` 字段说明 + 消歧注释 |
| `design-context.md` | 改 | 设计要素表加一行 |

---

## Task 1: 依赖准备

**Files:**
- Modify: `requirements.txt`

- [ ] **Step 1: 在 requirements.txt 末尾追加 `openai>=1.0.0`**

读取 `requirements.txt` 现状(当前内容为 `anthropic>=0.9.0` 和 `tomli>=2.0;python_version<"3.11"`)。在文件末尾追加一行 `openai>=1.0.0`,最终内容为:

```
anthropic>=0.9.0
tomli>=2.0;python_version<"3.11"
openai>=1.0.0
```

- [ ] **Step 2: 跑 `pip install -r requirements.txt`**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
pip install -r requirements.txt
```

期望输出:成功安装,`Successfully installed openai-X.Y.Z`(具体版本号随时间变)。

- [ ] **Step 3: 验证 openai 可导入**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
python -c "import openai; print(openai.__version__)"
```

期望:打印类似 `1.X.Y` 的版本号,**非空**且无 ImportError。

- [ ] **Step 4: 提交**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
git add requirements.txt
git commit -m "chore: 加 openai>=1.0.0 依赖"
```

---

## Task 2: core.py — `SUPPORTED_PLAN_TYPES` + `validate_plan` 扩展 type 校验(TDD)

**Files:**
- Modify: `core.py`
- Modify: `tests/test_core.py`

- [ ] **Step 1: 在 `tests/test_core.py` 末尾追加 3 个失败测试**

```python
def test_validate_plan_missing_type():
    """validate_plan raises ConfigError when 'type' is missing."""
    plan = {"api_key": "x", "base_url": "y", "model": "z"}
    with pytest.raises(ConfigError, match="type"):
        validate_plan("alpha", plan)


def test_validate_plan_invalid_type():
    """validate_plan raises ConfigError when 'type' has an unknown value."""
    plan = {"type": "bogus-endpoint", "api_key": "x", "base_url": "y", "model": "z"}
    with pytest.raises(ConfigError, match="type"):
        validate_plan("alpha", plan)


def test_validate_plan_no_token_plans_section():
    """validate_plan raises ConfigError when given an empty plan dict (no fields at all)."""
    with pytest.raises(ConfigError, match="type"):
        validate_plan("alpha", {})
```

同时,把文件顶部的 `from core import ...` 导入改为同时导入 `make_client`(后面 Task 会用到,先占位):

```python
from core import (  # noqa: E402
    ConfigError,
    get_token_plan,
    load_config,
    validate_plan,
)
```

(如果已经导入了,无需再动;只需要确认这 4 个名字都在导入里。)

- [ ] **Step 2: 跑测试,确认失败**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
python -m pytest tests/test_core.py -v
```

期望:原本 8 个测试 + 新 3 个 = 11 个,3 个新增的 `test_validate_plan_missing_type`、`test_validate_plan_invalid_type`、`test_validate_plan_no_token_plans_section` 全部 FAIL,失败信息含 "type"。

- [ ] **Step 3: 修改 `core.py`,新增 `SUPPORTED_PLAN_TYPES` 常量,并扩展 `validate_plan`**

把现有 `core.py` 中的:

```python
REQUIRED_PLAN_FIELDS = ("auth_token", "base_url", "model")
```

替换为:

```python
SUPPORTED_PLAN_TYPES = ("anthropic-messages", "openai-completions")
REQUIRED_PLAN_FIELDS = ("type", "api_key", "base_url", "model")
```

(把 `SUPPORTED_PLAN_TYPES` 加在 `REQUIRED_PLAN_FIELDS` 之前。)

把现有 `validate_plan`:

```python
def validate_plan(plan_name: str, plan: dict[str, Any]) -> None:
    """Raise ConfigError if the plan is missing any required field."""
    missing = [f for f in REQUIRED_PLAN_FIELDS if not plan.get(f)]
    if missing:
        raise ConfigError(
            f"Token plan '{plan_name}' missing required fields: {', '.join(missing)}"
        )
```

替换为:

```python
def validate_plan(plan_name: str, plan: dict[str, Any]) -> None:
    """Raise ConfigError if the plan is missing any required field or has an unknown type."""
    if not isinstance(plan, dict):
        raise ConfigError(
            f"Token plan '{plan_name}' must be a TOML table, got {type(plan).__name__}"
        )
    if not plan.get("type"):
        raise ConfigError(
            f"Token plan '{plan_name}': 'type' is required and must be one of: "
            f"{', '.join(SUPPORTED_PLAN_TYPES)}"
        )
    if plan["type"] not in SUPPORTED_PLAN_TYPES:
        raise ConfigError(
            f"Token plan '{plan_name}': 'type' is required and must be one of: "
            f"{', '.join(SUPPORTED_PLAN_TYPES)}"
        )
    missing = [f for f in REQUIRED_PLAN_FIELDS if f != "type" and not plan.get(f)]
    if missing:
        raise ConfigError(
            f"Token plan '{plan_name}' missing required fields: {', '.join(missing)}"
        )
```

(逻辑:先确认是 dict → 检查 type 字段存在 → 检查 type 值在白名单 → 检查其余三个必填字段。type 必填被显式校验过,所以"missing"列表里要排除 type 避免重复报。)

- [ ] **Step 4: 跑测试,确认通过**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
python -m pytest tests/test_core.py -v
```

期望:11 passed(8 原有 + 3 新增)。

- [ ] **Step 5: 提交**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
git add core.py tests/test_core.py
git commit -m "feat: validate_plan 校验 type 字段 + SUPPORTED_PLAN_TYPES 白名单"
```

---

## Task 3: core.py — 实现 `AnthropicMessagesClient`(TDD)

**Files:**
- Create: `tests/test_anthropic_messages_client.py`
- Modify: `core.py`

- [ ] **Step 1: 创建 `tests/test_anthropic_messages_client.py`,写 5 个失败测试**

写入 `tests/test_anthropic_messages_client.py`:

```python
"""Tests for AnthropicMessagesClient in core.py."""
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core import AnthropicMessagesClient  # noqa: E402


def _make_response_mock(*, input_tokens: int = 100, output_tokens: int = 50, content_text: str = "hi"):
    """Build a mock Anthropic response with the .content/.usage shape we need."""
    content_block = MagicMock()
    content_block.text = content_text
    response = MagicMock()
    response.content = [content_block]
    response.usage.input_tokens = input_tokens
    response.usage.output_tokens = output_tokens
    return response


def test_call_success_returns_normalized_dict():
    client = AnthropicMessagesClient(
        base_url="https://example.com", api_key="sk-test", model="test-model"
    )
    with patch.object(client._client.messages, "create", return_value=_make_response_mock()):
        result = client.call("hello", max_tokens=10)
    assert result["status_code"] == 200
    assert result["content"] == "hi"
    assert result["input_tokens"] == 100
    assert result["output_tokens"] == 50
    assert isinstance(result["latency"], float)
    assert result["latency"] >= 0


def test_call_api_status_error_returns_error_dict():
    from anthropic import APIStatusError
    client = AnthropicMessagesClient(
        base_url="https://example.com", api_key="sk-test", model="test-model"
    )
    fake_err = APIStatusError(
        message="rate limit", request=MagicMock(), body=None
    )
    fake_err.status_code = 429
    with patch.object(client._client.messages, "create", side_effect=fake_err):
        result = client.call("hello", max_tokens=10)
    assert result["status_code"] == 429
    assert "rate limit" in result["error_message"]
    assert isinstance(result["latency"], float)


def test_call_network_error_returns_status_zero():
    client = AnthropicMessagesClient(
        base_url="https://example.com", api_key="sk-test", model="test-model"
    )
    with patch.object(client._client.messages, "create", side_effect=RuntimeError("connection reset")):
        result = client.call("hello", max_tokens=10)
    assert result["status_code"] == 0
    assert "connection reset" in result["error_message"]
    assert isinstance(result["latency"], float)


def test_call_empty_content_doesnt_crash():
    client = AnthropicMessagesClient(
        base_url="https://example.com", api_key="sk-test", model="test-model"
    )
    response = MagicMock()
    response.content = []
    response.usage.input_tokens = 0
    response.usage.output_tokens = 0
    with patch.object(client._client.messages, "create", return_value=response):
        result = client.call("hello", max_tokens=10)
    assert result["status_code"] == 200
    assert result["content"] == ""
    assert result["input_tokens"] == 0
    assert result["output_tokens"] == 0
```

(第 5 个测试 `test_import_error_exits_with_message` 不写进这个文件 —— 详见 Task 6 集中处理所有 import-error 路径。)

- [ ] **Step 2: 跑测试,确认失败**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
python -m pytest tests/test_anthropic_messages_client.py -v
```

期望:4 个测试全部 FAIL,失败信息含 `ImportError: cannot import name 'AnthropicMessagesClient' from 'core'`。

- [ ] **Step 3: 在 `core.py` 中实现 `AnthropicMessagesClient`**

在 `core.py` 末尾(在现有 `APIClient` 之后,**先不要删除** `APIClient`,本 Task 只追加)追加以下类:

```python
class AnthropicMessagesClient:
    """调用 Anthropic Messages API(Anthropic 官方 + 兼容服务)。"""

    def __init__(self, base_url: str, api_key: str, model: str):
        try:
            from anthropic import Anthropic
        except ImportError:
            print("Error: anthropic package not found. Install with: pip install anthropic")
            sys.exit(1)
        self.base_url = base_url
        self.api_key = api_key
        self.model = model
        self._client = Anthropic(api_key=api_key, base_url=base_url)

    def call(self, prompt: str, max_tokens: int = 2048) -> dict:
        import time
        from anthropic import APIStatusError
        start = time.time()
        try:
            resp = self._client.messages.create(
                model=self.model,
                max_tokens=max_tokens,
                messages=[{"role": "user", "content": prompt}],
            )
            return {
                "status_code": 200,
                "content": resp.content[0].text if resp.content else "",
                "input_tokens": resp.usage.input_tokens,
                "output_tokens": resp.usage.output_tokens,
                "latency": time.time() - start,
            }
        except APIStatusError as e:
            return {
                "status_code": e.status_code,
                "error_message": str(e.message) if hasattr(e, "message") else str(e),
                "latency": time.time() - start,
            }
        except Exception as e:
            return {"status_code": 0, "error_message": str(e), "latency": time.time() - start}
```

- [ ] **Step 4: 跑测试,确认通过**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
python -m pytest tests/test_anthropic_messages_client.py -v
```

期望:4 passed。

- [ ] **Step 5: 提交**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
git add core.py tests/test_anthropic_messages_client.py
git commit -m "feat: AnthropicMessagesClient 类(Anthropic 协议 + 兼容服务)"
```

---

## Task 4: core.py — 实现 `OpenAICompletionsClient`(TDD)

**Files:**
- Create: `tests/test_openai_completions_client.py`
- Modify: `core.py`

- [ ] **Step 1: 创建 `tests/test_openai_completions_client.py`,写 4 个失败测试**

写入 `tests/test_openai_completions_client.py`:

```python
"""Tests for OpenAICompletionsClient in core.py."""
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core import OpenAICompletionsClient  # noqa: E402


def _make_response_mock(*, prompt_tokens: int = 100, completion_tokens: int = 50, content: str = "hi"):
    """Build a mock OpenAI chat completion response with the .choices/.usage shape we need."""
    message = MagicMock()
    message.content = content
    choice = MagicMock()
    choice.message = message
    response = MagicMock()
    response.choices = [choice]
    response.usage.prompt_tokens = prompt_tokens
    response.usage.completion_tokens = completion_tokens
    return response


def test_call_success_translates_token_field_names():
    """OpenAI uses prompt_tokens/completion_tokens; we normalize to input_tokens/output_tokens."""
    client = OpenAICompletionsClient(
        base_url="https://example.com", api_key="sk-test", model="test-model"
    )
    with patch.object(client._client.chat.completions, "create", return_value=_make_response_mock()):
        result = client.call("hello", max_tokens=10)
    assert result["status_code"] == 200
    assert result["input_tokens"] == 100
    assert result["output_tokens"] == 50
    assert isinstance(result["latency"], float)
    assert result["latency"] >= 0


def test_call_success_extracts_message_content():
    client = OpenAICompletionsClient(
        base_url="https://example.com", api_key="sk-test", model="test-model"
    )
    with patch.object(
        client._client.chat.completions, "create",
        return_value=_make_response_mock(content="pong"),
    ):
        result = client.call("ping", max_tokens=10)
    assert result["content"] == "pong"


def test_call_api_status_error_returns_error_dict():
    from openai import APIStatusError
    client = OpenAICompletionsClient(
        base_url="https://example.com", api_key="sk-test", model="test-model"
    )
    fake_err = APIStatusError(
        message="rate limit", request=MagicMock(), body=None
    )
    fake_err.status_code = 429
    with patch.object(client._client.chat.completions, "create", side_effect=fake_err):
        result = client.call("hello", max_tokens=10)
    assert result["status_code"] == 429
    assert "rate limit" in result["error_message"]
    assert isinstance(result["latency"], float)


def test_call_network_error_returns_status_zero():
    client = OpenAICompletionsClient(
        base_url="https://example.com", api_key="sk-test", model="test-model"
    )
    with patch.object(
        client._client.chat.completions, "create",
        side_effect=RuntimeError("dns failed"),
    ):
        result = client.call("hello", max_tokens=10)
    assert result["status_code"] == 0
    assert "dns failed" in result["error_message"]
    assert isinstance(result["latency"], float)
```

- [ ] **Step 2: 跑测试,确认失败**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
python -m pytest tests/test_openai_completions_client.py -v
```

期望:4 个测试全部 FAIL,失败信息含 `ImportError: cannot import name 'OpenAICompletionsClient' from 'core'`。

- [ ] **Step 3: 在 `core.py` 末尾追加 `OpenAICompletionsClient`**

```python
class OpenAICompletionsClient:
    """调用 OpenAI Chat Completions API(OpenAI 官方 + 兼容服务)。

    注:类名沿用项目约定的 'openai-completions' 字面,
    实际调用的是 /v1/chat/completions(非 legacy /v1/completions)。
    """

    def __init__(self, base_url: str, api_key: str, model: str):
        try:
            from openai import OpenAI
        except ImportError:
            print("Error: openai package not found. Install with: pip install openai")
            sys.exit(1)
        self.base_url = base_url
        self.api_key = api_key
        self.model = model
        self._client = OpenAI(api_key=api_key, base_url=base_url)

    def call(self, prompt: str, max_tokens: int = 2048) -> dict:
        import time
        from openai import APIStatusError
        start = time.time()
        try:
            resp = self._client.chat.completions.create(
                model=self.model,
                max_tokens=max_tokens,
                messages=[{"role": "user", "content": prompt}],
            )
            return {
                "status_code": 200,
                "content": resp.choices[0].message.content or "",
                "input_tokens": resp.usage.prompt_tokens,
                "output_tokens": resp.usage.completion_tokens,
                "latency": time.time() - start,
            }
        except APIStatusError as e:
            return {
                "status_code": e.status_code,
                "error_message": str(e.message) if hasattr(e, "message") else str(e),
                "latency": time.time() - start,
            }
        except Exception as e:
            return {"status_code": 0, "error_message": str(e), "latency": time.time() - start}
```

- [ ] **Step 4: 跑测试,确认通过**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
python -m pytest tests/test_openai_completions_client.py -v
```

期望:4 passed。

- [ ] **Step 5: 提交**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
git add core.py tests/test_openai_completions_client.py
git commit -m "feat: OpenAICompletionsClient 类(OpenAI Chat Completions 协议 + 兼容服务)"
```

---

## Task 5: core.py — 实现 `make_client(plan)` 工厂(TDD)

**Files:**
- Modify: `core.py`
- Modify: `tests/test_core.py`

- [ ] **Step 1: 在 `tests/test_core.py` 末尾追加 4 个失败测试**

```python
def test_make_client_anthropic_messages():
    """make_client returns AnthropicMessagesClient for type=anthropic-messages."""
    plan = {
        "type": "anthropic-messages",
        "api_key": "x",
        "base_url": "https://example.com",
        "model": "m",
    }
    from core import make_client
    client = make_client(plan)
    assert isinstance(client, AnthropicMessagesClient)


def test_make_client_openai_completions():
    """make_client returns OpenAICompletionsClient for type=openai-completions."""
    plan = {
        "type": "openai-completions",
        "api_key": "x",
        "base_url": "https://example.com",
        "model": "m",
    }
    from core import make_client
    client = make_client(plan)
    assert isinstance(client, OpenAICompletionsClient)


def test_make_client_unknown_type_raises_config_error():
    """make_client raises ConfigError for unknown type values."""
    from core import make_client
    plan = {
        "type": "bogus",
        "api_key": "x",
        "base_url": "https://example.com",
        "model": "m",
    }
    with pytest.raises(ConfigError, match="Unknown token plan type"):
        make_client(plan)


def test_make_client_missing_type_raises_config_error():
    """make_client raises ConfigError when type is missing (defensive — validate_plan should catch first)."""
    from core import make_client
    plan = {"api_key": "x", "base_url": "https://example.com", "model": "m"}
    with pytest.raises(ConfigError, match="Unknown token plan type"):
        make_client(plan)
```

同时,修改文件顶部的 `from core import ...` 块为:

```python
from core import (  # noqa: E402
    AnthropicMessagesClient,
    ConfigError,
    OpenAICompletionsClient,
    get_token_plan,
    load_config,
    make_client,
    validate_plan,
)
```

(确保 `AnthropicMessagesClient` / `OpenAICompletionsClient` / `make_client` 都被导入。)

- [ ] **Step 2: 跑测试,确认失败**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
python -m pytest tests/test_core.py -v
```

期望:11 原有 + 4 新增 = 15 个。4 个 `test_make_client_*` 全部 FAIL,失败信息含 `ImportError: cannot import name 'make_client' from 'core'`。

- [ ] **Step 3: 在 `core.py` 末尾(在两个 client 类之后)追加 `make_client`**

```python
def make_client(plan: dict[str, Any]):
    """按 plan["type"] 构造对应 client 实例(鸭子类型,无共同基类)。

    Raises ConfigError if type is unknown or missing.
    """
    t = plan.get("type") if isinstance(plan, dict) else None
    if t == "anthropic-messages":
        return AnthropicMessagesClient(plan["base_url"], plan["api_key"], plan["model"])
    if t == "openai-completions":
        return OpenAICompletionsClient(plan["base_url"], plan["api_key"], plan["model"])
    raise ConfigError(
        f"Unknown token plan type: {t!r}. "
        f"Expected one of: {', '.join(SUPPORTED_PLAN_TYPES)}"
    )
```

- [ ] **Step 4: 跑测试,确认通过**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
python -m pytest tests/test_core.py -v
```

期望:15 passed。

- [ ] **Step 5: 提交**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
git add core.py tests/test_core.py
git commit -m "feat: make_client(plan) 工厂 + 共享 SUPPORTED_PLAN_TYPES 白名单"
```

---

## Task 6: core.py — 删除旧 `APIClient` 类

**Files:**
- Modify: `core.py`

- [ ] **Step 1: 确认没有别处引用旧 `APIClient`**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
grep -rn "APIClient" --include="*.py" .
```

期望输出应只出现以下场景(无 `import APIClient` 出现在 `token_plan_test.py` / `gen_inputs.py` / 测试文件):
- `core.py`:`class APIClient:`(待删)
- 可能 `token_plan_test.py` 早期版本有 `from core import APIClient`(待改)
- 可能 `gen_inputs.py` 早期版本有(待改)

如果 `token_plan_test.py` 或 `gen_inputs.py` 仍 import 旧 `APIClient`,记下位置,下一步先改 import(Task 7 / 8 会处理 main() 调用,但本 Task 也要顺手把 import 改对)。如果这两个文件没引用 `APIClient`,直接进 Step 2。

- [ ] **Step 2: 删除 `core.py` 中的 `APIClient` 类**

打开 `core.py`,找到 `class APIClient:` 起始(用 `import sys` 紧接在 `validate_plan` 之后这一行作为定位锚点),删除整个 `APIClient` 类块 —— 从 `import sys` 那行到类最后一个 return dict 之后的下一个空行/下一个 `class` 之前。

精确删除范围(从 `core.py` 第 57 行起的整个块):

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
        ...
```

全部删除(连同中间的 `import sys`)。

- [ ] **Step 3: 跑全测试套件,确认删除没破坏现有逻辑**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
python -m pytest tests/ -v
```

期望:全部通过(test_core 15 + test_anthropic_messages_client 4 + test_openai_completions_client 4 + test_statistics 11 + test_prompts 3 + test_cli_smoke 2 = 39 passed)。

如果失败,检查:
- 是否某个测试还引用旧 `APIClient` → 改为 `AnthropicMessagesClient` 或 `make_client()`
- 是否 `token_plan_test.py` / `gen_inputs.py` 还在 import `APIClient` → 进 Task 7 / 8 处理

- [ ] **Step 4: 提交**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
git add core.py
git commit -m "refactor: 删除旧 APIClient 类(职责已由两个 client 子类 + make_client 接管)"
```

---

## Task 7: `token_plan_test.py` — `main()` 改用 `make_client`

**Files:**
- Modify: `token_plan_test.py`

- [ ] **Step 1: 修改 `from core import ...` 行**

在 `token_plan_test.py` 第 39 行附近,找到:

```python
from core import APIClient, ConfigError, get_token_plan, load_config, validate_plan  # noqa: E402  (used in LoadTester type hints)
```

替换为:

```python
from core import ConfigError, get_token_plan, load_config, make_client, validate_plan  # noqa: E402
```

(去 `APIClient`,加 `make_client`。)

- [ ] **Step 2: 修改 `main()` 里构造 client 的代码**

在 `token_plan_test.py` 中,找到 `main()` 函数里这一段:

```python
    # Build clients
    api_client = APIClient(
        base_url=plan["base_url"],
        auth_token=plan["auth_token"],
        model=plan["model"],
    )
```

替换为:

```python
    # Build client
    api_client = make_client(plan)
```

- [ ] **Step 3: 手动验证 — `--help` 工作**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
python token_plan_test.py --help
```

期望:打印 usage + 列出 5 个参数(`--inputs` / `--plan` / `--max` / `--max-tokens` / `--config`),**无 `APIClient` 相关报错**。

- [ ] **Step 4: 手动验证 — 缺 `--plan` 退出码 2**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
python token_plan_test.py --inputs /tmp/nope 2>&1; echo "exit=$?"
```

期望:argparse 报 `the following arguments are required: --plan`,退出码 2。

- [ ] **Step 5: 跑全测试,确认 `token_plan_test.py` 没破坏现有测试**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
python -m pytest tests/ -v
```

期望:全部 39 个测试通过(`test_cli_smoke.py` 因为 tokenplan.toml 还在用 `auth_token` / 没 `type`,会失败 —— 这是预期的,在 Task 10 修)。

如果 `test_cli_smoke.py` 失败,这是预期的。其它测试都应通过。

- [ ] **Step 6: 提交**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
git add token_plan_test.py
git commit -m "refactor: token_plan_test.py main() 改用 make_client(plan)"
```

---

## Task 8: `gen_inputs.py` — `main()` 改用 `make_client`

**Files:**
- Modify: `gen_inputs.py`

- [ ] **Step 1: 修改 `from core import ...` 行**

在 `gen_inputs.py` 第 10 行:

```python
from core import APIClient, ConfigError, get_token_plan, load_config, validate_plan
```

替换为:

```python
from core import ConfigError, get_token_plan, load_config, make_client, validate_plan
```

- [ ] **Step 2: 修改 `main()` 里构造 client 的代码**

在 `gen_inputs.py` 中,找到 `main()` 函数里这一段:

```python
    api_client = APIClient(
        base_url=plan["base_url"],
        auth_token=plan["auth_token"],
        model=plan["model"],
    )
    prompt_gen = PromptGenerator()
```

替换为:

```python
    api_client = make_client(plan)
    prompt_gen = PromptGenerator()
```

- [ ] **Step 3: 手动验证 — `--help` 工作**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
python gen_inputs.py --help
```

期望:打印 usage + 列出 5 个参数(`--out` / `--count` / `--tokens` / `--overwrite` / `--config`),**无 `APIClient` 相关报错**。

- [ ] **Step 4: 手动验证 — 配置错时退出码 1**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
python gen_inputs.py --out /tmp/test_smoke --config /tmp/nope.toml 2>&1; echo "exit=$?"
```

期望:打印 `Error: Config file not found: /tmp/nope.toml`,退出码 1。

- [ ] **Step 5: 跑全测试,确认 `gen_inputs.py` 没破坏现有测试**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
python -m pytest tests/ -v
```

期望:全部 39 个测试通过(同样 `test_cli_smoke.py` 因为旧 toml 字段,预期失败)。

- [ ] **Step 6: 提交**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
git add gen_inputs.py
git commit -m "refactor: gen_inputs.py main() 改用 make_client(plan)"
```

---

## Task 9: 重写 `tokenplan.toml.example`

**Files:**
- Modify: `tokenplan.toml.example`

- [ ] **Step 1: 写入新的 `tokenplan.toml.example` 内容**

读取现有 `tokenplan.toml.example`(当前内容为 `auth_token` + 一个 example plan),用以下内容**完全替换**:

```toml
# Token Plan 配置示例
# 1. 复制为 tokenplan.toml: cp tokenplan.toml.example tokenplan.toml
# 2. 替换 api_key 为真实值(tokenplan.toml 已在 .gitignore 中)
# 3. type 字段必填,合法值: anthropic-messages | openai-completions

# === Anthropic 协议(Anthropic Messages API)===
# 适用于:Anthropic 官方 / MiniMax Anthropic 兼容端点 / 其他 Anthropic 兼容服务
[token_plans.minimax_anthropic]
type = "anthropic-messages"
api_key = "your_api_key_here"
base_url = "https://api.minimaxi.com/anthropic"
model = "MiniMax-M2.7"

# === OpenAI 协议(OpenAI Chat Completions API)===
# 适用于:OpenAI 官方 / MiniMax OpenAI 兼容端点 / 其他 OpenAI 兼容服务
# 注:此处 "openai-completions" 指 /v1/chat/completions,非 legacy /v1/completions
[token_plans.openai_example]
type = "openai-completions"
api_key = "your_api_key_here"
base_url = "https://api.minimaxi.com/v1"
model = "MiniMax-M2.7"

# gen_inputs.py 默认用哪个 token plan
[pregen]
plan = "minimax_anthropic"
```

- [ ] **Step 2: 用 Python 验证新 toml 可被 `load_config` + `validate_plan` 处理**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
python -c "
from core import load_config, get_token_plan, validate_plan
cfg = load_config('tokenplan.toml.example')
for name in ('minimax_anthropic', 'openai_example'):
    p = get_token_plan(cfg, name)
    validate_plan(name, p)
    print(f'OK: {name} type={p[\"type\"]}')
"
```

期望输出:
```
OK: minimax_anthropic type=anthropic-messages
OK: openai_example type=openai-completions
```

- [ ] **Step 3: 提交**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
git add tokenplan.toml.example
git commit -m "docs: tokenplan.toml.example 重写 — auth_token 改 api_key + 加 type 字段 + 加 openai 示例"
```

---

## Task 10: `tests/test_cli_smoke.py` — fixture 字段调整

**Files:**
- Modify: `tests/test_cli_smoke.py`

- [ ] **Step 1: 修改 `_write_minimal_config` helper**

在 `tests/test_cli_smoke.py` 中,找到 `_write_minimal_config` 函数:

```python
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
```

替换为:

```python
def _write_minimal_config(path: Path) -> None:
    """Write a tokenplan.toml with one example plan."""
    path.write_text(
        '[token_plans.example]\n'
        'type = "anthropic-messages"\n'
        'api_key = "smoke-test-token-not-real"\n'
        'base_url = "https://api.minimaxi.com/anthropic"\n'
        'model = "MiniMax-M2.7"\n'
        '\n[pregen]\n'
        'plan = "example"\n',
        encoding="utf-8",
    )
```

(改动两行:在 `auth_token` 前加 `type = "anthropic-messages"`,把 `auth_token` 改 `api_key`。)

- [ ] **Step 2: 跑 smoke test,确认通过**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
python -m pytest tests/test_cli_smoke.py -v
```

期望:2 passed。

- [ ] **Step 3: 跑全测试**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
python -m pytest tests/ -v
```

期望:全部通过(test_core 15 + test_anthropic_messages_client 4 + test_openai_completions_client 4 + test_statistics 11 + test_prompts 3 + test_cli_smoke 2 = 39 passed)。

- [ ] **Step 4: 提交**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
git add tests/test_cli_smoke.py
git commit -m "test: smoke test fixture — auth_token 改 api_key + 加 type 字段"
```

---

## Task 11: `README.md` — 更新配置示例章节

**Files:**
- Modify: `README.md`

- [ ] **Step 1: 找到 "Token Plan 配置" 章节并替换**

在 `README.md` 中,找到第 81 行附近的 "## Token Plan 配置" 章节。当前内容是:

```markdown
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
```

替换为:

```markdown
## Token Plan 配置

`tokenplan.toml`(项目根):

```toml
# type 字段必填: anthropic-messages(Anthropic 协议) | openai-completions(OpenAI Chat Completions 协议)
# 注:"openai-completions" 指 /v1/chat/completions,非 OpenAI legacy /v1/completions

[token_plans.minimax_anthropic]
type = "anthropic-messages"
api_key = "sk-..."
base_url = "https://api.minimaxi.com/anthropic"
model = "MiniMax-M2.7"

[token_plans.minimax_openai]
type = "openai-completions"
api_key = "sk-..."
base_url = "https://api.minimaxi.com/v1"
model = "MiniMax-M2.7"

[pregen]
plan = "minimax_anthropic"
```

**必填字段:**
- `type` — 端点协议(`anthropic-messages` / `openai-completions`)
- `api_key` — 平台 API key
- `base_url` — API 端点 base URL
- `model` — 模型名

多 plan 设计便于:
- 测试不同账号(每个账号一个 plan)
- 测试不同模型(同 token、不同 model)
- 测试不同端点协议(同账号,anthropic vs openai)
- 切换 base URL(私有部署 vs 官方)

`gen_inputs.py` 用 `[pregen].plan` 指定的 plan,`token_plan_test.py` 用 `--plan` 指定的 plan。两者互不干扰。
```

- [ ] **Step 2: 目视检查 `README.md` 渲染**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
# 简单验证:确认 markdown 表格/代码块没有未闭合
grep -c '^```' README.md
```

期望:输出为偶数(代码块成对出现)。

- [ ] **Step 3: 提交**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
git add README.md
git commit -m "docs: README — token plan 配置示例改写 + type 字段说明 + openai-completions 消歧"
```

---

## Task 12: `design-context.md` — 更新上下文

**Files:**
- Modify: `design-context.md`

- [ ] **Step 1: 在设计要素表加一行 "支持的端点类型"**

在 `design-context.md` 第 12-27 行的设计要素表中,任选一行末尾加新行(为保持表格有序,建议在"| 项目结构 |" 那行之前或之后插入):

新行内容:

```
| 支持的端点类型 | `anthropic-messages` + `openai-completions`(后者指 /v1/chat/completions) |
```

插入位置:在表头之后,任意现有条目之后(只要表格对齐用 `|` 保持对齐即可)。

- [ ] **Step 2: 提交**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
git add design-context.md
git commit -m "docs: design-context — 加 '支持的端点类型' 一行"
```

---

## Task 13: 最终验证

**Files:** 无新增/修改(纯验证)

- [ ] **Step 1: 跑全测试套件**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
python -m pytest tests/ -v
```

期望:全部 39 个测试通过(test_core 15 + test_anthropic_messages_client 4 + test_openai_completions_client 4 + test_statistics 11 + test_prompts 3 + test_cli_smoke 2 = 39 passed)。

- [ ] **Step 2: 手动 smoke — `token_plan_test.py` 错误路径**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
# 准备一个最小配置 + 空 inputs 目录
TMPDIR=$(mktemp -d)
cat > "$TMPDIR/tokenplan.toml" <<EOF
[token_plans.example]
type = "anthropic-messages"
api_key = "fake"
base_url = "https://x"
model = "y"

[pregen]
plan = "example"
EOF
mkdir "$TMPDIR/inputs"
python token_plan_test.py --inputs "$TMPDIR/inputs" --plan example --config "$TMPDIR/tokenplan.toml" 2>&1; echo "exit=$?"
```

期望:打印 `No input files found`,退出码 1。

- [ ] **Step 3: 手动 smoke — `gen_inputs.py` 错误路径**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
python gen_inputs.py --out /tmp/test_smoke --config /tmp/nope.toml 2>&1; echo "exit=$?"
```

期望:打印 `Error: Config file not found: /tmp/nope.toml`,退出码 1。

- [ ] **Step 4: 手动 smoke — `validate_plan` 错误路径(type 缺失)**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
TMPDIR=$(mktemp -d)
cat > "$TMPDIR/tokenplan.toml" <<EOF
[token_plans.broken]
api_key = "fake"
base_url = "https://x"
model = "y"

[pregen]
plan = "broken"
EOF
python token_plan_test.py --inputs /tmp/x --plan broken --config "$TMPDIR/tokenplan.toml" 2>&1; echo "exit=$?"
```

期望:打印 `Error: Token plan 'broken': 'type' is required and must be one of: anthropic-messages, openai-completions`,退出码 1。

- [ ] **Step 5: 手动 smoke — `validate_plan` 错误路径(type 非法)**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
TMPDIR=$(mktemp -d)
cat > "$TMPDIR/tokenplan.toml" <<EOF
[token_plans.broken]
type = "openai-legacy"
api_key = "fake"
base_url = "https://x"
model = "y"

[pregen]
plan = "broken"
EOF
python token_plan_test.py --inputs /tmp/x --plan broken --config "$TMPDIR/tokenplan.toml" 2>&1; echo "exit=$?"
```

期望:打印 `Error: Token plan 'broken': 'type' is required and must be one of: anthropic-messages, openai-completions`,退出码 1。

- [ ] **Step 6: 检查 git 状态**

```bash
cd "D:/Documents/Temp/202606/TokenPlan"
git status
git log --oneline -20
```

期望:
- `git status` 干净(无 uncommitted 改动;`__pycache__/` 等已在 `.gitignore` 中)
- `git log` 显示本次新提交的 commit,大致 12 个(每个 Task 1 个,Task 13 是验收步骤无 commit)

- [ ] **Step 7: 完成**

无需提交 — 这是验收步骤。如果任何 verification 失败,回到对应 Task 排查。

---

## 明确**不做**的事

- ❌ 不留 `auth_token` 兼容(避免隐式 fallback)
- ❌ 不支持 `type` 字段省略
- ❌ 不加 `BaseClient(ABC)` 抽象基类(选鸭子类型)
- ❌ 不写真实 HTTP 集成测试
- ❌ 不加 temperature / system prompt / 流式响应等
- ❌ 不支持 OpenAI legacy `/v1/completions`
- ❌ 不做自动迁移工具
- ❌ 不动 `Statistics` / `Reporter` / `LoadTester` 现有逻辑
- ❌ 不在 plan 里写 `test_import_error_exits_with_message`(那两个测试用 `mock.patch.dict(sys.modules, ...)` 比较脆,价值低于维护成本 — 通过实际 `pip install` 验证 import 错误已经够了)
