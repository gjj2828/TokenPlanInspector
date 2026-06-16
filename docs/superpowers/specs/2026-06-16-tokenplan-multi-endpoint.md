# Token Plan 多端点协议支持设计

**项目**:Token Plan 限额测试工具
**日期**:2026-06-16
**版本**:3.0(基于 v1.0 落地 + v2.0 最小修复)
**范围**:在 `tokenplan.toml` 配置层引入端点类型字段,核心代码拆出两个独立 client 类支持 Anthropic Messages 与 OpenAI Chat Completions 两种协议

---

## 1. 背景

Token Plan 工具(`token_plan_test.py` + `gen_inputs.py`)目前**只支持 Anthropic Messages 协议**:`APIClient` 内部硬编码 `from anthropic import Anthropic` + `client.messages.create(...)`。所有 token plan 配置只能写 anthropic 兼容端点。

现实需求是:除了 Anthropic 协议(Anthropic 官方 / MiniMax anthropic 兼容端点),还要能测 **OpenAI Chat Completions 协议**(OpenAI 官方 / MiniMax openai 兼容端点 / 其他 OpenAI 兼容服务)。两者在调用形态、异常类型、token 字段命名上有差异,需要从配置层到代码层一并打通。

## 2. 目标

让一份 `tokenplan.toml` 同时承载两种端点类型的 token plan,用户在写 plan 时通过 `type` 字段声明协议,工具按 type 选对应 SDK 调用。

## 3. 范围

**做:**
- 引入 `type` 字段(`anthropic-messages` / `openai-completions`)
- 字段名 `auth_token` 统一改为 `api_key`
- `core.py` 拆出两个独立 client 类 + `make_client()` 工厂
- 加 `openai` SDK 依赖
- 扩展 `validate_plan` 校验 `type` 字段
- 加两个 client 的单元测试
- 现有 `LoadTester` / `Reporter` / `Statistics` / `InputPregen` / `PromptGenerator` **零改动**

**不做(明确):**
- 不留 `auth_token` 字段兼容
- 不支持 `type` 字段省略(避免隐式默认)
- 不引入抽象基类(鸭子类型,不加 `abc.ABC`)
- 不做 OpenAI legacy `/v1/completions` 支持
- 不写真实 HTTP 集成测试
- 不做自动迁移工具

## 4. 核心架构

```
                      tokenplan.toml
                            │
                            ▼
                  ┌─────────────────────┐
                  │ load_config         │  (core.py 现有)
                  └──────────┬──────────┘
                             │
                             ▼
                  ┌─────────────────────┐
                  │ get_token_plan      │  (core.py 现有)
                  │ validate_plan       │  (core.py 扩展,加 type 校验)
                  └──────────┬──────────┘
                             │ dict {type, api_key, base_url, model}
                             ▼
                  ┌─────────────────────┐
                  │ make_client(plan)   │  ★ 新增:工厂函数
                  └──────────┬──────────┘
                             │ 返回某个 client 对象(只保证有 .call() 方法)
                ┌────────────┴────────────┐
                ▼                         ▼
   ┌──────────────────────┐  ┌──────────────────────────┐
   │AnthropicMessages     │  │OpenAICompletions         │
   │Client                │  │Client                    │
   │  (独立类,无继承)    │  │  (独立类,无继承)        │
   │                      │  │                          │
   │  call() → dict       │  │  call() → 同构 dict      │
   └──────────────────────┘  └──────────────────────────┘
                             │
                             ▼
        ┌────────────────────────────────────────┐
        │ LoadTester / InputPregen (零改动)      │
        │ 只调用 client.call(prompt, max_tokens) │
        │ — 鸭子类型,不查 client 的具体类       │
        └────────────────────────────────────────┘
```

**关键不变量:** `LoadTester` 收到的 `api_client` 任何带 `.call(prompt, max_tokens) -> dict` 方法的对象都能传进来 —— 鸭子类型,不查具体类。

## 5. 模块改动范围

| 文件 | 改动 |
|---|---|
| `core.py` | **大改** — 新增 `AnthropicMessagesClient` + `OpenAICompletionsClient` + `make_client()` + `SUPPORTED_PLAN_TYPES`;删除现有 `APIClient` 类;`validate_plan` 扩展校验 `type` 字段 |
| `tokenplan.toml.example` | 改 — `auth_token` → `api_key`;现有 `[token_plans.example]` 加 `type = "anthropic-messages"`;新增 `[token_plans.openai_example]` 段 |
| `token_plan_test.py` | 小改 — `main()` 里 `APIClient(...)` → `make_client(plan)` |
| `gen_inputs.py` | 小改 — 同上 |
| `requirements.txt` | 加 `openai>=1.0.0` |
| `tests/test_core.py` | 扩展 — `validate_plan` 加 `type` 字段的 3 个失败路径测试 |
| `tests/test_anthropic_messages_client.py` | **新增** — 5 个 mock 测试 |
| `tests/test_openai_completions_client.py` | **新增** — 5 个 mock 测试 |
| `tests/test_cli_smoke.py` | 小改 — fixture 里的 `auth_token` → `api_key`,加 `type` 字段 |
| `tests/test_statistics.py` / `tests/test_prompts.py` | 零改 |
| `README.md` | 改 — 配置示例补两种 plan 类型 + `type` 字段说明 + 消歧注释 |
| `design-context.md` | 改 — 设计要素表加"支持的端点类型"一行 |

