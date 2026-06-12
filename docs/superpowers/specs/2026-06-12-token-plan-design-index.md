# Token Plan 限额测试工具 — 设计文档索引

**项目**：Token Plan 限额测试工具  
**日期**：2026-06-12  
**版本**：1.0

通过持续调用 MiniMax LLM API，触发周期配额限制，统计 API 调用次数和 token 消耗。

---

## 设计文档列表

| 章节 | 文档 | 描述 |
|------|------|------|
| §1 | [架构设计](./2026-06-12-token-plan-section1-architecture.md) | 总体架构、子命令划分、内部模块组织 |
| §2 | [预生成模块](./2026-06-12-token-plan-pregen-section2-design.md) | 输入文本生成、LLM 轮换策略、token 估算 |
| §3 | [压测运行模块](./2026-06-12-token-plan-section3-loadtest.md) | 主循环结构、API 调用封装、输入轮换、实时输出 |
| §4 | [统计与报告模块](./2026-06-12-token-plan-section4-reporting.md) | 统计指标收集、聚合计算、汇总报告格式 |
| §5 | [错误处理与重试](./2026-06-12-token-plan-section5-errorhandling.md) | 错误分类、捕获机制、持续运行策略 |
| §6 | [测试策略](./2026-06-12-token-plan-section6-testing.md) | 单元测试、集成测试、手动验证清单 |

---

**设计状态**：§1-§6 已完成，待用户审阅  
**下一步**：实现计划

