# MewHelp — 电商智能客服 Agent

本机开发入口（2026-11-24 更新）：唯一源码与 Git 目录是
`F:\XiaoLinCoding-mewhelp-code`，在 WSL 中对应 `/mnt/f/XiaoLinCoding-mewhelp-code`。
应用、MCP、测试均须在 WSL 中从这个目录执行；Windows 双击 `win-launcher/启动mewhelp.bat`。
`.env` 和 `.venv` 是被 Git 忽略的 WSL 链接，复用 `/home/dbq/mewhelp` 中的配置和依赖；
该旧目录只保留依赖、密钥、会话检查点以及兼容启动入口，不再用于编辑应用源码。
Compose 项目名固定为 `mewhelp`，MySQL 使用宿主 3307，沿用已有数据卷。
当前观测使用 Langfuse Cloud 日本区域，配置在被忽略的 `.env` 中，不需要启动本地观测容器。
成本报表通过 Observations API v2 读取云端数据；旧版云端查询接口已不可用。
`make` 默认不自动同步依赖；确需安装时在 WSL 中显式运行 `uv sync --locked`。

分类器使用项目内独立训练环境 `.local-ml/venv`，不修改客服应用的 `.venv`。
复建环境使用 `bash scripts/ch10/install_ml.sh`；若使用 Windows 代理，可在 WSL 中执行
`WINDOWS_PROXY_PORT=7897 bash scripts/ch10/install_ml.sh`，代理只作用于本次安装进程。
模型、语料位于 `data/ch10/`，训练依赖、下载缓存、临时文件、回滚副本和验收日志位于
`.local-ml/`；这些大文件和本机产物均不进入 Git。先 `source scripts/ch10/env.sh`
可确保后续 Python、Hugging Face、PyTorch 与 uv 的新缓存和临时文件留在本项目内。
课程演示语料可用 `scripts/ch10/build_corpus.py --demo --target-per-class 200` 生成，
再运行 `make ch10-label-audit`、`scripts/ch10/build_dataset.py --no-augment` 和
`make ch10-data-check`。自动生成及自动复核不等于人工标注，测试分数不能直接代表真实业务效果。
训练、评测、导出分别用 `make ch10-train`、`make ch10-eval`、`make ch10-export`；
导出后 Windows 启停入口会一并管理本项目的分类器 `8110`，亦可单独使用
`make classifier-up` / `make classifier-down`。模型产物缺失时不会将历史报告当成本机验收通过。
重新训练、导出后用 `make classifier-down classifier-up` 载入新模型；启动器会检查在跑的
ONNX 哈希与磁盘产物一致，拒绝把旧模型当作新部署。Windows 批处理使用 ASCII 提示避免
`cmd.exe` 误解析 UTF-8 中文，入口文件名保留中文。

2026-11-24 本机验收：课程演示数据完成 8 轮微调，335 条独立测试集 micro-F1 0.9613、
macro-F1 0.9615，严/中档类别全部达到原定红线；ONNX 全测试集标签一致，不一致数 0。
数据来源为模拟语料及课程补充样本，经过自动标签复核，未经人工全量审核；归一化文本
无跨集合重叠不等于已排除语义改写泄漏，以上分数不能作为真实业务泛化效果。
报告见 `data/ch10/reports/`，训练版本与数据哈希见 `data/ch10/model/training_manifest.json`。

```bash
wsl -d Ubuntu-24.04
cd /mnt/f/XiaoLinCoding-mewhelp-code
make dev
# 测试另开一个 WSL 终端，在同一目录运行 make test
```

注意：下面章节中的 `cp .env.example .env` 是全新环境的步骤，本机不要覆盖已有 `.env` 链接。

> 本仓库用于记录基于 MewHelp 课程源码的个人学习与二次开发。
> 初始提交保存接手时的源码及已有改造方案，后续个人改动通过独立提交记录。
> [二次开发改造方案](docs/MewHelp-二次开发改造方案.md)目前是待实施计划，不代表功能已完成。
> 以下保留课程项目说明。2026-11-24 已完成本机复验与兼容性修复；
> 各报告是否属于本轮结果，以其生成时间、模型和数据版本为准。
> 改造前恢复说明见 `docs/改造前基线与恢复.txt`，本机备份不进入 Git。

《AI Agent 智能客服实战》的配套源码。一个能查订单物流、答政策 FAQ、走退款子流程、
挖知识补库、还能微调一个主题分类器的完整客服系统。