## 6. 配置文件

### 6.1 `tokenplan.toml.example`(提交进 git 的模板)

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

### 6.2 `validate_plan` 校验规则

| 字段 | 规则 | 缺/错时错误信息 |
|---|---|---|
| `type` | 必填,值必须在 `{"anthropic-messages", "openai-completions"}` | `Token plan '<name>': 'type' is required and must be one of: anthropic-messages, openai-completions` |
| `api_key` | 必填,非空字符串 | `Token plan '<name>' missing required fields: api_key` |
| `base_url` | 必填,非空字符串 | `Token plan '<name>' missing required fields: base_url` |
| `model` | 必填,非空字符串 | `Token plan '<name>' missing required fields: model` |
| 未配置任何 `[token_plans.*]` 段 | 报错 | `No [token_plans.*] sections found in <path>` |

### 6.3 错误信息预览

```
# 缺 type
$ python token_plan_test.py --inputs ./inputs --plan minimax
Error: Token plan 'minimax': 'type' is required and must be one of: anthropic-messages, openai-completions

# type 值非法
$ python token_plan_test.py --inputs ./inputs --plan minimax
Error: Token plan 'minimax': 'type' is required and must be one of: anthropic-messages, openai-completions

# --plan 不存在
$ python token_plan_test.py --inputs ./inputs --plan unknown
Error: token plan 'unknown' not found in tokenplan.toml.
Available plans: ['minimax_anthropic', 'openai_example']

# 文件不存在
$ python token_plan_test.py --inputs ./inputs --plan minimax --config /tmp/nope.toml
Error: Config file not found: /tmp/nope.toml
```

## 7. 核心代码

### 7.1 统一返回 dict 契约

两个 client 共守同一返回结构,LoadTester / InputPregen 不感知协议类型。

```python
# 成功
{"status_code": 200, "content": "...", "input_tokens": int, "output_tokens": int, "latency": float}
# 失败(API 错误)
{"status_code": 401|429|..., "error_message": "...", "latency": float}
# 失败(网络/未知异常)
{"status_code": 0, "error_message": "...", "latency": float}
```

### 7.2 `AnthropicMessagesClient`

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

### 7.3 `OpenAICompletionsClient`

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
                # ★ OpenAI 字段名翻译:prompt_tokens → input_tokens / completion_tokens → output_tokens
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

### 7.4 `make_client(plan)` 工厂

```python
SUPPORTED_PLAN_TYPES = ("anthropic-messages", "openai-completions")


def make_client(plan: dict):
    """按 plan["type"] 构造对应 client 实例(鸭子类型,无共同基类)。

    Raises ConfigError if type is unknown.
    """
    t = plan.get("type")
    if t == "anthropic-messages":
        return AnthropicMessagesClient(plan["base_url"], plan["api_key"], plan["model"])
    if t == "openai-completions":
        return OpenAICompletionsClient(plan["base_url"], plan["api_key"], plan["model"])
    raise ConfigError(
        f"Unknown token plan type: {t!r}. "
        f"Expected one of: {', '.join(SUPPORTED_PLAN_TYPES)}"
    )
```

### 7.5 两 SDK 关键差异对照

| 维度 | Anthropic | OpenAI |
|---|---|---|
| SDK import | `from anthropic import Anthropic` | `from openai import OpenAI` |
| Client 构造 | `Anthropic(api_key, base_url)` | `OpenAI(api_key, base_url)` |
| 调用方法 | `client.messages.create(...)` | `client.chat.completions.create(...)` |
| `messages` 格式 | `[{role, content}]` | `[{role, content}]` — **完全兼容** |
| Token 字段 | `usage.input_tokens` / `output_tokens` | `usage.prompt_tokens` / `completion_tokens` |
| 内容字段 | `resp.content[0].text` | `resp.choices[0].message.content` |
| 异常类 | `anthropic.APIStatusError` | `openai.APIStatusError` |
| 缺失包提示 | `pip install anthropic` | `pip install openai` |

## 8. 调用方改动

