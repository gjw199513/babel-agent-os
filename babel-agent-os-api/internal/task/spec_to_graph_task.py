#!/usr/bin/env python
# -*- coding: utf-8 -*-
from uuid import UUID

from celery import shared_task


def run_spec_to_graph_preview_task(task_id: str) -> None:
    from app.http.module import injector
    from internal.service import SpecToGraphService

    injector.get(SpecToGraphService).execute_preview_task(UUID(task_id))


@shared_task
def run_spec_to_graph_preview(task_id: str) -> None:
    run_spec_to_graph_preview_task(task_id)
