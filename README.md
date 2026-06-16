# Oner Command

> 个人开发者的 AI 指挥中心 — 跨设备 Agent 联邦调度系统

## 项目简介

Oner Command 是一个跨多设备的 AI Agent 控制系统。你作为顶层管理者，通过自然语言下发需求，PM Agent（AI 项目经理）自动拆解任务、分配给不同机器上的 Worker Agent 执行，并汇报进度。

**一句话触发，跨设备自动执行。**

## 核心架构

```
你（顶层管理者）
  ↓ 一句话需求
PM Agent（AI 项目经理 / Dify）
  ↓ 拆解 + 分配
┌─────────────┬──────────────┬──────────────┬──────────────┐
│ Dev Agent   │ AI Agent     │ Crawler Agent│ Content      │
│ Mac Mini    │ Win 笔记本   │ Win 笔记本   │ Pipeline     │
│ 写代码/测试 │ 推理/视频生成 │ RSS/爬虫    │ Mac Mini     │
│             │              │              │ 选题→视频    │
└─────────────┴──────────────┴──────────────┴──────────────┘
  ↓ 结果回收 + 汇报
你（查看报告）
```

## 设备分工（4 台设备）

| 设备 | IP | 角色 | 核心服务 |
|------|-----|------|---------|
| 零刻 Mini = 飞牛 NAS | 100.64.0.1 | 大脑 + 数据中枢 | Dify, Redis, Gitea, MinIO, RSSHub |
| Mac Mini | 100.64.0.2 | 开发 + 内容创作 | Dev Agent, Content Pipeline, Ollama Qwen3-4B |
| 台式机 | 100.64.0.3 | 存储 + 运维 | Ops Agent, 4TB 大文件存储 |
| Win 笔记本 | 100.64.0.4 | 算力中心 | AI Agent, ComfyUI, SD WebUI, Ollama Qwen3-8B |

## 目录结构

```
oner-command/
├── README.md                          # 本文件
├── docs/                              # 文档
│   └── CONTENT_PIPELINE_SOP.md        # 内容创作流水线 SOP
├── worker/                            # Worker Agent 代码
│   ├── __init__.py
│   └── content_pipeline_agent.py      # Content Pipeline Agent
├── oner-command-architecture/         # 架构图（交互式 HTML）
│   └── oner-command-architecture.html
└── oner-command-feasibility/          # 可行性方案（产品选型）
    └── oner-command-feasibility.html
```

## 文档

- [架构图与实施流程](./oner-command-architecture/oner-command-architecture.html) — 五层系统架构、网络拓扑、DAG 编排、AI Gateway 路由、设备矩阵
- [可行性方案与产品选型](./oner-command-feasibility/oner-command-feasibility.html) — 产品选型（最优解+性价比）、设备分工、成本总览、移动办公方案
- [内容创作流水线 SOP](./docs/CONTENT_PIPELINE_SOP.md) — 选题→脚本→视频→封面的完整 Prompt 模板库

## 技术栈

- **调度中枢**: Dify / FastAPI + 自研 PM Agent
- **本地推理**: Ollama + Qwen3-4B / Qwen3-8B
- **云端兜底**: DeepSeek API / Claude API
- **视频生成**: ComfyUI + Wan2.1（本地 RTX 4060）
- **图像生成**: SD WebUI + SDXL（本地 RTX 4060）
- **代码仓库**: Gitea（轻量，200MB 内存）
- **对象存储**: MinIO（S3 兼容）
- **跨设备组网**: Tailscale（WireGuard 加密）
- **外网穿透**: Tailscale Funnel / Cloudflare Tunnel

## 约束

- 零刻 Mini 仅 8GB 内存，已运行飞牛 NAS
- GitLab CE（4GB）不可用，替换为 Gitea（200MB）
- 所有 Docker 容器需限制内存（--memory=512m）

## 阶段规划

| 阶段 | 时间 | 目标 |
|------|------|------|
| Phase 1 | 第 1-2 周 | 打通设备互联，Tailscale 组网，Dify + Gitea 部署 |
| Phase 2 | 第 3-4 周 | 接入 AI 能力，Content Pipeline 跑通 |
| Phase 3 | 第 5-6 周 | n8n 自动化工作流，自研 Widget |

## License

MIT
