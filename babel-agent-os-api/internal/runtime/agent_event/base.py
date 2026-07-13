#!/usr/bin/env python
# -*- coding: utf-8 -*-
import abc
from uuid import UUID

from internal.core.agent.entities.queue_entity import AgentThought


class AgentEventChannelTimeout(Exception):
    """Raised when no agent event is available before the receive timeout."""


class AgentEventChannelClosed(Exception):
    """Raised when the event stream for a task has been closed."""


class AgentEventChannel(abc.ABC):
    """Agent streaming event channel abstraction.

    This interface owns the transport for one task's streaming AgentThought
    events. Business code should not depend on the concrete queue middleware.
    """

    @abc.abstractmethod
    def receive(self, task_id: UUID, timeout: float | None = None) -> AgentThought:
        raise NotImplementedError

    @abc.abstractmethod
    def publish(self, task_id: UUID, agent_thought: AgentThought) -> None:
        raise NotImplementedError

    @abc.abstractmethod
    def close(self, task_id: UUID) -> None:
        raise NotImplementedError


class AgentEventChannelProxy(AgentEventChannel):
    """Stable injectable proxy that delegates to the configured channel backend."""

    def __init__(self):
        self._channel: AgentEventChannel | None = None

    def set_channel(self, channel: AgentEventChannel) -> None:
        self._channel = channel

    @property
    def channel(self) -> AgentEventChannel:
        if self._channel is None:
            raise RuntimeError("Agent event channel has not been initialized")
        return self._channel

    def receive(self, task_id: UUID, timeout: float | None = None) -> AgentThought:
        return self.channel.receive(task_id, timeout=timeout)

    def publish(self, task_id: UUID, agent_thought: AgentThought) -> None:
        self.channel.publish(task_id, agent_thought)

    def close(self, task_id: UUID) -> None:
        self.channel.close(task_id)
