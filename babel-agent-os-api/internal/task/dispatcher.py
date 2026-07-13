#!/usr/bin/env python
# -*- coding: utf-8 -*-
from dataclasses import dataclass
from typing import Any, Callable

from flask import current_app
from injector import inject

from internal.runtime import TaskProvider


class LocalTaskResult:
    """Minimal task result for local synchronous task execution."""

    def __init__(self, value: Any = None):
        self.value = value

    def get(self, *args, **kwargs) -> Any:
        return self.value


@inject
@dataclass
class TaskDispatcher:
    """Dispatch background jobs through the configured runtime task provider."""

    def dispatch(self, celery_task: Any, local_func: Callable[..., Any] | None = None, *args, **kwargs):
        return dispatch_task(celery_task, local_func, *args, **kwargs)


def dispatch_task(celery_task: Any, local_func: Callable[..., Any] | None = None, *args, **kwargs):
    provider = current_app.config.get("BABEL_AGENT_OS_TASK_PROVIDER", TaskProvider.CELERY.value)
    if provider == TaskProvider.LOCAL.value:
        task_func = local_func or getattr(celery_task, "run", None)
        if task_func is None:
            raise RuntimeError(f"local task provider cannot execute task {celery_task!r}")
        return LocalTaskResult(task_func(*args, **kwargs))
    return celery_task.delay(*args, **kwargs)
