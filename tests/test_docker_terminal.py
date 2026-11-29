import shutil
import subprocess

import pytest

from patchpilot.tools.docker_terminal import DockerTerminal


def docker_available():
    if shutil.which("docker") is None:
        return False
    try:
        subprocess.run(
            ["docker", "info"], capture_output=True, timeout=5, check=True
        )
        return True
    except Exception:
        return False


def image_available(image="patchpilot-sandbox"):
    if not docker_available():
        return False
    result = subprocess.run(
        ["docker", "image", "inspect", image],
        capture_output=True,
        timeout=10,
    )
    return result.returncode == 0


requires_docker = pytest.mark.docker(
    pytest.mark.skipif(
        not image_available(),
        reason="Requires Docker running and the patchpilot-sandbox image built",
    )
)


@requires_docker
def test_docker_execute_runs_pytest(tmp_path):
    test_dir = tmp_path / "tests"
    test_dir.mkdir()
    (test_dir / "test_sample.py").write_text(
        "def test_ok():\n    assert 1 + 1 == 2\n", encoding="utf-8"
    )

    terminal = DockerTerminal(tmp_path)
    result = terminal.execute(["pytest", "-v", "tests/test_sample.py"])

    assert result["return_code"] == 0
    assert result["timed_out"] is False
    assert "1 passed" in result["stdout"]


@requires_docker
def test_docker_execute_rejects_unauthorized_command(tmp_path):
    terminal = DockerTerminal(tmp_path)

    with pytest.raises(PermissionError):
        terminal.execute(["rm", "-rf", "/"])


@requires_docker
def test_docker_execute_cannot_see_files_outside_workspace(tmp_path, tmp_path_factory):
    secret_dir = tmp_path_factory.mktemp("secret")
    (secret_dir / "secret.txt").write_text("top secret", encoding="utf-8")

    test_dir = tmp_path / "tests"
    test_dir.mkdir()
    (test_dir / "test_isolation.py").write_text(
        "import os\n"
        "def test_cannot_see_outside():\n"
        "    assert not os.path.exists('/secret.txt')\n",
        encoding="utf-8",
    )

    terminal = DockerTerminal(tmp_path)
    result = terminal.execute(["pytest", "-v", "tests/test_isolation.py"])

    assert result["return_code"] == 0


@requires_docker
def test_docker_execute_has_no_network_access(tmp_path):
    test_dir = tmp_path / "tests"
    test_dir.mkdir()
    (test_dir / "test_network.py").write_text(
        "import socket\n"
        "def test_no_network():\n"
        "    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)\n"
        "    sock.settimeout(2)\n"
        "    try:\n"
        "        sock.connect(('8.8.8.8', 53))\n"
        "        connected = True\n"
        "    except OSError:\n"
        "        connected = False\n"
        "    assert connected is False\n",
        encoding="utf-8",
    )

    terminal = DockerTerminal(tmp_path)
    result = terminal.execute(["pytest", "-v", "tests/test_network.py"])

    assert result["return_code"] == 0


@requires_docker
def test_docker_execute_rejects_directory_traversal(tmp_path):
    terminal = DockerTerminal(tmp_path)

    with pytest.raises(PermissionError):
        terminal.execute(["pytest", "--version"], directory="../")