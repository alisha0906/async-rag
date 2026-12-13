from types import SimpleNamespace

from app import rag


def doc(text, page, source="a.pdf"):
    return SimpleNamespace(page_content=text, metadata={"page_label": page, "source": source})


class FakeStore:
    def similarity_search(self, query, k):
        assert k == rag.get_settings().top_k
        return [doc("Lungs exchange gas.", "5"), doc("Alveoli are tiny sacs.", "6")]


class FakeLLM:
    def __init__(self):
        self.messages = None
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, model, messages):
        self.messages = messages
        msg = SimpleNamespace(content="Gas exchange (page 5)")
        return SimpleNamespace(choices=[SimpleNamespace(message=msg)])


def test_answer_query_puts_context_in_prompt_and_returns_sources(monkeypatch):
    llm = FakeLLM()
    monkeypatch.setattr(rag, "get_vector_store", lambda: FakeStore())
    monkeypatch.setattr(rag, "get_llm", lambda: llm)

    out = rag.answer_query("What do lungs do?")

    assert out["answer"] == "Gas exchange (page 5)"
    assert [s["page"] for s in out["sources"]] == ["5", "6"]
    system = llm.messages[0]["content"]
    assert "Lungs exchange gas." in system and "[page 5" in system
    assert llm.messages[1] == {"role": "user", "content": "What do lungs do?"}
