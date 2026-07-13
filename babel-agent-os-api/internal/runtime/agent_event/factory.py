#!/usr/bin/env python
# -*- coding: utf-8 -*-
from internal.runtime import AgentEventProvider
from internal.runtime.agent_event.backends import LocalAgentEventChannel
from internal.runtime.agent_event.base import AgentEventChannel


class AgentEventChannelFactory:
    @staticmethod
    def create(provider: str) -> AgentEventChannel:
        if provider == AgentEventProvider.LOCAL.value:
            return LocalAgentEventChannel()
        if provider == AgentEventProvider.REDIS.value:
            raise NotImplementedError("Redis agent event channel is not implemented")
        raise ValueError(f"Unsupported agent event channel provider: {provider}")
