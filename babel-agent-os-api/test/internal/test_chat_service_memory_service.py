from internal.service.chat_service_memory_service import MarkdownMemoryBackend, MemoryOperation


def test_markdown_memory_operations_are_idempotent_and_replace_by_key():
    initial = "# 长期记忆\n\n"
    updated, operations = MarkdownMemoryBackend._apply(
        initial,
        [MemoryOperation(action="upsert", key="user.name", content="用户希望称呼为小王", category="preference")],
    )
    assert "小王" in updated
    assert operations[0]["key"] == "user.name"

    replaced, _ = MarkdownMemoryBackend._apply(
        updated,
        [MemoryOperation(action="upsert", key="user.name", content="用户希望称呼为王老师", category="preference")],
    )
    assert "小王" not in replaced
    assert replaced.count("memory:user.name") == 1

    deleted, _ = MarkdownMemoryBackend._apply(
        replaced,
        [MemoryOperation(action="delete", key="user.name")],
    )
    assert "王老师" not in deleted


def test_markdown_memory_noop_keeps_content():
    content = "# 长期记忆\n\n- 已确认结论 <!-- memory:decision-1 -->\n"
    updated, operations = MarkdownMemoryBackend._apply(
        content,
        [MemoryOperation(action="no-op")],
    )
    assert updated == content
    assert operations == []
