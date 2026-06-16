#!/usr/bin/env python3
"""
生成长文本基础文件，用于 Token Plan 用量测试。
不调用任何外部 API，纯本地生成。
"""
from __future__ import annotations

import argparse
import random
import sys
from pathlib import Path


# 丰富的中文技术内容段落库
PARAGRAPHS = [
    # 系统架构
    "在现代的分布式系统架构设计中，高可用性与可扩展性是两大核心目标。为了实现这两个目标，工程师们通常会采用微服务架构，将原本庞大的单体应用拆分为多个独立部署、独立扩展的小型服务。每个微服务都围绕特定的业务能力构建，拥有自己独立的数据库和API接口。这种架构模式虽然增加了系统的复杂度，但通过引入服务网格（Service Mesh）和容器化编排平台（如Kubernetes），可以有效地管理服务间的通信、负载均衡和故障恢复。",

    "微服务架构的实践不仅需要强大的技术支撑，还需要组织文化的配合。康威定律指出，系统的架构会倾向于反映组织的沟通结构。因此，在采用微服务架构时，企业通常需要调整团队结构，形成跨职能的小型团队，每个团队对特定的服务负责到底。这种组织结构的变化，配合技术架构的演进，才能真正发挥微服务的优势。",

    "服务网格作为微服务架构中的关键组件，通过在服务间通信层引入一个轻量级的网络代理（sidecar），实现了对服务间流量的透明管理。Istio是目前最流行的服务网格实现之一，它提供了流量管理、安全认证、可观测性等一整套功能。通过Istio，开发者可以在不修改应用代码的情况下，实现蓝绿部署、金丝雀发布、流量镜像等高级流量管理策略。",

    # 数据库
    "数据库系统的选型是系统架构设计中的关键决策之一。关系型数据库（如MySQL、PostgreSQL）以其成熟的事务处理能力和丰富的查询功能，在数据一致性要求高的场景中占据主导地位。而在大数据量、高并发的场景下，NoSQL数据库（如MongoDB、Cassandra、Redis）则展现出其独特的优势。近年来，NewSQL数据库（如TiDB、CockroachDB）试图在保持SQL接口的同时，提供类似NoSQL的横向扩展能力，成为一种新的技术选择。",

    "数据库索引的设计对查询性能有着决定性的影响。B+树索引是关系型数据库中最常用的索引结构，它通过多叉树的结构，实现了对磁盘I/O的优化。在复合索引的使用中，最左前缀原则是一个重要的概念：只有当查询条件使用了复合索引的最左列时，索引才能被有效利用。此外，覆盖索引（Covering Index）可以进一步提升查询性能，当查询所需的所有列都在索引中时，数据库可以直接从索引中获取数据，避免了回表操作。",

    "分布式事务是微服务架构中一个复杂而重要的问题。在单体应用中，ACID事务由数据库天然保证，但在分布式环境下，数据可能分散在多个服务的数据库中，跨服务的事务一致性成为了一个挑战。业界通常采用两阶段提交（2PC）、三阶段提交（3PC）或基于消息的最终一致性方案（如Saga模式）来解决这个问题。每种方案都有其适用场景和权衡，需要根据业务特性进行选择。",

    # 网络
    "计算机网络协议的设计遵循分层原则，OSI七层模型和TCP/IP四层模型是两种主要的参考架构。在应用层，HTTP/1.1的持久连接和管道化技术减少了连接建立的开销；HTTP/2引入了多路复用、头部压缩和服务器推送等特性，显著提升了Web性能；而最新的HTTP/3基于QUIC协议，通过将TCP功能集成到用户空间的UDP之上，解决了TCP队头阻塞和连接迁移等问题。",

    "TCP协议是互联网最核心的传输协议之一。它通过三次握手建立连接，通过四次挥手断开连接，通过滑动窗口机制和拥塞控制算法保证数据的可靠传输。TCP的拥塞控制经历了从Tahoe、Reno到CUBIC、BBR等多个版本的演进，每个版本都在不同程度上优化了网络的利用率和公平性。理解TCP协议的工作原理，对于网络故障排查和性能调优至关重要。",

    "网络安全是每一个系统设计者都必须重视的方面。SSL/TLS协议通过公钥加密和对称加密的结合，为网络通信提供了机密性和完整性保障。在TLS握手过程中，客户端和服务器通过协商确定加密算法、交换密钥，并验证对方身份。最新的TLS 1.3版本简化了握手流程，在提升安全性的同时也减少了连接建立的延迟。",

    # 算法
    "算法是计算机科学的核心。在排序算法中，快速排序以其平均O(n log n)的时间复杂度和原地排序的特性，成为了实际应用中最广泛使用的排序算法。快速排序的核心思想是分治法：选择一个基准元素，将数组分为小于基准和大于基准的两部分，然后递归地对这两部分进行排序。虽然快速排序在最坏情况下会退化为O(n²)，但通过随机化选择基准或采用三数取中等优化策略，可以有效避免这种情况。",

    "动态规划是一种解决优化问题的强大技术。它将问题分解为子问题，通过保存子问题的解来避免重复计算，从而将指数级的时间复杂度降低到多项式级别。经典的动态规划问题包括最长公共子序列、背包问题、最短路径等。掌握动态规划的关键在于识别最优子结构和重叠子问题这两个构成条件，并合理设计状态转移方程。",

    "图算法在网络分析、路径规划、社交网络等领域有着广泛的应用。深度优先搜索（DFS）和广度优先搜索（BFS）是最基本的图遍历算法，许多复杂的图算法都是建立在这两种遍历方式之上的。Dijkstra算法用于求解单源最短路径，适用于边权非负的图；而Floyd-Warshall算法可以求解所有顶点对之间的最短路径。对于带负权边的图，Bellman-Ford算法是更好的选择。",

    # 机器学习
    "机器学习是人工智能的一个重要分支，它使计算机能够通过数据自动改进其性能，而无需显式编程。监督学习、无监督学习和强化学习是机器学习的三大范式。在监督学习中，算法从标注数据中学习输入到输出的映射关系；无监督学习则从未标注数据中发现潜在的结构和模式；强化学习通过试错和奖励机制，使智能体在环境中学习最优策略。",

    "深度学习是近年来机器学习领域最重大的突破之一。通过构建深层神经网络，深度学习模型可以从原始数据中自动学习层次化的特征表示。卷积神经网络（CNN）在图像处理领域取得了巨大成功，通过卷积层、池化层的组合，CNN可以有效地捕捉图像中的局部特征和空间层次结构。而循环神经网络（RNN）及其变体LSTM、GRU则擅长处理序列数据，在语音识别、自然语言处理等任务中表现优异。",

    "Transformer架构的提出彻底改变了自然语言处理的格局。与RNN不同，Transformer完全基于注意力机制（Attention Mechanism），可以并行处理序列中的所有位置。自注意力机制允许模型在计算每个位置的表示时，同时考虑序列中的所有其他位置，从而捕捉长距离依赖关系。基于Transformer构建的BERT、GPT等预训练模型，通过在大量文本上的无监督预训练和有监督微调，在多个NLP任务上取得了突破性进展。",

    # 编程语言
    "编程语言的设计哲学影响着软件开发的方方面面。Python以其简洁的语法和丰富的生态系统，成为了数据科学和人工智能领域的首选语言。Python的动态类型和解释执行特性，使其开发效率极高，但在性能敏感的场景下可能不是最佳选择。通过Cython、Numba等工具，开发者可以在保持Python开发体验的同时，获得接近C语言的执行效率。",

    "Rust是一门新兴的系统编程语言，它通过所有权（Ownership）和借用检查器（Borrow Checker）在编译期就消除了数据竞争和内存安全问题，同时不需要垃圾回收器的介入。这使得Rust在系统编程、嵌入式开发、WebAssembly等场景中具有独特的优势。虽然Rust的学习曲线较为陡峭，但随着对所有权概念的深入理解，开发者可以编写出既安全又高效的代码。",

    "Go语言是Google开发的一门编程语言，它以简洁、并发和高效为设计目标。Go的协程（goroutine）和通道（channel）为并发编程提供了原生的支持，使得编写高并发的网络服务变得异常简单。Go的垃圾回收器经过多次优化，停顿时间已经达到了毫秒级别，满足了绝大多数在线服务的性能要求。在微服务架构中，Go凭借其出色的编译速度和运行性能，成为了构建高性能服务的理想选择。",

    # 云计算
    "云计算已经成为现代IT基础设施的核心。公有云（如AWS、Azure、GCP）提供了按需分配的计算资源，使企业可以摆脱对物理硬件的依赖，专注于业务创新。云原生（Cloud Native）技术的兴起，进一步推动了应用的容器化、微服务化和自动化运维。Kubernetes作为容器编排的事实标准，提供了对这个分布式系统进行自动化部署、扩展和管理的能力。",

    "DevOps文化强调开发人员与运维人员之间的协作，通过自动化工具和流程，实现软件交付的快速、可靠和可重复。持续集成（CI）和持续交付（CD）是DevOps实践的核心环节，它们通过自动化的构建、测试和部署流程，减少了手动操作的错误，缩短了从代码提交到生产部署的时间。流行的CI/CD工具包括Jenkins、GitLab CI、GitHub Actions等。",

    "容器化技术的出现彻底改变了应用的打包和部署方式。Docker通过镜像（Image）和容器（Container）的概念，将应用及其依赖打包在一起，确保了开发、测试和生产环境的一致性。与传统的虚拟机相比，容器更加轻量，启动速度更快，资源利用率更高。配合Docker Compose和Kubernetes，开发者可以方便地管理多容器应用的部署和编排。",
]


