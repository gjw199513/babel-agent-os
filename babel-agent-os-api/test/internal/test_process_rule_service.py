from internal.service.process_rule_service import RecursiveTextSplitter


def test_recursive_splitter_keeps_text_after_final_separator():
    splitter = RecursiveTextSplitter(
        chunk_size=100,
        chunk_overlap=0,
        separators=[r"\n\n", ""],
    )

    chunks = splitter.split_text("first\n\nsecond")

    assert "second" in "".join(chunks)
    assert "".join(chunks).replace(" ", "") == "first\n\nsecond"
