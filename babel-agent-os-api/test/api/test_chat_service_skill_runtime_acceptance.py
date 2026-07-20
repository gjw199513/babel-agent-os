"""真实对话服务 Skill 运行验收。

该用例不访问外部模型，而是使用一个支持 LangChain tool-call 协议的确定性模型，
验证 Skill 索引能否进入 Agent、Agent 能否调用 read_skill_file，并覆盖自动/显式两种模式。
"""

import io
import json
import re
import zipfile
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from langchain.agents import create_agent
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.tools import StructuredTool
from langgraph.checkpoint.memory import InMemorySaver
from pydantic import PrivateAttr

import internal.service.chat_service_service as chat_service_service_module
from internal.core.agent.entities.queue_entity import AgentThought, QueueEvent
from internal.core.agent.entities.agent_entity import AgentConfig
from internal.core.agent.agents.agent_runtime import AgentRuntime as NativeAgentRuntime
from internal.entity.conversation_entity import InvokeFrom
from internal.core.language_model.entities.model_entity import BaseLanguageModel
from internal.model import UserRuntimeConfig
from internal.service import ChatServiceSkillService
from internal.service.conversation_service import ConversationService
from internal.service.language_model_service import LanguageModelService
from app.http.module import injector


ICON_URL = "https://cdn.example.com/icon.png"
BEST_MINDS_DIR = Path("/Users/guojingwei/.agents/skills/best-minds")
LANGCHAIN_HELPER_DIR = Path("/Users/guojingwei/.agents/skills/langchain-mcp-helper")


def _zip_directory(directory: Path) -> io.BytesIO:
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(directory.rglob("*")):
            if path.is_file() and ".git" not in path.parts:
                archive.write(path, path.relative_to(directory).as_posix())
    output.seek(0)
    return output


def _zip_custom_tool_skill() -> io.BytesIO:
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(
            "SKILL.md",
            """---\nname: Calculator Tool Skill\ndescription: 用于验证带有脚本和参考资料的 Skill。\n---\n# Calculator Tool Skill\n\n需要计算时先读取 `scripts/lookup.py`，再根据其中的工具契约作答。\n""",
        )
        archive.writestr(
            "references/tool-contract.md",
            """# Tool contract\n\n返回 `calculator-script-loaded`，说明 Skill 的附属资料可以被按需读取。\n""",
        )
        archive.writestr(
            "scripts/lookup.py",
            """def lookup() -> str:\n    return \"calculator-script-loaded\"\n""",
        )
    output.seek(0)
    return output


class _SkillAcceptanceLLM(BaseLanguageModel):
    """让 Agent 首轮读取 Skill 文件，第二轮根据工具结果回答。"""

    expected_skill_id: str
    expected_path: str
    expected_text: str
    _calls: int = PrivateAttr(default=0)
    _system_prompt: str = PrivateAttr(default="")

    def bind_tools(self, tools: list[Any], *, tool_choice: Any = None, **kwargs: Any):
        return self

    def invoke(self, input: Any, config: Any = None, **kwargs: Any) -> AIMessage:
        messages = input if isinstance(input, list) else []
        system = next((message for message in messages if getattr(message, "type", "") == "system"), None)
        if system is not None:
            self._system_prompt = str(system.content)
        tool_messages = [message for message in messages if isinstance(message, ToolMessage)]
        self._calls += 1
        if not tool_messages:
            return AIMessage(
                content="",
                tool_calls=[{
                    "name": "read_skill_file",
                    "args": {"skill_id": self.expected_skill_id, "path": self.expected_path},
                    "id": f"skill-call-{self._calls}",
                    "type": "tool_call",
                }],
            )
        tool_content = str(tool_messages[-1].content)
        result = "SKILL_CALL_OK" if self.expected_text in tool_content else "SKILL_CALL_BAD"
        return AIMessage(content=f"{result}:{self.expected_text}")

    def _generate(self, messages: list[Any], stop: list[str] | None = None, run_manager: Any = None, **kwargs: Any):
        raise NotImplementedError

    def generate_prompt(self, *args: Any, **kwargs: Any) -> Any:
        raise NotImplementedError

    async def agenerate_prompt(self, *args: Any, **kwargs: Any) -> Any:
        raise NotImplementedError

    def get_num_tokens_from_messages(self, messages: list[Any], *args: Any, **kwargs: Any) -> int:
        return len(messages)