# 扩展的主题段落（用于增加内容丰富度）
TOPIC_PARAGRAPHS = {
    "api_design": [
        "RESTful API设计是现代Web开发的基石。一个设计良好的RESTful API应该遵循资源导向的原则，使用标准的HTTP方法（GET、POST、PUT、DELETE）来操作资源。API的版本管理策略包括URL路径版本（/v1/users）、请求头版本（Accept: application/vnd.api+json;version=2）和查询参数版本等，每种方案都有其优缺点。API的响应格式通常采用JSON，响应中应包含适当的状态码和错误信息，帮助客户端理解和处理问题。分页是API设计中的常见需求，偏移量分页（offset-based）和游标分页（cursor-based）是两种主要的实现方式，后者更适合数据量大且需要稳定性的场景。",

        "GraphQL作为REST的替代方案，提供了一种更灵活的数据查询方式。与REST不同，GraphQL允许客户端精确地声明所需的数据字段，避免了过度获取或数据不足的问题。GraphQL的类型系统和内省（introspection）能力，使得API文档的生成和客户端代码的自动生成为可能。然而，GraphQL也带来了新的复杂性，如查询复杂度的管理、缓存策略的调整等，需要在实际应用中仔细权衡。",
    ],

    "performance": [
        "性能优化是软件开发中永恒的话题。在代码层面，性能优化通常从算法复杂度分析开始，寻找时间或空间复杂度的瓶颈。在系统层面，性能优化需要关注数据库查询优化、缓存策略、异步处理、负载均衡等多个方面。工具如火焰图（Flame Graph）可以帮助开发者可视化应用程序的性能热点，而APM（Application Performance Monitoring）工具则可以提供全链路性能监控，快速定位性能问题。",

        "缓存是提升系统性能的最有效手段之一。缓存可以部署在多个层次：浏览器缓存（HTTP缓存头）、CDN缓存、反向代理缓存（如Varnish、Nginx）、应用缓存（如Redis、Memcached）和数据库缓存（如查询缓存、连接池）。在设计缓存策略时，需要考虑缓存的更新策略（如Cache-Aside、Write-Through、Write-Behind）、失效策略（TTL、主动失效、被动失效）和一致性保证。合理的缓存设计可以使系统的响应时间从数百毫秒降低到毫秒级别。",
    ],

    "security": [
        "Web应用安全是每个开发者都必须关注的问题。OWASP Top 10列出了当前Web应用面临的最严重的安全风险，包括注入攻击（SQL注入、命令注入、LDAP注入等）、失效的访问控制、敏感数据泄露、XML外部实体（XXE）、失效的访问控制、安全配置错误、跨站脚本（XSS）、不安全的反序列化、使用存在已知漏洞的组件、不足的日志记录和监控等。防范这些攻击需要在编码、配置和运维的各个层面采取相应的措施。",

        "认证和授权是访问控制的核心。常见的认证方式包括基于会话的认证（Session-based）、基于令牌的认证（Token-based，如JWT）、OAuth 2.0和OpenID Connect等。授权模式则包括基于角色的访问控制（RBAC）、基于属性的访问控制（ABAC）和基于策略的访问控制等。在实际应用中，通常需要根据安全要求和业务场景选择或组合使用多种认证授权方案。",
    ],

    "monitoring": [
        "可观测性（Observability）是现代分布式系统的必备能力。它通过日志（Logging）、指标（Metrics）和追踪（Tracing）三个维度，提供了对系统运行状态的全面洞察。日志记录了系统运行中的关键事件和错误信息；指标（如Prometheus）提供了系统的量化度量；分布式追踪（如Jaeger、Zipkin）则记录了请求在分布式系统中的完整传播路径。三者共同构成了可观测性的三大支柱。",

        "告警系统是运维自动化的重要组成部分。一个好的告警系统应该遵循减少噪音的原则，避免过多的无效告警导致告警疲劳。告警策略需要定义明确的阈值，并采用分级告警机制。告警的响应流程应该自动化，对于常见问题可以通过自愈机制自动处理，减少人工干预的需求。同时，告警系统应该提供丰富的上下文信息，帮助运维人员快速定位和解决问题。",
    ],

    "data_structure": [
        "数据结构是算法的基础。数组、链表、栈、队列、树、图、哈希表等基本数据结构，在计算机科学中有着广泛的应用。选择合适的的数据结构往往可以显著提升算法的效率。例如，在需要频繁查找的场景下，哈希表提供了平均O(1)的时间复杂度；在需要有序遍历的场景下，平衡二叉树（如红黑树、AVL树）是更好的选择。",

        "跳表（Skip List）是一种概率性的数据结构，它通过多级索引实现了类似平衡树的查找效率，同时保持了链表的简单性。Redis的有序集合（Sorted Set）就是基于跳表实现的。布隆过滤器（Bloom Filter）是另一种有趣的数据结构，它以一定的误判率为代价，实现了极低的存储空间和O(1)的查询时间，非常适合在网络爬虫的URL去重、数据库查询优化等场景中应用。",
    ],

    "operating_system": [
        "操作系统是计算机硬件与上层应用之间的桥梁。进程管理、内存管理、文件系统和设备管理是操作系统的四大核心功能。进程是操作系统进行资源分配和调度的基本单位，而线程是CPU调度的基本单位。现代操作系统采用虚拟内存技术，为每个进程提供了独立的地址空间，通过页表将虚拟地址映射到物理地址，实现了内存的保护和隔离。",

        "进程间通信（IPC）是多进程程序设计中的关键问题。在Unix/Linux系统中，常见的IPC机制包括管道（Pipe）、消息队列（Message Queue）、共享内存（Shared Memory）、信号量（Semaphore）和信号（Signal）等。在分布式系统中，RPC（远程过程调用）框架（如gRPC、Dubbo）则提供了跨进程的通信能力，隐藏了网络通信的复杂性，使远程调用看起来如同本地调用一样。",
    ],
}