代码是随课程一章章长出来的，不分支：ch01 一个纯对话接口起步，到 ch10 收尾时是下面这套东西。

## 技术栈

FastAPI + LangGraph / LangChain + SQLAlchemy / MySQL + Milvus。

聊天、嵌入、重排三组上游各自直连，没有网关那一层。模型名和地址都在 `.env` 里配
(`CHAT_*` / `EMBED_*` / `RERANK_*` 三组)，换供应商、换模型不用改代码。

## 跑起来

```bash
cp .env.example .env      # 填 CHAT_* / EMBED_* / RERANK_* 三组
docker compose up -d      # MySQL
make seed                 # 灌业务测试数据
make dev                  # 依赖容器 + MCP :8101/:8102 + 应用 :8000
```

浏览器打开 <http://localhost:8000> 就是聊天页。

**详细的安装、配置、建知识库、常见问题，看飞书那篇「MewHelp 项目源码下载」**，
这里只留一条能把服务拉起来的最短路径。两边写岔了以那篇为准。

## 代码怎么组织

| 位置 | 装的是什么 |
| - | - |
| `app/api/` | HTTP 入口。聊天、Agent、知识库录入、复核、验收页、成本看板 |
| `app/graph/` | LangGraph 那张图。`state` 状态、`nodes` 节点、`routing` 分流规则、`build` 组装 |
| `app/core/` | 单点能力。上游客户端、检索、重排、意图、指代、摘要、置信度、飞轮、可观测 |
| `app/kb/` | 知识怎么进库。切块、嵌入、双写 MySQL 与 Milvus、去重、从对话里挖问答对 |
| `app/tools/` | 工具系统。内置 `@tool`、MCP 客户端、注册表、统一执行引擎 |
| `app/db/` | 表模型与仓储 |
| `app/static/` | 前端页面。聊天、知识库录入、飞轮待审、观测与成本、主题分布、分类器验收 |
| `mcp_servers/` | 两台业务 MCP Server，物流和售后各一台，独立进程 |
| `sql/` | 各章的建表与迁移，容器首启按文件名顺序自动执行 |
| `scripts/` | 建库、评估、微调这些离线活 |
| `docs/superpowers/` | 各章的 spec 和 plan。课程实战篇教的就是这套流程，留着当范本 |

## 各章长出了什么，怎么验

`make test` 跑全部单测，不打真实模型。下面这些要真服务在跑。

| 章 | 这一章长出来的东西 | 验收 |
| - | - | - |
| ch01 | 流式对话、结构化提取 | `make eval` |
| ch02 | 五个 `@tool` 业务工具，单轮 Function Calling | `make eval-agent` |
| ch03 | 切块、嵌入、MySQL 与 Milvus 双写、对话挖知识 | `make kb-build` `make kb-vectorize` `make eval-retrieval` |
| ch04 | 混合检索、RRF、重排、Query 改写、四策略评估 | `make smoke-rag` `make eval-rag` |
| ch05 | LangGraph workflow 骨架 + 主力 Agent 的 ReAct 环 | `make eval-ch05` |
| ch06 | 分流器、指代消解、退款子流程的 interrupt/resume | `make smoke-interrupt` `make eval-ch06` |
| ch07 | 上下文管理。滑窗、摘要、前缀缓存 | `make eval-ch07` |
| ch08 | 工具系统。MCP 动态发现、统一执行引擎、审计日志 | `make eval-ch08` |
| ch09 | Langfuse 自部署、数据飞轮、成本账 | `make langfuse-up` `make flywheel` `make eval-flywheel` `make cost-report` |
| ch10 | 主题分类器。语料、微调、阈值扫描、ONNX 推理服务 | `make ch10-corpus` `make ch10-train` `make ch10-eval` |

每条命令的前置条件（哪些服务得先起、哪张表得先建）写在飞书那篇文档的「各章验收」段里。
`make help` 也能看到带说明的完整目标清单。

## 端口

| 端口 | 是什么 |
| - | - |
| 8000 | 应用 |
| 8101 / 8102 | 业务 MCP Server，物流 / 售后 |
| 8110 | ch10 主题分类器推理服务（`make classifier-up` 之后） |
| 3000 | Langfuse（`make langfuse-up` 之后） |
| 19530 | Milvus |

应用那几个页面：`/` 聊天、`/kb` 知识库录入、`/review` 飞轮待审、`/observability` 观测与成本、
`/topics` 主题分布、`/acceptance` 分类器验收。
