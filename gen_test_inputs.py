#!/usr/bin/env python3
"""
Token Plan Test Input Generator — 为用量测试生成带唯一 prefix 的输入文件。

流程:
1. 调用 LLM 生成一个约 100k tokens 的基础长文本(base text)
2. 基于基础文本,为每个文件添加唯一 prefix,生成指定数量的变体

Usage:
    # 生成基础文本 + 1000 个变体(带 prefix)
    python gen_test_inputs.py gen --out ./inputs --count 1000

    # 指定基础文本大小(默认 ~100k tokens 对应约 400k 字符)
    python gen_test_inputs.py gen --out ./inputs --count 1000 --base-size 400000

    # 已有基础文本,只生成变体
    python gen_test_inputs.py gen --out ./inputs --count 1000 --base-file ./base.txt
"""
from __future__ import annotations

import argparse
import hashlib
import random
import shutil
import sys
import time
from pathlib import Path

from core import ConfigError, get_token_plan, load_config, make_client, validate_plan


BASE_PROMPT = """请生成一个超长、高度详细的技术文档。

要求:
1. 内容必须足够长,目标是大约 {target_chars} 个字符
2. 内容应该是中文技术文章,包含大量细节、示例、代码片段和分析
3. 结构清晰,包含多个章节和子章节
4. 避免使用列表和编号,尽量使用连续的自然语言段落
5. 内容可以是:系统架构设计、数据库原理、网络协议分析、机器学习算法详解等
6. 每个段落都要有足够的内容,不要简短带过
7. 在代码示例之间要准备充分的文字解释

请务必生成一个非常长的文档,内容越丰富越好。"""


