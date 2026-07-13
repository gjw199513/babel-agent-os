# Babel AgentOS

[English](README.md) | [中文](README.zh-CN.md)

> A local-first platform for building, debugging, publishing, and operating AI applications.

Babel AgentOS brings models, prompts, knowledge bases, tools, workflows, memory, and publishing channels into one workspace. It includes a Python/Flask API, a Vue 3 web interface, built-in capabilities, backend tests, and cross-platform launchers.

The project is independently designed, developed, and continuously maintained by **流月与六分钱**. It has been evolving since 2023 from real enterprise AI application development and Forward Deployed Engineer (FDE) work.

## Release snapshot

| Item | Status |
| --- | --- |
| Current public version | `v0.0.1` |
| Product stage | Early open-source release |
| Active feature line | `v0.1 Beta` |
| v0.1 Beta highlights | Spec-to-Graph and multi-workflow orchestration |
| Maintainer | 流月与六分钱 |

The public APIs and feature behavior are still evolving. Beta capabilities are available for early use and validation, but their interaction details, data structures, and compatibility may change between versions.

## Project origin and public edition

Babel AgentOS grew out of an enterprise AI application platform that began development in 2023. Its early form served internal enterprise scenarios and was positioned in the same product category as Coze and Dify. A recent major upgrade reorganized that foundation around the problems repeatedly encountered during FDE delivery.

The complete enterprise implementation cannot be published because of contractual and confidentiality obligations. The public edition removes private business functionality, data, integrations, and deployment details. Some modules are being independently rewritten, so the open-source version may temporarily lag behind capabilities that existed in earlier enterprise environments.

This repository is maintained as a long-term product rather than a one-time source release. Features will be added and refined through versioned iterations while the public boundary remains compliant and independently maintainable.

## Highlights

- **Local-first runtime** — SQLite, local file storage, local task execution, Qdrant Local, and a local embedding model are available in the default profile.
- **Application assembly** — combine models, prompts, knowledge, tools, workflows, memory, voice, and moderation settings.
- **Visual workflows** — compose model, retrieval, tool, HTTP, code, template, classifier, condition, loop, extraction, and output nodes.
- **Debugging and observability** — inspect streamed responses, retrieval results, tool calls, execution events, token usage, latency, and failures.
- **Multiple delivery channels** — publish capabilities as internal applications, WebApps, structured assistant forms, or Open APIs.
- **Extensible integrations** — connect model providers, MCP tools, API tools, OAuth services, storage backends, and enterprise infrastructure.

## v0.1 Beta focus

### Spec-to-Graph · Beta

Convert requirements, SOPs, and specifications into structured graph drafts and executable workflow assets. The current Beta focuses on reducing information loss between requirement clarification, graph design, workflow generation, and iterative correction.

### Multi-workflow orchestration · Beta

Organize multiple workflows around a larger delivery goal, with explicit inputs, outputs, dependencies, execution order, intermediate results, and handoff context. The current Beta is aimed at tasks that cannot be completed reliably by a single prompt, Agent, or isolated workflow.

These are active `v0.1` capability lines, not finished stable modules. Feedback from real use will directly influence their interfaces and execution model.

## Product capabilities

| Area | Capabilities |
| --- | --- |
| AI applications | Model and prompt configuration, opening messages, follow-up suggestions, knowledge, tools, workflows, memory, voice, moderation, versioning, and publishing |
| Knowledge bases | Document import, text extraction, chunk management, semantic retrieval, full-text retrieval, and hybrid retrieval |
| Workflows | Visual graph editing, branching, iteration, tool calls, custom code, debugging, run traces, and reusable workflow versions |
| Structured services | Form-based inputs, workflow execution, and rich outputs for text, Markdown, HTML, code, Mermaid, files, images, and video |
| Conversations | Multi-turn context, summaries, long-term memory, message management, file and image input, and optional speech extensions |
| Open API | API keys, user isolation, session continuation, streaming and blocking responses, and process events |
| Runtime analysis | Calls, sessions, messages, tokens, latency, tool usage, knowledge hits, trends, and failure records |
| AgentOS tools | Spec-to-Graph, multi-agent and multi-workflow orchestration, model comparison, code-first projects, built-in tools, API tools, and MCP tools |

## Architecture

```mermaid
flowchart LR
    U["User"] --> UI["Babel AgentOS UI<br/>Vue 3 / TypeScript<br/>127.0.0.1:52300"]
    UI --> API["Babel AgentOS API<br/>Python / Flask<br/>127.0.0.1:52301"]
    API --> CORE["Agents · Workflows · Tools<br/>Knowledge · Memory · Runtime"]
    CORE --> LOCAL["Local data, files, tasks, and vectors"]
    CORE --> PROVIDERS["Configurable external providers"]
```

## Quick start

No system-wide Python, Node.js, or UV installation is required for the root launcher.

- **macOS:** double-click `start.command`
- **Windows:** double-click `start.cmd`

The launcher installs project-local runtimes and dependencies under `.runtime/`, starts the API and UI, waits for the API health check, and opens the web interface.

If startup fails, the latest attempt is recorded in `.runtime/logs/startup.log`. The file is overwritten on every launch; send that file to the maintainer when requesting help. Detailed API and UI logs are stored beside it.

| Service | Address |
| --- | --- |
| Web UI | <http://127.0.0.1:52300> |
| API | <http://127.0.0.1:52301> |

On first launch, the local database tables are created automatically. If the installation has no account, the UI opens administrator registration. A local installation accepts one account.

## Network and model downloads

The launcher checks Google and Hugging Face connectivity and selects compatible download endpoints. Set `BABEL_AGENT_OS_NETWORK=global` or `BABEL_AGENT_OS_NETWORK=cn` to override automatic detection.

