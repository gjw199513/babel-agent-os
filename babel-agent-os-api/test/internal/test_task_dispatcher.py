#!/usr/bin/env python
# -*- coding: utf-8 -*-
from flask import Flask

from internal.task.dispatcher import TaskDispatcher


class FakeCeleryTask:
    def __init__(self):
        self.delay_args = None

    def delay(self, *args, **kwargs):
        self.delay_args = (args, kwargs)
        return "queued"


def test_local_task_dispatcher_runs_function_inline():
    app = Flask(__name__)
    app.config["BABEL_AGENT_OS_TASK_PROVIDER"] = "local"
    dispatcher = TaskDispatcher()

    with app.app_context():
        result = dispatcher.dispatch(FakeCeleryTask(), lambda x: x + 1, 41)

    assert result.get() == 42


def test_celery_task_dispatcher_uses_delay():
    app = Flask(__name__)
    app.config["BABEL_AGENT_OS_TASK_PROVIDER"] = "celery"
    dispatcher = TaskDispatcher()
    task = FakeCeleryTask()

    with app.app_context():
        result = dispatcher.dispatch(task, lambda x: x + 1, 41)

    assert result == "queued"
    assert task.delay_args == ((41,), {})