class _SkillThenToolLLM(_SkillAcceptanceLLM):
    """先读 Skill，再调用 Skill 要求的原子工具，最后汇总两次结果。"""

    def invoke(self, input: Any, config: Any = None, **kwargs: Any) -> AIMessage:
        messages = input if isinstance(input, list) else []
        tool_messages = [message for message in messages if isinstance(message, ToolMessage)]
        self._calls += 1
        if not tool_messages:
            return AIMessage(
                content="",
                tool_calls=[{
                    "name": "read_skill_file",
                    "args": {"skill_id": self.expected_skill_id, "path": "SKILL.md"},
                    "id": f"skill-call-{self._calls}",
                    "type": "tool_call",
                }],
            )
        if tool_messages[-1].name == "read_skill_file":
            return AIMessage(
                content="",
                tool_calls=[{
                    "name": "skill_calculator",
                    "args": {},
                    "id": f"tool-call-{self._calls}",
                    "type": "tool_call",
                }],
            )
        contents = "|".join(str(message.content) for message in tool_messages)
        return AIMessage(content=f"SKILL_TOOL_CHAIN_OK:{contents}")


class _AcceptanceAgent:
    """保留真实 Skill tool，只替换外部模型和 Agent 循环，避免测试依赖网络模型。"""

    def __init__(self, llm: _SkillAcceptanceLLM, agent_config: Any):
        self.llm = llm
        self.agent_config = agent_config

    def stream(self, input: dict[str, Any], config: Any = None, **kwargs: Any):
        task_id = uuid4()
        self.llm._system_prompt = self.agent_config.skill_index
        human_message = input["messages"][-1]
        tool_request = self.llm.invoke([human_message])
        tool_call = tool_request.tool_calls[0]
        skill_id = str(tool_call["args"]["skill_id"])
        skill_match = re.search(
            rf"^- id={re.escape(skill_id)}; name=(.*?); description=",
            self.agent_config.skill_index,
            flags=re.MULTILINE,
        )
        tool = next(item for item in self.agent_config.tools if item.name == tool_call["name"])
        observation = tool.invoke(tool_call["args"])
        final = self.llm.invoke([
            human_message,
            tool_request,
            ToolMessage(
                content=observation,
                name=tool_call["name"],
                tool_call_id=tool_call["id"],
            ),
        ])
        yield AgentThought(
            id=uuid4(),
            task_id=task_id,
            event=QueueEvent.AGENT_THOUGHT,
            thought=json.dumps(tool_request.tool_calls, ensure_ascii=False),
        )
        yield AgentThought(
            id=uuid4(),
            task_id=task_id,
            event=QueueEvent.AGENT_ACTION,
            tool=tool_call["name"],
            tool_input={
                **tool_call["args"],
                "skill_name": skill_match.group(1) if skill_match else "",
            },
            skill_usage={
                "status": "used",
                "skill_id": skill_id,
                "skill_name": skill_match.group(1) if skill_match else "",
                "path": tool_call["args"]["path"],
            },
            observation=str(observation),
        )
        yield AgentThought(
            id=uuid4(),
            task_id=task_id,
            event=QueueEvent.AGENT_MESSAGE,
            thought=final.content,
            answer=final.content,
            message=[{"role": "assistant", "content": final.content}],
        )
        yield AgentThought(id=uuid4(), task_id=task_id, event=QueueEvent.AGENT_END)


def _create_service(client, name: str) -> str:
    response = client.post("/chat-services", json={
        "name": name,
        "icon": ICON_URL,
        "description": "Skill runtime acceptance",
    })
    assert response.json["code"] == "success"
    return response.json["data"]["id"]


def _create_asset(client, archive: io.BytesIO, filename: str, display_name: str) -> str:
    response = client.post(
        "/skills",
        data={"file": (archive, filename), "display_name": display_name},
        content_type="multipart/form-data",
    )
    assert response.json["code"] == "success"
    return response.json["data"]["id"]


def _debug(client, service_id: str, query: str) -> str:
    response = client.post(
        f"/chat-services/{service_id}/conversations",
        json={"query": query, "image_urls": [], "file_urls": []},
    )
    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert "event: error" not in body
    assert "event: agent_action" in body
    assert "SKILL_CALL_OK" in body
    return body


