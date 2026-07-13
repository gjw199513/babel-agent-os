#!/usr/bin/env python
# -*- coding: utf-8 -*-
import queue
import threading
from queue import Queue
from uuid import UUID

from internal.core.agent.entities.queue_entity import AgentThought
from internal.runtime.agent_event.base import (
    AgentEventChannel,
    AgentEventChannelClosed,
    AgentEventChannelTimeout,
)


class LocalAgentEventChannel(AgentEventChannel):
    """Process-local AgentThought event queues for local and compatibility runs."""

    def __init__(self):
        self._queues: dict[str, Queue] = {}
        self._mutex = threading.RLock()

    def receive(self, task_id: UUID, timeout: float | None = None) -> AgentThought:
        try:
            item = self._queue(task_id).get(timeout=timeout)
        except queue.Empty as exc:
            raise AgentEventChannelTimeout from exc
        if item is None:
            self._delete_queue(task_id)
            raise AgentEventChannelClosed
        return item

    def publish(self, task_id: UUID, agent_thought: AgentThought) -> None:
        self._queue(task_id).put(agent_thought)

    def close(self, task_id: UUID) -> None:
        self._queue(task_id).put(None)

    def _queue(self, task_id: UUID) -> Queue:
        task_key = str(task_id)
        with self._mutex:
            return self._queues.setdefault(task_key, Queue())

    def _delete_queue(self, task_id: UUID) -> None:
        with self._mutex:
            self._queues.pop(str(task_id), None)
