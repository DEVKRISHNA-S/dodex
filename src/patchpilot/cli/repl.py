import sys
from pathlib import Path

from patchpilot.llm_client import LLMClient
from patchpilot.agent.loop import AgentLoop, AgentLoopError
from patchpilot.cli.agent_tools import build_default_registry
from patchpilot.cli.chat_session import ChatSession
from patchpilot.cli.banner import render_banner, HELP_TEXT


def run_repl(workspace: str, provider: str, model: str, api_key: str | None, base_url: str | None, max_steps: int):
    workspace_path = Path(workspace).resolve()

    if not workspace_path.is_dir():
        print(f"Error: '{workspace_path}' is not a valid directory", file=sys.stderr)
        return 1

    try:
        llm_client = LLMClient(provider=provider, model=model, api_key=api_key, base_url=base_url)
    except ValueError as exc:
        print(f"Setup error: {exc}", file=sys.stderr)
        return 1

    registry = build_default_registry(workspace_path)
    agent_loop = AgentLoop(llm_client, registry, max_steps=max_steps, max_retries=2)
    session = ChatSession(agent_loop)

    print(render_banner(model_name=llm_client.model, provider=llm_client.provider, workspace=str(workspace_path)))

    while True:
        try:
            user_input = input("\npatchpilot> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0

        if not user_input:
            continue

        if user_input == "/exit":
            return 0
        if user_input == "/help":
            print(HELP_TEXT)
            continue
        if user_input == "/tools":
            print("\n".join(f"- {name}" for name in registry.list_tools()))
            continue
        if user_input == "/history":
            print(session.history_text())
            continue
        if user_input == "/clear":
            session.clear()
            print("Conversation cleared.")
            continue

        print()
        try:
            reply = session.send(user_input)
            print(reply)
        except AgentLoopError as exc:
            print(f"Agent error: {exc}", file=sys.stderr)