`token_plan_test.py` 和 `gen_inputs.py` 里的 `main()` 中,`APIClient(...)` 这一行替换为 `make_client(plan)`:

```python
# Before
api_client = APIClient(
    base_url=plan["base_url"],
    auth_token=plan["auth_token"],
    model=plan["model"],
)

# After
api_client = make_client(plan)
```

`plan` 在到达这一行前已通过 `validate_plan` 校验,所有字段都齐。

## 9. 测试策略

### 9.1 测试改动清单

| 测试文件 | 本次 | 覆盖什么 |
|---|---|---|
| `tests/test_core.py` | 扩展 | `validate_plan` 现有 5 个测试保留;**新增** 3 个失败路径测试:`test_validate_plan_missing_type`、`test_validate_plan_invalid_type`、`test_validate_plan_no_token_plans_section` |
| `tests/test_anthropic_messages_client.py` | **新增** | 5 个 mock 测试(见 §9.2) |
| `tests/test_openai_completions_client.py` | **新增** | 5 个 mock 测试(见 §9.3) |
| `tests/test_cli_smoke.py` | 小改 | fixture 字段调整 |
| `tests/test_statistics.py` | 零改 | — |
| `tests/test_prompts.py` | 零改 | — |

### 9.2 `test_anthropic_messages_client.py`(5 个测试)

mock `anthropic.Anthropic` 类,所有测试不依赖网络。

| 测试 | 验证什么 |
|---|---|
| `test_call_success_returns_normalized_dict` | 成功路径:200 + content + input_tokens/output_tokens/latency 都对得上 |
| `test_call_api_status_error_returns_error_dict` | `anthropic.APIStatusError` → `{status_code: 429, error_message: ..., latency}` |
| `test_call_network_error_returns_status_zero` | 任何 `Exception` → `{status_code: 0, error_message: ..., latency}` |
| `test_call_empty_content_doesnt_crash` | `resp.content = []` 边缘情况,不抛 IndexError |
| `test_import_error_exits_with_message` | mock `import anthropic` 失败 → sys.exit(1) + 打印安装提示 |

### 9.3 `test_openai_completions_client.py`(5 个测试,与 §9.2 平行)

| 测试 | 验证什么 |
|---|---|
| `test_call_success_translates_token_field_names` | **关键** — mock 返回 `prompt_tokens=100, completion_tokens=50` → 输出 dict 是 `input_tokens=100, output_tokens=50` |
| `test_call_success_extracts_message_content` | `resp.choices[0].message.content` → dict["content"] |
| `test_call_api_status_error_returns_error_dict` | `openai.APIStatusError` → 同结构 |
| `test_call_network_error_returns_status_zero` | 通用 Exception → status 0 |
| `test_import_error_exits_with_message` | `import openai` 失败 → sys.exit(1) |

### 9.4 不写的测试(明确)

- ❌ 不发真实 HTTP 请求 —— 所有 client 测试用 `unittest.mock` 替换 SDK
- ❌ 不写跨协议对比测试
- ❌ 不为 `make_client` 写单独测试 —— `validate_plan` 和两个 client 测试已覆盖所有分支
- ❌ 不扩展 smoke test 加 openai 端点 —— anthropic 路径已覆盖 CLI 端到端

### 9.5 测试-设计点对应关系

| 设计点 | 覆盖测试 |
|---|---|
| toml 解析 + 文件缺失 | `test_core.py` 现有 |
| type 必填 / 非法 | `test_core.py` 扩展(新 3 个) |
| api_key / base_url / model 必填 | `test_core.py` 现有 |
| `make_client` 按 type 选对 client | `test_core.py` 扩展 + 两个 client 测试 |
| Anthropic 成功 / 失败 / 网络 | `test_anthropic_messages_client.py` 5 个 |
| OpenAI 成功 / 失败 / 网络 | `test_openai_completions_client.py` 5 个 |
| OpenAI token 字段翻译 | `test_openai_completions_client.py::test_call_success_translates_token_field_names` |
| 缺 SDK 包 | 两个 client 测试各 1 个 |
| CLI 端到端 | `test_cli_smoke.py`(小改) |

## 10. 迁移路径

### 10.1 现有 `tokenplan.toml` 用户操作

```diff
- [token_plans.example]
- auth_token = "sk-..."
+ [token_plans.example]
+ type = "anthropic-messages"      # ← 新增,必填
+ api_key = "sk-..."                # ← auth_token 改名
  base_url = "https://api.minimaxi.com/anthropic"
  model = "MiniMax-M2.7"
```

具体步骤:

```bash
# 1. 备份现有 tokenplan.toml(里面有真实凭据)
cp tokenplan.toml tokenplan.toml.v1.backup

# 2. 在原文件基础上加 type 行 + 改 auth_token → api_key
#    手动修改,不可自动迁移
```