def _generate_section(section_id: int, paragraph_count: int) -> str:
    """生成一个包含多个段落的技术文档章节。"""
    sections = []

    # 添加章节标题
    titles = [
        "系统架构设计原理", "数据库系统深入探索", "网络协议与通信机制",
        "算法与数据结构", "机器学习与深度学习", "编程语言设计哲学",
        "云计算与分布式系统", "性能优化方法论", "安全实践与攻防",
        "可观测性工程", "微服务治理模式", "DevOps文化演进",
        "API设计最佳实践", "缓存策略与架构", "高可用系统设计",
    ]
    title = titles[section_id % len(titles)]
    sections.append(f"## 第{section_id}章 {title}\n")

    # 混合使用通用段落和主题段落
    all_paragraphs = list(PARAGRAPHS)
    for topic_paras in TOPIC_PARAGRAPHS.values():
        all_paragraphs.extend(topic_paras)

    # 随机选择段落
    selected_paras = random.sample(all_paragraphs, min(paragraph_count, len(all_paragraphs)))
    for para in selected_paras:
        sections.append(para + "\n")

    # 添加代码示例（模拟）
    sections.append(f"### {section_id}.1 实践案例\n")
    sections.append("以下代码展示了相关概念的实际应用:\n")
    for i in range(3):
        codes = [
            f"def example_{section_id}_{i}():\n    # 初始化配置\n    config = load_config()\n    client = initialize_client(config)\n    return client.process()\n",
            f"class ServiceHandler_{section_id}_{i}:\n    def __init__(self, config):\n        self.config = config\n        self.cache = LRUCache(capacity=1000)\n\n    def handle_request(self, request):\n        key = generate_key(request)\n        if key in self.cache:\n            return self.cache[key]\n        result = self.process(request)\n        self.cache[key] = result\n        return result\n",
            f"async def fetch_data_{section_id}_{i}(urls):\n    async with aiohttp.ClientSession() as session:\n        tasks = [session.get(url) for url in urls]\n        responses = await asyncio.gather(*tasks)\n        return [await r.json() for r in responses]\n",
        ]
        sections.append("```python\n" + codes[i % len(codes)] + "```\n")

    # 添加详细说明段落
    sections.append(f"\n在上述实现中，我们采用了分治的策略来处理复杂问题。通过将大问题分解为多个小问题，并行处理后再合并结果，可以显著提升系统的吞吐量。同时，引入了缓存机制来避免重复计算，通过LRU（最近最少使用）策略来管理缓存空间，确保热点数据始终驻留在内存中。这种设计在高并发场景下尤其有效。\n")
    sections.append(f"\n此外，为了进一步提升系统的健壮性，我们在系统中引入了熔断器模式。当某个服务的错误率超过阈值时，熔断器会自动打开，阻止请求继续发送到故障服务，从而防止故障扩散。经过一段冷却时间后，熔断器会进入半开状态，允许少量请求通过以检测服务是否恢复。这种模式在实践中被证明非常有效。\n")

    return "\n".join(sections)


