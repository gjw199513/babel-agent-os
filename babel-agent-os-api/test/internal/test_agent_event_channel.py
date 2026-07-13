#!/usr/bin/env python
# -*- coding: utf-8 -*-
import uuid

import pytest
from flask import Flask

from internal.core.agent.agents.agent_queue_manager import AgentQueueManager
from internal.core.agent.entities.queue_entity import AgentThought, QueueEvent
from internal.entity.conversation_entity import InvokeFrom
from internal.extension import agent_event_extension, redis_extension
from internal.runtime.agent_event import (
    AgentEventChannelClosed,
    AgentEventChannelTimeout,
)
from internal.runtime.agent_event.backends import LocalAgentEventChannel


def test_local_agent_event_channel_publish_receive_and_close():
    channel = LocalAgentEventChannel()
    task_id = uuid.uuid4()
    thought = AgentThought(id=uuid.uuid4(), task_id=task_id, event=QueueEvent.AGENT_MESSAGE, answer="hi")

    channel.publish(task_id, thought)

    assert channel.receive(task_id, timeout=0.01) == thought
    with pytest.raises(AgentEventChannelTimeout):
        channel.receive(task_id, timeout=0.01)

    channel.close(task_id)
    with pytest.raises(AgentEventChannelClosed):
        channel.receive(task_id, timeout=0.01)


def test_local_agent_queue_manager_uses_agent_event_channel():
    app = Flask(__name__)
    app.config["BABEL_AGENT_OS_REDIS_PROVIDER"] = "local"
    app.config["BABEL_AGENT_OS_AGENT_EVENT_PROVIDER"] = "local"
    redis_extension.init_app(app)
    agent_event_extension.init_app(app)

    user_id = uuid.uuid4()
    task_id = uuid.uuid4()
    manager = AgentQueueManager(user_id=user_id, invoke_from=InvokeFrom.DEBUGGER)
    thought = AgentThought(id=uuid.uuid4(), task_id=task_id, event=QueueEvent.AGENT_END, answer="done")

    manager.publish(task_id, thought)

    assert list(manager.listen(task_id)) == [thought]
    AgentQueueManager.set_stop_flag(task_id, InvokeFrom.DEBUGGER, user_id)
    stopped_key = AgentQueueManager.generate_task_stopped_cache_key(task_id)
    assert redis_extension.runtime_state_store.get(stopped_key) == b"1"


def test_local_agent_event_extension_initializes_channel():
    app = Flask(__name__)
    app.config["BABEL_AGENT_OS_AGENT_EVENT_PROVIDER"] = "local"

    agent_event_extension.init_app(app)

    assert isinstance(app.extensions["agent_event_channel"], LocalAgentEventChannel)
    assert isinstance(agent_event_extension.agent_event_channel.channel, LocalAgentEventChannel)