- `global`: native PyPI, npm, GitHub/UV, and Hugging Face endpoints
- `cn`: Tencent Cloud PyPI, `ghfast.top`, npmmirror, and a compatible local-model source

The default local embedding model is `nomic-ai/nomic-embed-text-v1.5`. It is downloaded on first use of vector features and cached under the project runtime directory.

## Project structure

```text
babel-agent-os/
├── babel-agent-os-api/       # Python/Flask backend and backend tests
├── babel-agent-os-ui/        # Vue 3/TypeScript frontend
├── scripts/                  # macOS and Windows bootstrap scripts
├── start.command             # macOS launcher
└── start.cmd                 # Windows launcher
```

The API and UI directories are independent Git repositories. The root repository provides the unified runnable distribution. Check the status of all three repositories before committing cross-project changes.

## Development

Backend:

```bash
cd babel-agent-os-api
uv sync --dev
./my-run.sh
uv run --dev pytest -q test
```

Frontend:

```bash
cd babel-agent-os-ui
yarn install --frozen-lockfile
yarn dev
yarn type-check
yarn build
yarn test:unit --run
```

The API and UI can also be started with each subproject's `start-local.sh` or `start-local.ps1` after the root runtime has been prepared.

## About the author

I am the creator behind **流月与六分钱**, living in a third-tier city in China and building toward an OPC (One Person Company). My career did not begin with generative AI or Vibe Coding. I first worked in conventional software engineering across frontend and backend development, building full-stack experience through real software projects. I later shifted my main focus to AI application development while continuing to work on software systems.

This background matters to the way Babel AgentOS is built. The project is not a prototype assembled by someone who only started coding after AI tools became available. It is built on traditional software-engineering experience with application architecture, APIs, data, frontend-backend integration, debugging, testing, deployment, maintenance, and delivery. AI-assisted development is part of the toolset, but it does not replace engineering judgment or product ownership.

I do not have a Big Tech résumé or an elite-school background. My work is grounded in hands-on engineering, long-term self-directed research, and real delivery problems. I started focusing on AI application development in 2023, and Babel AgentOS is the accumulated product of that work: conventional software development, enterprise platform experience, repeated FDE delivery, experiments with different technical paths, and lessons from both successful and failed implementations.

What I can offer as the project's foundation is not a credential label, but continuous ownership:

- one product direction maintained over multiple years;
- a traditional full-stack engineering foundation spanning architecture, frontend, backend, APIs, data, testing, deployment, and maintenance;
- continued hands-on experience with AI runtimes, workflows, Agents, and delivery after shifting toward AI application development;
- a clear boundary between enterprise experience and independently publishable code;
- honest version labels for unfinished capabilities;
- continued development, verification, writing, and public iteration.

Babel AgentOS is an author-driven product. It does not treat copying an existing AI platform as its final destination. Its product decisions reflect the problems I have encountered, the systems I want to build, and my own understanding of how AI changes software delivery and organizational work.

## My view of AI application development

AI application development is not simply connecting a model to a chat interface. It is a systems-engineering process for turning ambiguous business goals into specifications, context, tools, executable graphs, observable runs, deliverable results, and repeatable improvement.

My current principles are:

- **From intent to execution:** requirements should be progressively transformed into specifications, graphs, workflows, and verifiable outputs.
- **Orchestration is organization design:** an Agent or workflow needs explicit responsibilities, boundaries, context, handoffs, constraints, and evaluation.
- **Debugging is a product capability:** prompts, retrieval, tools, intermediate events, artifacts, cost, latency, and failures must remain inspectable.
- **Delivery matters more than demos:** an AI capability must be runnable, reusable, maintainable, and understandable by the people who receive it.
- **Humans remain in control:** automation should expose decisions, intermediate results, and correction points instead of hiding the whole process behind one answer.

The long-term goal of Babel AgentOS is to remove the recurring bottlenecks I encountered as an FDE: requirement drift, repeated integration work, workflows that are difficult to debug or reuse, fragmented delivery artifacts, and complex coordination across models, tools, Agents, and people.

## AI Management

I am also writing a series on **AI Management**. It studies how people, Agents, tools, workflows, knowledge, and evaluation mechanisms can form new ways of organizing work—not only how to use a model or write prompts.

Babel AgentOS is the engineering practice behind that theory. Features such as Spec-to-Graph, multi-workflow orchestration, execution traces, versioned assets, human checkpoints, and structured delivery are practical experiments in making AI collaboration manageable.

## Follow the project

All accounts use the name **流月与六分钱**.

| Platform | Link |
| --- | --- |
| Bilibili | [space.bilibili.com/227424953](https://space.bilibili.com/227424953) |
| Xiaohongshu | [流月与六分钱](https://www.xiaohongshu.com/user/profile/5a07a09eb1da140d50adbf63) |
| YouTube | [@FlowingMoonCopperCoins](https://www.youtube.com/@FlowingMoonCopperCoins) |

Project updates, AI application development notes, and the AI Management series will be shared through these channels.

## Runtime data and security

- Keep API keys, OAuth credentials, provider secrets, and deployment URLs in local environment files.
- Local databases, uploaded files, account data, logs, caches, and generated artifacts belong in ignored runtime directories.
- Do not commit `.env`, `.runtime/`, `storage/local/`, `node_modules/`, build output, IDE metadata, or credentials.
- Third-party runtime and model licensing is summarized in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
- Babel Agent OS is released under the [Apache License 2.0](LICENSE). This license applies to this project; third-party runtimes, packages, models, and vendor software retain their own licenses.
- Review the root and subproject Git status before publishing changes.

## Feedback

Babel AgentOS is still at an early stage. Suggestions, issue reports, real use cases, and critical feedback are welcome. They will help test the product assumptions and shape later versions without changing its independently maintained direction.
