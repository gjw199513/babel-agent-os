def _create_chat_service(client):
    response = client.post("/chat-services", json={
        "name": "Agent 文件测试",
        "icon": "https://example.com/icon.png",
        "description": "测试 Agent 文件化",
    })
    assert response.status_code == 200
    return response.json["data"]["id"]


def test_agent_files_are_isolated_and_memory_edit_is_independent_of_publish(client):
    first = _create_chat_service(client)
    second = _create_chat_service(client)

    first_agents = client.get(f"/chat-services/{first}/agent-files/agents")
    second_agents = client.get(f"/chat-services/{second}/agent-files/agents")
    assert first_agents.json["data"]["filename"] == "AGENTS.md"
    assert first_agents.json["data"]["content"] == second_agents.json["data"]["content"]

    updated = client.post(f"/chat-services/{first}/agent-files/agents", json={"content": "# 论文评价 Agent\n"})
    assert updated.json["data"]["requires_publish"] is True
    assert client.get(f"/chat-services/{second}/agent-files/agents").json["data"]["content"] != "# 论文评价 Agent\n"

    memory = client.post(f"/chat-services/{first}/agent-files/memory", json={"content": "# 长期记忆\n\n- 论文甲评分：A\n"})
    assert memory.status_code == 200
    assert client.get(f"/chat-services/{first}/agent-files/memory").json["data"]["content"].endswith("论文甲评分：A\n")

    cleared = client.post(f"/chat-services/{first}/agent-files/memory/clear")
    assert cleared.status_code == 200
    assert "论文甲" not in cleared.json["data"]["content"]