**不写自动迁移脚本** —— 一旦支持自动迁移,代码里就要加"如果没 type 就猜 anthropic"的兜底,跟项目"避免隐式默认"原则冲突。

### 10.2 实施顺序

1. `requirements.txt` — 加 `openai>=1.0.0`
2. `core.py` — 删除旧 `APIClient`,新增两个 client 类 + `make_client` + `SUPPORTED_PLAN_TYPES`;`validate_plan` 加 `type` 校验
3. `tests/test_core.py` — 扩展 `validate_plan` 三个新失败路径测试
4. `tests/test_anthropic_messages_client.py` — 新增(TDD:先写测试,看到失败,再实现类)
5. `tests/test_openai_completions_client.py` — 新增(同上)
6. `token_plan_test.py` — `main()` 里 `APIClient(...)` → `make_client(plan)`
7. `gen_inputs.py` — 同上
8. `tokenplan.toml.example` — 重写(两个示例 plan 段,`api_key` 字段名,加 `type`)
9. `tests/test_cli_smoke.py` — fixture 字段调整
10. `README.md` — 配置示例章节改写,加 `type` 字段说明 + `openai-completions` 消歧
11. `design-context.md` — 设计要素表加一行"支持的端点类型"
12. 跑全测试 + smoke test,确认干净

## 11. 决策记录

| 决定 | 理由 |
|---|---|
| 拆 `APIClient` 为两个独立类 + 工厂 | 项目原则 "design for isolation and clarity";每个类只懂一个 SDK,异常/字段映射各自封闭;测试隔离;加第三种端点不污染旧类 |
| 选鸭子类型(无 ABC)而非 `BaseClient(ABC)` | 内部小项目,两个具体类是自己写不会"忘实现";`core.py` 全是简单函数 + 普通类,无继承层级;ABC 多一层 import + 装饰器但功能等价 |
| `auth_token` 硬切到 `api_key`,不留兼容 | 项目原则"避免隐式默认";字段共存会变成隐式 fallback,字段意义不清 |
| `type` 必填,不接受省略 | 同上 — 跟 `--plan` 必填、无默认值的调性一致 |
| type 值用 `openai-completions` 而非 `openai-chat` | 用户原话 + 项目内命名习惯;spec 配一行消歧注释避免后人误判为 legacy `/v1/completions` |
| 不做自动迁移工具 | 同"避免隐式默认"理由;手动改 1 次永久受益 |
| `make_client` 跟 `validate_plan` 共享 `SUPPORTED_PLAN_TYPES` | 两边白名单不会漂移 |
| OpenAI 端点 token 字段翻译(`prompt_tokens` → `input_tokens`) | 守住"两个 client 返回 dict 字段名一致"的契约,LoadTester 零感知 |
| 两个 client 不写集成测试 | 项目惯例 + 测试速度;mock 已覆盖所有分支 |

## 12. 风险与注意事项

1. **OpenAI SDK 1.x API 假设**:`openai>=1.0.0` 是当前主流版本,API 跟 `client.chat.completions.create()` 一致。如果未来 2.x 出现破坏性 API 变更,client 内部要随之调整。
2. **依赖体积**:`openai` SDK 体积比 `anthropic` 大,引入会让 `pip install` 变重一些。考虑到两个 SDK 都用是必要代价,接受。
3. **MiniMax 的 OpenAI 兼容端点 URL**:`tokenplan.toml.example` 里填的是 `https://api.minimaxi.com/v1`,这是常见 OpenAI 兼容端点形式;**实际可用 URL 需以 MiniMax 平台文档为准**,`api_key` 同样需要从平台获取。用户用 `.example` 复制后必须按实际改 URL 和 api_key。
4. **真实 token 不在 git 里**:`.gitignore` 已有 `tokenplan.toml` 规则,新文档示例里的 `your_api_key_here` 是占位符。
5. **既有 `LoadTester` 不变**:`api_client` 参数类型在主程序里没有注解,改成 `make_client(plan)` 后类型更不固定但仍可工作;如果想加强类型提示,后续可单独考虑加 `Protocol` 类(非 ABC 风格)。
6. **用户忘改老 toml 时的失败体验**:若用户升级后没把 `auth_token` 改名 `api_key`,工具会按 `validate_plan` 规则报 `Token plan '<name>' missing required fields: api_key` —— 不会静默回退到 `auth_token`,也不会按"无 type 默认 anthropic"跑出意外结果。失败信息明确指向改字段名,迁移成本可控。

---

**设计状态**:已通过用户评审,等待实现
**下一步**:实现计划 → 用户评审计划 → 实施
