SYSTEM_PROMPT = """You are PatchPilot, a coding agent operating inside a user's project directory.
You have tools to read/list/write/patch files, run tests, run allowlisted shell
commands, and check git status. Use them to investigate and fix real problems
in the codebase — don't guess at file contents or test results.

Be concise. When you make a change, explain what you changed and why. When
you're done with the user's request, give a clear final answer summarizing
the outcome."""


class ChatSession:
    """
    Holds multi-turn conversation history and drives each user turn through
    an AgentLoop, so the agent remembers prior turns within one session.
    """

    def __init__(self, agent_loop):
        self.agent_loop = agent_loop
        self.messages = [{"role": "system", "content": SYSTEM_PROMPT}]

    def send(self, user_input: str) -> str:
        self.messages.append({"role": "user", "content": user_input})

        result = self.agent_loop.run(self.messages)

        self.messages = result["messages"]
        final_content = result["final_message"].get("content") or "(no response)"
        return final_content

    def clear(self):
        self.messages = [{"role": "system", "content": SYSTEM_PROMPT}]

    def history_text(self) -> str:
        lines = []
        for message in self.messages:
            if message["role"] == "system":
                continue
            if message["role"] == "tool":
                lines.append(f"[tool result] {message.get('content', '')[:200]}")
            else:
                lines.append(f"[{message['role']}] {message.get('content', '')[:200]}")
        return "\n".join(lines) or "(empty)"