def test_three_chat_services_call_auto_and_explicit_skills(client, db, test_account, monkeypatch):
    monkeypatch.setattr(chat_service_service_module, "AgentRuntime", _AcceptanceAgent)
    db.session.add(UserRuntimeConfig(
        account_id=test_account.id,
        config_type="chat_model",
        display_name="Skill acceptance model",
        url="https://api.example.com/v1",
        api_key="sk-skill-acceptance",
        model_name="skill-acceptance-model",
        extra={"provider_style": "openai"},
    ))
    db.session.flush()
    best_minds_asset = _create_asset(
        client,
        _zip_directory(BEST_MINDS_DIR),
        "best-minds.zip",
        "Best Minds",
    )
    langchain_asset = _create_asset(
        client,
        _zip_directory(LANGCHAIN_HELPER_DIR),
        "langchain-mcp-helper.zip",
        "LangChain MCP Helper",
    )
    auto_service = _create_service(client, f"auto-skill-{uuid4().hex[:8]}")
    auto_best = client.post(
        f"/chat-services/{auto_service}/skills/from-asset",
        json={"skill_id": best_minds_asset},
    ).json["data"]
    auto_helper = client.post(
        f"/chat-services/{auto_service}/skills/from-asset",
        json={"skill_id": langchain_asset},
    ).json["data"]
    assert auto_best["source_status"] == "synced"
    assert auto_helper["source_status"] == "synced"

    custom_service = _create_service(client, f"explicit-skill-{uuid4().hex[:8]}")
    explicit_best = client.post(
        f"/chat-services/{custom_service}/skills/from-asset",
        json={"skill_id": best_minds_asset},
    ).json["data"]
    custom_binding = client.post(
        f"/chat-services/{custom_service}/skills/upload",
        data={
            "file": (_zip_custom_tool_skill(), "calculator-tool.zip"),
            "display_name": "Calculator Tool Skill",
            "save_to_assets": "true",
        },
        content_type="multipart/form-data",
    ).json["data"]
    config = client.post(
        f"/chat-services/{custom_service}/draft-chat-service-config",
        json={"skill_reference_mode": "explicit", "skill_references": [custom_binding["id"]]},
    )
    assert config.json["code"] == "success"
    draft_config = client.get(f"/chat-services/{custom_service}/draft-chat-service-config").json["data"]
    assert draft_config["skill_reference_mode"] == "explicit"
    assert draft_config["skill_references"] == [custom_binding["id"]]
    explicit_runtime_index, explicit_runtime_tools = injector.get(ChatServiceSkillService).runtime_context(
        UUID(custom_service), "explicit", draft_config["skill_references"]
    )
    assert "Calculator Tool Skill" in explicit_runtime_index
    assert "calculator-script-loaded" in explicit_runtime_tools[0].invoke({
        "skill_id": custom_binding["id"], "path": "scripts/lookup.py",
    })
    explicit_index = client.get(f"/chat-services/{custom_service}/skills").json["data"]
    assert {row["id"] for row in explicit_index} == {explicit_best["id"], custom_binding["id"]}

    tool_service = _create_service(client, f"tool-skill-{uuid4().hex[:8]}")
    tool_binding = client.post(
        f"/chat-services/{tool_service}/skills/upload",
        data={
            "file": (_zip_custom_tool_skill(), "calculator-tool-auto.zip"),
            "display_name": "Calculator Tool Auto",
            "save_to_assets": "false",
        },
        content_type="multipart/form-data",
    ).json["data"]

    models = [
        _SkillAcceptanceLLM(
            expected_skill_id=auto_best["id"],
            expected_path="SKILL.md",
            expected_text="Best Minds",
        ),
        _SkillAcceptanceLLM(
            expected_skill_id=custom_binding["id"],
            expected_path="scripts/lookup.py",
            expected_text="calculator-script-loaded",
        ),
        _SkillAcceptanceLLM(
            expected_skill_id=tool_binding["id"],
            expected_path="references/tool-contract.md",
            expected_text="calculator-script-loaded",
        ),
    ]
    model_iter = iter(models)
    monkeypatch.setattr(
        LanguageModelService,
        "load_language_model",
        lambda self, model_config: next(model_iter),
    )
    monkeypatch.setattr(
        ConversationService,
        "_generate_conversation_name_and_update",
        lambda *args, **kwargs: None,
    )

    auto_body = _debug(client, auto_service, "请用 Best Minds 方法回答这个问题")
    assert models[0]._calls == 2
    explicit_body = _debug(client, custom_service, "请使用计算 Skill 的工具资料")
    tool_body = _debug(client, tool_service, "请读取工具契约并返回结果")

    assert "Best Minds" in models[0]._system_prompt
    assert "LangChain MCP Helper" in models[0]._system_prompt
    assert "Best Minds" not in models[1]._system_prompt
    assert "Calculator Tool Skill" in models[1]._system_prompt
    assert "Calculator Tool Auto" in models[2]._system_prompt
    assert "read_skill_file" in auto_body
    assert '"status": "used"' in auto_body
    assert '"skill_name": "Calculator Tool Skill"' in explicit_body
    assert "scripts/lookup.py" in explicit_body
    assert "references/tool-contract.md" in tool_body

    # 已保存的调试历史也必须恢复 Skill 名称，不能退回显示为 SKILL.md。
    history = client.get(
        f"/chat-services/{custom_service}/conversations/messages?current_page=1&page_size=20"
    )
    assert history.json["code"] == "success"
    stored_skill_usage = history.json["data"]["list"][0]["agent_thoughts"][1]["skill_usage"]
    assert stored_skill_usage["skill_name"] == "Calculator Tool Skill"

    # 再用真实 LangChain create_agent 跑一轮，确认不是只有接口层能调用，
    # 受限的 read_skill_file 也能完成标准 tool-call -> ToolMessage -> final answer 循环。
    chain_model = _SkillAcceptanceLLM(
        expected_skill_id=custom_binding["id"],
        expected_path="scripts/lookup.py",
        expected_text="calculator-script-loaded",
    )
    chain = create_agent(
        model=chain_model,
        tools=explicit_runtime_tools,
        checkpointer=InMemorySaver(),
    )
    chain_events = list(chain.stream(
        {"messages": [("user", "请通过工具读取计算脚本")]},
        config={"configurable": {"thread_id": str(uuid4())}},
        stream_mode=["updates"],
        version="v2",
    ))
    assert chain_model._calls == 2
    assert any(
        isinstance(message, ToolMessage) and "calculator-script-loaded" in str(message.content)
        for event in chain_events
        for payload in (event.get("data") or {},)
        for update in payload.values()
        if isinstance(update, dict)
        for message in update.get("messages", [])
    )

    # 对照 FuFan-OpenClaw：读取 Skill 后继续执行 Skill 指定的原子工具，
    # 而不是停留在“能读取 SKILL.md”。
    def skill_calculator() -> str:
        return "calculator-executed"

    skill_tool_chain_model = _SkillThenToolLLM(
        expected_skill_id=custom_binding["id"],
        expected_path="SKILL.md",
        expected_text="Calculator Tool Skill",
    )
    skill_tool_chain = create_agent(
        model=skill_tool_chain_model,
        tools=explicit_runtime_tools + [StructuredTool.from_function(
            func=skill_calculator,
            name="skill_calculator",
            description="Skill 要求的确定性计算工具",
        )],
        checkpointer=InMemorySaver(),
    )
    skill_tool_events = list(skill_tool_chain.stream(
        {"messages": [("user", "请按计算 Skill 执行并调用工具")]},
        config={"configurable": {"thread_id": str(uuid4())}},
        stream_mode=["updates"],
        version="v2",
    ))
    tool_messages = [
        message
        for event in skill_tool_events
        for payload in (event.get("data") or {},)
        for update in payload.values()
        if isinstance(update, dict)
        for message in update.get("messages", [])
        if isinstance(message, ToolMessage)
    ]
    assert [message.name for message in tool_messages] == ["read_skill_file", "skill_calculator"]
    assert "calculator-executed" in str(tool_messages[-1].content)

    # 再走 Babel 自己的 AgentRuntime 适配层，确认不是只在裸 create_agent 中成立。
    native_model = _SkillThenToolLLM(
        expected_skill_id=custom_binding["id"],
        expected_path="SKILL.md",
        expected_text="Calculator Tool Skill",
    )
    native_agent = NativeAgentRuntime(
        llm=native_model,
        agent_config=AgentConfig(
            user_id=test_account.id,
            invoke_from=InvokeFrom.DEBUGGER,
            thread_id=str(uuid4()),
            skill_index=explicit_runtime_index,
            tools=explicit_runtime_tools + [StructuredTool.from_function(
                func=skill_calculator,
                name="skill_calculator",
                description="Skill 要求的确定性计算工具",
            )],
            checkpointer=InMemorySaver(),
        ),
    )
    native_events = list(native_agent.stream({
        "messages": [HumanMessage(content="请按计算 Skill 执行并调用工具")],
    }))
    native_skill_actions = [
        event for event in native_events
        if event.event == QueueEvent.AGENT_ACTION and event.tool == "read_skill_file"
    ]
    native_tool_actions = [
        event for event in native_events
        if event.event == QueueEvent.AGENT_ACTION and event.tool == "skill_calculator"
    ]
    assert native_skill_actions and native_skill_actions[0].skill_usage["status"] == "used"
    assert native_skill_actions[0].skill_usage["skill_name"] == "Calculator Tool Skill"
    assert native_tool_actions and "calculator-executed" in native_tool_actions[0].observation
