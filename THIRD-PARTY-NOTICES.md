# Third-Party Software and Model Notices

Babel AgentOS uses and downloads third-party software, libraries, runtimes, and
models. These components are not owned by the Babel AgentOS project. They remain
subject to their respective upstream licenses and terms. This file is a public
orientation notice, not a replacement for the license files distributed by each
upstream project.

## Components used by the one-click launcher

| Component | How it is used | Upstream license / terms |
| --- | --- | --- |
| [uv](https://github.com/astral-sh/uv) | Project-local Python and dependency manager | Apache-2.0 or MIT, at the user's option. See the upstream [`LICENSE-APACHE`](https://github.com/astral-sh/uv/blob/main/LICENSE-APACHE) and [`LICENSE-MIT`](https://github.com/astral-sh/uv/blob/main/LICENSE-MIT). |
| [Python](https://www.python.org/) | Project-local Python runtime installed through uv | Python Software Foundation License and the licenses of bundled components. See the [official Python license page](https://docs.python.org/3/license.html). |
| [Node.js](https://nodejs.org/) | Project-local frontend runtime | MIT for Node.js itself; Node.js also contains externally maintained libraries with their own notices. See the [Node.js license](https://github.com/nodejs/node/blob/main/LICENSE). |
| npm packages | Frontend dependencies installed from `package-lock.json` | Each package keeps its own upstream license. The package lock is the version source of truth; users must follow each package's published license. |
| [nomic-embed-text-v1.5](https://huggingface.co/nomic-ai/nomic-embed-text-v1.5) | Default local embedding model | Apache-2.0 according to the model card. The model is downloaded at runtime and is not bundled in this repository. |

## Mirrors and downloads

The launcher may select international endpoints or China-region mirrors based on
network reachability. A mirror is only a transport endpoint; it does not change
the copyright owner or license of the downloaded component. The launcher does
not bundle UV, Python, Node.js, npm packages, or the embedding model in the Git
repository.

## CUDA and GPU software

CUDA, GPU drivers, vendor runtimes, and related acceleration packages are not
bundled by the public launcher. If a user installs or enables them separately,
those components remain subject to NVIDIA or other vendor terms. Babel AgentOS
does not grant any license to redistribute CUDA or vendor software.

## User responsibility

Before redistributing a modified copy or building a commercial service, review
the upstream license and notice files for every dependency and model actually
included in that distribution. This project does not promise that third-party
components are free of compatibility, availability, or licensing constraints.

This notice should be refreshed when the locked dependencies, runtime versions,
or default model change.

## Bundled tool packages

The source archive under `providers（用于后续的工具使用）/` includes adaptations
of third-party tools. Their upstream notices and licenses apply independently
of the Babel AgentOS license. See the license files shipped with each package.

- `feishu_document-pkg` originates from the [Dify official plugins](https://github.com/langgenius/dify-official-plugins/tree/main/tools/feishu_document), licensed under [Apache-2.0](https://github.com/langgenius/dify-official-plugins/blob/main/LICENSE).
- `md_exporter-pkg` retains its upstream license files in the package.
- `CapCutAPI-Complete` is an optional external service. Its upstream repository does not include a license file, so the upstream source is not redistributed here. Obtain the necessary rights and follow the [upstream setup instructions](https://github.com/chenzhaohua11/CapCutAPI-Complete) before placing the local `llmops_capcut_bridge.py` alongside it.
