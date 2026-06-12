# Token Plan 限额测试工具 — §1 架构设计

**日期**：2026-06-12  
**阶段**：§1 架构设计  
**设计状态**：已确认

---

## 总体架构

**单文件方案**：`token_plan_test.py`

**两个独立子命令**：

```
python token_plan_test.py pregen [options]    # 生成输入文件
python token_plan_test.py run [options]       # 执行压测
```

**内部组织**：

```
token_plan_test.py
├── PromptGenerator        # 提示词库、轮换逻辑
├── InputPregen           # 预生成模块（§2）
├── APIClient             # MiniMax API 调用封装
├── LoadTester            # 压测主循环（§3）
├── Statistics            # 统计计算（§4）
├── Reporter              # 报告生成（§4）
└── main()
    ├── pregen_command()
    └── run_command()
```

## 设计原则

1. **单职责**：每个类/模块独立完成一个功能
2. **独立调用**：两个子命令可单独运行，无依赖
3. **简化**：无 ORM、无配置文件、不输出 JSONL（除非用户要求）
4. **可观测**：实时控制台进度 + 最终汇总报告

## 安全边界

仅"请求数上限"作为停止条件（`--max` 参数）。无速率限制（RPM/TPM）实现。

## API 参考

- **Base URL**：`https://api.minimaxi.com/anthropic`
- **认证**：`auth_token` 参数（非 `api_key`）
- **响应**：`usage.input_tokens` / `usage.output_tokens` 为真实计数
- **限速错误**：`429` 状态码，需重点处理
- **异常类型**：`anthropic.APIStatusError`，含 `status_code` 字段

