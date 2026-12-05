BUTTERFLY = r"""
  ____         ____
 /. . \       / . .\
/ .-~-.\ \_/ /.-~-. \
\ '._.'.\(_)/.'._.' /
 \. ..-. |=| .-.. ./
  \  `-' |=| `-'  /
   \____/|=|\____/
    /.-..|=|..-.\
   /.`-'./^\.`-'.\
   \____/   \____/


"""

WELCOME_BOX_WIDTH = 60


def render_banner(model_name: str, provider: str, workspace: str) -> str:
    lines = [
        "=" * WELCOME_BOX_WIDTH,
        BUTTERFLY,
        "PatchPilot — your coding agent".center(WELCOME_BOX_WIDTH),
        "=" * WELCOME_BOX_WIDTH,
        f"  workspace : {workspace}",
        f"  provider  : {provider}",
        f"  model     : {model_name}",
        "=" * WELCOME_BOX_WIDTH,
        "Type a task, or /help for commands.",
    ]
    return "\n".join(lines)


HELP_TEXT = """
Commands:
  /help      Show this help message
  /tools     List available tools
  /history   Show this session's conversation so far
  /clear     Clear conversation history (fresh start, same session)
  /exit      Exit PatchPilot
""".strip()