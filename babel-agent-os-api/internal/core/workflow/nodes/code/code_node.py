#!/usr/bin/env python
# pyright: reportIncompatibleVariableOverride=false, reportIncompatibleMethodOverride=false, reportReturnType=false
# -*- coding: utf-8 -*-
"""
@Time    : 2024/12/18 18:09
@Author  : Open Source Contributors
@File    : code_node.py
"""

import ast
import time
from pathlib import Path
from typing import Any, Optional
from uuid import UUID, uuid4

from langchain_core.runnables import RunnableConfig

from internal.core.workflow.entities.variable_entity import (
    VARIABLE_TYPE_DEFAULT_VALUE_MAP,
)
from internal.core.workflow.entities.workflow_entity import WorkflowState
from internal.core.workflow.nodes import BaseNode
from internal.core.workflow.utils.helper import extract_variables_from_state
from internal.exception import FailException
from .code_entity import CodeNodeData
from ...entities.node_entity import NodeResult, NodeStatus


class CodeNode(BaseNode):
    """Python代码运行节点"""

    node_data: CodeNodeData
    account_id: UUID | None = None

    def invoke(
        self, state: WorkflowState, config: Optional[RunnableConfig] = None
    ) -> WorkflowState:
        """Python代码运行节点，执行的代码函数名字必须为main，并且参数名为params，有且只有一个参数，不允许有额外的其他语句"""
        # 1.从状态中提取输入数据
        start_at = time.perf_counter()
        inputs_dict = extract_variables_from_state(self.node_data.inputs, state)

        # todo:2.执行Python代码，该方法目前可以执行任意的Python代码，所以非常危险，后期需要单独将这部分功能迁移到沙箱中或者指定容器中运行和项目分离
        execution_params = dict(inputs_dict)
        output_directory = self._prepare_generated_file_directory()
        if output_directory is not None:
            execution_params["__file_output_dir"] = str(output_directory)
        result = self._execute_function(self.node_data.code, params=execution_params)

        # 3.检测函数的返回值是否为字典
        if not isinstance(result, dict):
            raise FailException("main函数的返回值必须是一个字典")
        result = self._publish_generated_file(result, output_directory)

        # 4.提取输出数据
        outputs_dict = {}
        outputs = self.node_data.outputs
        for output in outputs:
            # 5.提取输出数据(非严格校验)
            outputs_dict[output.name] = result.get(
                output.name,
                VARIABLE_TYPE_DEFAULT_VALUE_MAP.get(output.type),
            )

        # 6.构建状态数据并返回
        return {
            "node_results": [
                NodeResult(
                    node_data=self.node_data,
                    status=NodeStatus.SUCCEEDED,
                    inputs=inputs_dict,
                    outputs=outputs_dict,
                    latency=(time.perf_counter() - start_at),
                )
            ]
        }

    def _prepare_generated_file_directory(self) -> Path | None:
        """Provide Code-first file producers an account-scoped output directory.

        This directory is never exposed as a workflow input. A generated code
        node may return a path inside it; the runtime then registers that real
        file as a protected artifact and replaces the path with ``file_url``.
        """

        if self.account_id is None:
            return None
        if "file_path" not in self.node_data.code:
            return None
        try:
            from app.http.module import injector
            from internal.service import UserConfigurationService

            workspace = injector.get(UserConfigurationService).resolve_local_files_workspace(self.account_id)
        except Exception as exc:  # noqa: BLE001 - execution must never fall back to an unowned path
            raise FailException("无法初始化当前用户的文件输出目录") from exc
        target = (workspace / "exports" / "workflow-runs" / uuid4().hex).resolve()
        target.mkdir(parents=True, exist_ok=False)
        return target

    def _publish_generated_file(self, result: dict[str, Any], output_directory: Path | None) -> dict[str, Any]:
        """Turn a generated path into an authenticated local artifact URL."""

        # Code-first compilation wraps the project return value in the Code
        # node's required ``output`` field. Ordinary code nodes may return a
        # path directly, so support both shapes without exposing the path.
        wrapped = isinstance(result.get("output"), dict)
        file_result = result["output"] if wrapped else result
        raw_path = file_result.get("file_path")
        if raw_path is None:
            return result
        if any("base64" in str(key).lower() for key in file_result):
            raise FailException("生成文件禁止返回 Base64，必须返回受控文件路径")
        if output_directory is None or not isinstance(raw_path, str) or not raw_path.strip():
            raise FailException("生成文件必须返回当前运行的受控 file_path")
        account_id = self.account_id
        if account_id is None:
            raise FailException("生成文件缺少当前用户上下文")
        path = Path(raw_path).expanduser().resolve()
        if output_directory.resolve() not in path.parents or not path.is_file() or path.stat().st_size <= 0:
            raise FailException("生成文件必须位于当前运行的受控输出目录")
        try:
            from app.http.module import injector
            from internal.service import FileArtifactService, UserConfigurationService

            configuration_service = injector.get(UserConfigurationService)
            storage_root = configuration_service.get_local_files_base_directory().resolve()
            if storage_root not in path.parents:
                raise FailException("生成文件不在本地文件工作区")
            artifact = injector.get(FileArtifactService).create_or_update(
                account_id,
                str(path.relative_to(storage_root)),
                name=str(file_result.get("filename") or path.name),
                mime_type=str(file_result.get("mime_type") or "application/octet-stream"),
                size=path.stat().st_size,
                source_type="workflow_generated_file",
            )
        except FailException:
            raise
        except Exception as exc:  # noqa: BLE001 - translate infrastructure errors to workflow errors
            raise FailException("生成文件登记失败") from exc
        published = {key: value for key, value in file_result.items() if key != "file_path"}
        published["file_url"] = f"/artifacts/{artifact.id}/download"
        return {**result, "output": published} if wrapped else published

    @classmethod
    def _execute_function(cls, code: str, *args, **kwargs):
        """执行Python函数代码"""
        try:
            # 1.解析代码为AST(抽象语法树)
            tree = ast.parse(code)

            # 2.定义变量用于检查是否找到main函数
            main_func = None

            # 3.循环遍历语法树
            for node in tree.body:
                # 4.判断节点类型是否为函数
                if isinstance(node, ast.FunctionDef):
                    # 5.检查函数名称是否为main
                    if node.name == "main":
                        if main_func:
                            raise FailException("代码中只能有一个main函数")

                        # 6.检测main函数的参数是否为params，如果不是则抛出错误
                        if (
                            len(node.args.args) != 1
                            or node.args.args[0].arg != "params"
                        ):
                            raise FailException(
                                "main函数必须只有一个参数，且参数为params"
                            )

                        main_func = node
                    else:
                        # 7.其他函数的情况，直接抛出错误
                        raise FailException("代码中不能包含其他函数，只能有main函数")
                else:
                    # 8.非函数的情况，直接抛出错误
                    raise FailException("代码中只能包含函数定义，不允许其他语句存在")

            # 9.判断下是否找到main函数
            if not main_func:
                raise FailException("代码中必须包含名为main的函数")

            # 10.代码通过AST校验，执行代码
            local_vars = {}
            exec(code, {}, local_vars)

            # 11.调用并执行main函数
            if "main" in local_vars and callable(local_vars["main"]):
                return local_vars["main"](*args, **kwargs)
            else:
                raise FailException("main函数必须是一个可调用的函数")
        except FailException:
            # 业务校验本身已经给出了可操作的原因，不能再用统一文案覆盖。
            raise
        except SyntaxError as exc:
            line_hint = f"第{exc.lineno}行" if exc.lineno else "代码中"
            raise FailException(
                f"Python代码语法错误（{line_hint}）：{exc.msg}"
            ) from exc
        except Exception as exc:
            # 调试面板只展示安全的异常类型和消息；完整堆栈仍由工作流日志记录。
            detail = str(exc).strip() or repr(exc)
            raise FailException(
                f"Python代码执行失败（{type(exc).__name__}）：{detail}"
            ) from exc
