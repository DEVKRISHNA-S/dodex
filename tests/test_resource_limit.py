import shutil
import subprocess

import pytest

from patchpilot.tools.docker_terminal import DockerTerminal


def docker_available():
    if shutil.which("docker") is None:
        return False
    try:
        subprocess.run(["docker", "info"], capture_output=True, timeout=5, check=True)
        return True
    except Exception:
        return False


def image_available(image="patchpilot-sandbox"):
    if not docker_available():
        return False
    result = subprocess.run(
        ["docker", "image", "inspect", image], capture_output=True, timeout=10
    )
    return result.returncode == 0


requires_docker = pytest.mark.docker(
    pytest.mark.skipif(
        not image_available(),
        reason="Requires Docker running and the patchpilot-sandbox image built",
    )
)


@requires_docker
def test_memory_limit_kills_process_that_exceeds_it(tmp_path):
    """
    Allocates ~300MB inside a container capped at 100MB. The process
    should be killed by the kernel's OOM killer (non-zero return code),
    not silently succeed.
    """
    test_dir = tmp_path / "tests"
    test_dir.mkdir()
    (test_dir / "test_memory_hog.py").write_text(
        "def test_allocate_too_much():\n"
        "    block = bytearray(300 * 1024 * 1024)\n"  # 300MB
        "    assert len(block) > 0\n",
        encoding="utf-8",
    )

    terminal = DockerTerminal(tmp_path, memory_limit="100m")
    result = terminal.execute(["pytest", "-v", "tests/test_memory_hog.py"])

    # OOM-killed processes return non-zero; they do not pass cleanly.
    assert result["return_code"] != 0


@requires_docker
def test_process_within_memory_limit_succeeds(tmp_path):
    """Sanity check: a small, well-behaved allocation under the limit should pass fine."""
    test_dir = tmp_path / "tests"
    test_dir.mkdir()
    (test_dir / "test_small_alloc.py").write_text(
        "def test_small_allocation():\n"
        "    block = bytearray(10 * 1024 * 1024)\n"  # 10MB
        "    assert len(block) > 0\n",
        encoding="utf-8",
    )

    terminal = DockerTerminal(tmp_path, memory_limit="256m")
    result = terminal.execute(["pytest", "-v", "tests/test_small_alloc.py"])

    assert result["return_code"] == 0


@requires_docker
def test_runaway_process_is_stopped_by_timeout(tmp_path):
    """
    An infinite loop should be killed by the timeout, not hang forever.
    This proves Terminal/DockerTerminal's timeout works even for CPU-bound
    infinite loops, not just slow I/O.
    """
    test_dir = tmp_path / "tests"
    test_dir.mkdir()
    (test_dir / "test_infinite_loop.py").write_text(
        "def test_never_ends():\n"
        "    while True:\n"
        "        pass\n",
        encoding="utf-8",
    )

    terminal = DockerTerminal(tmp_path)
    result = terminal.execute(
        ["pytest", "-v", "tests/test_infinite_loop.py"], timeout=5
    )

    assert result["timed_out"] is True