def generate_base_text(target_chars: int = 400000) -> str:
    """生成目标字符数的基础长文本。

    Args:
        target_chars: 目标字符数，默认400000（约100k tokens）
    """
    parts = []

    # 文档标题
    parts.append("# 分布式系统与高性能计算综合技术文档\n\n")
    parts.append("本文档系统性地介绍了现代分布式系统架构、高性能计算、数据库系统、网络协议、算法设计等多个技术领域的关键概念和最佳实践。文档内容涵盖广泛，旨在为技术人员提供全面的技术参考。\n\n")

    section_id = 1
    # 持续生成章节直到达到目标字符数
    while len("".join(parts)) < target_chars:
        section = _generate_section(section_id, random.randint(5, 8))
        parts.append(section)
        parts.append("\n")
        section_id += 1

    return "".join(parts)


def main():
    parser = argparse.ArgumentParser(description="生成长文本基础文件")
    parser.add_argument("--out", default="base.txt", help="输出文件路径 (default: base.txt)")
    parser.add_argument("--size", type=int, default=400000, help="目标字符数 (default: 400000)")
    parser.add_argument("--seed", type=int, default=42, help="随机种子 (default: 42)")

    args = parser.parse_args()

    # 设置随机种子确保可重复性
    random.seed(args.seed)

    print(f"正在生成基础文本 (目标 {args.size} 字符)...")
    text = generate_base_text(target_chars=args.size)

    # 写入文件
    out_path = Path(args.out)
    out_path.write_text(text, encoding="utf-8")

    # 统计
    char_count = len(text)
    token_estimate = char_count // 4
    line_count = text.count('\n')

    print(f"\n[OK] 基础文本已生成: {args.out}")
    print(f"   字符数: {char_count:,}")
    print(f"   预估Token数: ~{token_estimate:,}")
    print(f"   行数: {line_count:,}")
    print(f"   约 {char_count / 1024 / 1024:.1f} MB (文本)")


if __name__ == "__main__":
    main()