def _gen_base_text(api_client, target_chars: int = 400000) -> str:
    """调用 LLM 生成基础长文本。"""
    prompt = BASE_PROMPT.format(target_chars=target_chars)

    print(f"正在生成基础文本(目标约 {target_chars} 字符)...")

    # max_tokens 需要根据目标字符数估算(每个 token 约 4 个字符,中文字符更少)
    # 这里给多一点余量
    estimated_tokens = target_chars // 2  # 中文字符密度高,保守估计
    max_tokens = min(estimated_tokens, 8192)  # 限制最大输出(很多 API 限制)

    result = api_client.call(prompt, max_tokens=max_tokens)

    if result["status_code"] != 200:
        error_msg = result.get("error_message", "Unknown error")
        print(f"错误:生成基础文本失败 - {result['status_code']} - {error_msg}")
        sys.exit(1)

    text = result["content"]
    print(f"  生成完成: {len(text)} 字符 (约 {len(text) // 4} tokens)")

    # 如果不够长,继续追加生成
    while len(text) < target_chars * 0.8 and max_tokens > 1024:
        more_prompt = f"请继续生成更多内容,当前已生成 {len(text)} 字符,目标是 {target_chars}。请保持同样的风格和主题,继续撰写后续章节。"
        result = api_client.call(more_prompt, max_tokens=max_tokens // 2)
        if result["status_code"] == 200:
            text += "\n\n" + result["content"]
            print(f"  追加生成: {len(text)} 字符")
        else:
            print(f"  警告:追加生成失败,使用当前长度: {len(text)} 字符")
            break

    return text


# 有意义的前缀词库
_PREFIX_SUBJECTS = [
    # 公司/组织
    "阿里巴巴", "腾讯", "字节跳动", "美团", "滴滴", "拼多多", "京东", "百度",
    "华为", "小米", "蔚来", "理想", "小鹏", "宁德时代", "比亚迪", "大疆",
    "Google", "Microsoft", "Apple", "Amazon", "Meta", "Netflix", "Tesla",
    "Stripe", "Shopify", "Uber", "Airbnb", "Spotify", "Slack",
    # 产品/项目
    "支付系统", "订单服务", "用户中心", "消息队列", "推荐引擎", "搜索引擎",
    "数据分析平台", "风控系统", "监控系统", "日志平台", "配置中心", "网关服务",
    "Kubernetes", "Docker", "Redis", "MongoDB", "PostgreSQL", "Elasticsearch",
    # 技术领域
    "微服务架构", "云原生", "容器化", "服务网格", "无服务器计算", "边缘计算",
    "机器学习平台", "深度学习框架", "图数据库", "流式计算", "实时分析",
    # 城市/地点
    "北京", "上海", "深圳", "杭州", "广州", "成都", "武汉", "西安",
    "新加坡", "东京", "首尔", "班加罗尔", "旧金山", "纽约", "伦敦", "柏林",
    # 场景/概念
    "双十一", "618", "春节活动", "年度大促", "会员日", "新品发布",
    "数据迁移", "系统升级", "容灾演练", "性能优化", "安全审计",
]

_PREFIX_VERBS = [
    "重构", "升级", "迁移", "部署", "发布", "压测", "演练", "审查",
    "优化", "扩容", "裁剪", "整合", "拆分", "合并", "替换", "评估",
    "灰度", "回滚", "切流", "降级", "熔断", "限流", "预热", "缓存",
    "分析", "预测", "训练", "调优", "测试", "验证", "监控", "告警",
]

_PREFIX_NOUNS = [
    "方案", "计划", "项目", "任务", "需求", "工单", "迭代", "版本",
    "策略", "规则", "配置", "模板", "脚本", "工具", "平台", "系统",
    "报告", "文档", "手册", "指南", "规范", "标准", "流程", "清单",
]

_PREFIX_ADJECTIVES = [
    "高性能", "高可用", "分布式", "弹性", "智能", "实时", "安全", "稳定",
    "云端", "混合", "多云", "容器化", "自动化", "可视化", "模块", "统一",
    "新一代", "下一代", "第二代", "增强型", "标准版", "旗舰版", "专业版",
]


def _make_prefix(index: int, style: str = "comment") -> str:
    """生成有意义的唯一 prefix,用于区分不同请求以避免缓存命中。

    prefix 包含语义化的中文标识,如 "双十一-支付系统-重构方案-高性能"
    """
    # 使用 index 作为 seed 来确保可重复性,同时保证唯一性
    random.seed(index * 1234567 + 42)

    # 从词库中随机选择
    subject = random.choice(_PREFIX_SUBJECTS)
    verb = random.choice(_PREFIX_VERBS)
    noun = random.choice(_PREFIX_NOUNS)
    adj = random.choice(_PREFIX_ADJECTIVES)

    # 重置随机种子(避免影响后续)
    random.seed()

    # 生成唯一标识
    unique_id = hashlib.sha256(f"{index}-{subject}-{verb}-{noun}-{adj}".encode()).hexdigest()[:8]

    if style == "comment":
        return f"<!-- [{subject}-{adj}{verb}{noun}#{unique_id}] -->\n\n"
    elif style == "meta":
        return f"[请求批次: {index:05d}] [关联服务: {subject}] [操作: {adj}{verb}{noun}] [ID: {unique_id}]\n\n"
    else:
        return f"请输入以下 [{subject}-{adj}{verb}{noun}] 的相关分析内容(批次 {index:05d}, 标识 {unique_id}):\n\n"


def generate_variants(base_text: str, output_dir: str, count: int, overwrite: bool = False) -> bool:
    """基于基础文本生成带唯一 prefix 的变体文件。"""
    output_path = Path(output_dir)

    if output_path.exists() and not overwrite:
        print(f"错误: {output_dir} 已存在。使用 --overwrite 强制覆盖。")
        return False

    if output_path.exists():
        shutil.rmtree(output_path)
    output_path.mkdir(parents=True, exist_ok=True)

    print(f"\n开始生成 {count} 个变体文件...")

    for i in range(1, count + 1):
        prefix = _make_prefix(i)
        content = prefix + base_text

        filename = f"input_{i:05d}.txt"
        filepath = output_path / filename
        filepath.write_text(content, encoding="utf-8")

        # 简短报告
        if i <= 5 or i == count or i % 100 == 0:
            print(f"  [{i}/{count}] {filename} ({len(content)} 字符)")

    print(f"\n完成! 共生成 {count} 个文件")
    print(f"  输出目录: {output_dir}")
    print(f"  每个文件大小: ~{len(content)//4} tokens")
    return True


def main():
    parser = argparse.ArgumentParser(description="Token Plan Test Input Generator")
    subparsers = parser.add_subparsers(dest="command", help="可用命令")

    # gen 子命令 — 完整的生成流程
    gen_parser = subparsers.add_parser("gen", help="生成基础文本 + 变体文件")
    gen_parser.add_argument("--out", required=True, help="输出目录")
    gen_parser.add_argument("--count", type=int, default=1000, help="变体数量(默认 1000)")
    gen_parser.add_argument("--base-file", help="已有的基础文本文件(不调用 API)")
    gen_parser.add_argument("--base-size", type=int, default=400000, help="基础文本目标字符数(默认 400000 ≈ 100k tokens)")
    gen_parser.add_argument("--overwrite", action="store_true", help="覆盖已有输出目录")
    gen_parser.add_argument(
        "--config",
        default="tokenplan.toml",
        help="Path to tokenplan.toml (default: ./tokenplan.toml)",
    )
    # pregen 相关
    gen_parser.add_argument("--plan", default="minimax_anthropic", help="使用的 token plan 名称")

    # 独立的 gen-base 命令
    base_parser = subparsers.add_parser("gen-base", help="仅生成基础文本")
    base_parser.add_argument("--out", required=True, help="基础文本输出文件路径")
    base_parser.add_argument("--base-size", type=int, default=400000, help="目标字符数")
    base_parser.add_argument("--config", default="tokenplan.toml", help="配置路径")
    base_parser.add_argument("--plan", default="minimax_anthropic", help="使用的 token plan 名称")

    # 独立的 gen-variants 命令
    var_parser = subparsers.add_parser("gen-variants", help="基于已有基础文本生成变体")
    var_parser.add_argument("--base", required=True, help="基础文本文件路径")
    var_parser.add_argument("--out", required=True, help="输出目录")
    var_parser.add_argument("--count", type=int, default=1000, help="变体数量")
    var_parser.add_argument("--overwrite", action="store_true", help="覆盖已有输出目录")

    args = parser.parse_args()

    if args.command == "gen":
        # 获取基础文本
        if args.base_file:
            base_path = Path(args.base_file)
            if not base_path.exists():
                print(f"错误: 基础文件不存在: {args.base_file}")
                sys.exit(1)
            base_text = base_path.read_text(encoding="utf-8")
            print(f"已加载基础文本: {len(base_text)} 字符")
        else:
            # 需要通过 API 生成
            config = load_config(args.config)
            plan = get_token_plan(config, args.plan)
            if plan is None:
                available = sorted((config.get("token_plans") or {}).keys())
                print(f"错误: token plan '{args.plan}' 未找到。可用: {available if available else '(none)'}")
                sys.exit(1)
            try:
                validate_plan(args.plan, plan)
            except ConfigError as e:
                print(f"错误: {e}")
                sys.exit(1)

            api_client = make_client(plan)
            base_text = _gen_base_text(api_client, target_chars=args.base_size)

        # 生成变体
        ok = generate_variants(base_text, args.out, args.count, args.overwrite)
        if not ok:
            sys.exit(1)

    elif args.command == "gen-base":
        config = load_config(args.config)
        plan = get_token_plan(config, args.plan)
        if plan is None:
            available = sorted((config.get("token_plans") or {}).keys())
            print(f"错误: token plan '{args.plan}' 未找到。可用: {available if available else '(none)'}")
            sys.exit(1)
        try:
            validate_plan(args.plan, plan)
        except ConfigError as e:
            print(f"错误: {e}")
            sys.exit(1)

        api_client = make_client(plan)
        text = _gen_base_text(api_client, target_chars=args.base_size)

        out_path = Path(args.out)
        out_path.write_text(text, encoding="utf-8")
        print(f"\n基础文本已保存到: {args.out}")
        print(f"  大小: {len(text)} 字符 (约 {len(text) // 4} tokens)")

    elif args.command == "gen-variants":
        base_path = Path(args.base)
        if not base_path.exists():
            print(f"错误: 基础文件不存在: {args.base}")
            sys.exit(1)

        base_text = base_path.read_text(encoding="utf-8")
        print(f"已加载基础文本: {len(base_text)} 字符")

        ok = generate_variants(base_text, args.out, args.count, args.overwrite)
        if not ok:
            sys.exit(1)

    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
