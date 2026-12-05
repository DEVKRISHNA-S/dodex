from patchpilot.tools.base import Tool, ToolResult
from patchpilot.tools.file_reader import FileReader
from patchpilot.tools.file_editor import FileEditor
from patchpilot.tools.terminal import Terminal
from patchpilot.tools.git_tools import GitTools


class ReadFileTool(Tool):
    name = "read_file"
    description = "Read a file's contents from the workspace."

    def __init__(self, file_reader: FileReader):
        self.file_reader = file_reader

    def get_schema(self):
        return {
            "name": self.name,
            "description": self.description,
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string", "description": "Relative file path"}},
                "required": ["path"],
            },
        }

    def run(self, path):
        content = self.file_reader.read_file(path)
        return ToolResult(success=True, output=content)


class ListFilesTool(Tool):
    name = "list_files"
    description = "List files in a directory within the workspace."

    def __init__(self, file_reader: FileReader):
        self.file_reader = file_reader

    def get_schema(self):
        return {
            "name": self.name,
            "description": self.description,
            "parameters": {
                "type": "object",
                "properties": {"directory": {"type": "string", "description": "Relative directory, default '.'"}},
                "required": [],
            },
        }

    def run(self, directory="."):
        files = self.file_reader.list_files(directory)
        return ToolResult(success=True, output="\n".join(files))


class WriteFileTool(Tool):
    name = "write_file"
    description = "Write (overwrite) a file's full contents in the workspace."

    def __init__(self, file_editor: FileEditor):
        self.file_editor = file_editor

    def get_schema(self):
        return {
            "name": self.name,
            "description": self.description,
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "content": {"type": "string", "description": "Full new file content"},
                },
                "required": ["path", "content"],
            },
        }

    def run(self, path, content):
        message = self.file_editor.write_file(path, content, overwrite=True)
        return ToolResult(success=True, output=message)


class PatchFileTool(Tool):
    name = "patch_file"
    description = "Replace one exact occurrence of old_text with new_text in a file."

    def __init__(self, file_editor: FileEditor):
        self.file_editor = file_editor

    def get_schema(self):
        return {
            "name": self.name,
            "description": self.description,
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "old_text": {"type": "string"},
                    "new_text": {"type": "string"},
                },
                "required": ["path", "old_text", "new_text"],
            },
        }

    def run(self, path, old_text, new_text):
        message = self.file_editor.edit_file(path, old_text, new_text)
        return ToolResult(success=True, output=message)


class RunTestsTool(Tool):
    name = "run_tests"
    description = "Run pytest in the workspace, optionally scoped to a target file/node id."

    def __init__(self, terminal: Terminal):
        self.terminal = terminal

    def get_schema(self):
        return {
            "name": self.name,
            "description": self.description,
            "parameters": {
                "type": "object",
                "properties": {"target": {"type": "string", "description": "e.g. tests/test_x.py, or empty for all"}},
                "required": [],
            },
        }

    def run(self, target=""):
        command = ["pytest", "-v"] + ([target] if target else [])
        result = self.terminal.execute(command)
        output = result["stdout"] + "\n" + result["stderr"]
        return ToolResult(success=result["return_code"] == 0, output=output[:4000])


class RunShellTool(Tool):
    name = "run_shell"
    description = "Run an allowlisted shell command (pytest, uv, git read-only ops) in the workspace."

    def __init__(self, terminal: Terminal):
        self.terminal = terminal

    def get_schema(self):
        return {
            "name": self.name,
            "description": self.description,
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Command as a list of args, e.g. ['git', 'status']",
                    }
                },
                "required": ["command"],
            },
        }

    def run(self, command):
        try:
            result = self.terminal.execute(command)
            output = result["stdout"] + "\n" + result["stderr"]
            return ToolResult(success=result["return_code"] == 0, output=output[:4000])
        except PermissionError as exc:
            return ToolResult(success=False, error=str(exc))


class GitStatusTool(Tool):
    name = "git_status"
    description = "Show git status of the workspace."

    def __init__(self, git_tools: GitTools):
        self.git_tools = git_tools

    def get_schema(self):
        return {
            "name": self.name,
            "description": self.description,
            "parameters": {"type": "object", "properties": {}, "required": []},
        }

    def run(self):
        return ToolResult(success=True, output=self.git_tools.status())


def build_default_registry(workspace_root):
    from patchpilot.tools.registry import ToolRegistry

    file_reader = FileReader(workspace_root)
    file_editor = FileEditor(workspace_root)
    terminal = Terminal(workspace_root)

    registry = ToolRegistry()
    registry.register(ReadFileTool(file_reader))
    registry.register(ListFilesTool(file_reader))
    registry.register(WriteFileTool(file_editor))
    registry.register(PatchFileTool(file_editor))
    registry.register(RunTestsTool(terminal))
    registry.register(RunShellTool(terminal))

    try:
        git_tools = GitTools(workspace_root)
        registry.register(GitStatusTool(git_tools))
    except (ValueError, RuntimeError):
        pass  # not a git repo; skip git tooling silently

    return registry