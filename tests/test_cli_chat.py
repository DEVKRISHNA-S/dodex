# tests/test_cli_chat.py
from patchpilot.cli.banner import render_banner, HELP_TEXT
from patchpilot.cli.chat_session import ChatSession


class FakeAgentLoop:
    def __init__(self, responses):
        self.responses = list(responses)

    def run(self, messages):
        final_content = self.responses.pop(0)
        updated = messages + [{"role": "assistant", "content": final_content, "tool_calls": None}]
        return {"final_message": {"content": final_content}, "messages": updated, "steps_used": 1}


def test_render_banner_includes_model_and_workspace():
    banner = render_banner(model_name="llama3", provider="ollama", workspace="/some/path")
    assert "llama3" in banner
    assert "ollama" in banner
    assert "/some/path" in banner


def test_chat_session_tracks_multi_turn_history():
    loop = FakeAgentLoop(["First reply", "Second reply"])
    session = ChatSession(loop)

    reply1 = session.send("fix the bug")
    assert reply1 == "First reply"

    reply2 = session.send("now run the tests")
    assert reply2 == "Second reply"

    assert len(session.messages) == 5  # system + 2x(user+assistant)


def test_chat_session_clear_resets_to_system_only():
    loop = FakeAgentLoop(["reply"])
    session = ChatSession(loop)
    session.send("do something")

    session.clear()

    assert len(session.messages) == 1
    assert session.messages[0]["role"] == "system"


def test_chat_session_history_text_excludes_system():
    loop = FakeAgentLoop(["reply"])
    session = ChatSession(loop)
    session.send("hello")

    text = session.history_text()
    assert "hello" in text
    assert "reply" in text