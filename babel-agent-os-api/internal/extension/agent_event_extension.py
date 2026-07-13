#!/usr/bin/env python
# -*- coding: utf-8 -*-
from flask import Flask

from internal.runtime import AgentEventProvider
from internal.runtime.agent_event import AgentEventChannelFactory, AgentEventChannelProxy


agent_event_channel = AgentEventChannelProxy()


def init_app(app: Flask):
    """Initialize the Agent streaming event channel backend."""
    provider = app.config.get("BABEL_AGENT_OS_AGENT_EVENT_PROVIDER", AgentEventProvider.LOCAL.value)
    channel = AgentEventChannelFactory.create(provider)
    agent_event_channel.set_channel(channel)
    app.extensions["agent_event_channel"] = channel
