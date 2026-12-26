"""
Phase 3 – RAG Process Manager
==============================
Responsible for:
  1. Allocating a free TCP port for the uploaded RAG process.
  2. Installing an isolated venv for the uploaded project.
  3. Launching the RAG as a subprocess (no shell=True, no import of user code).
  4. Polling a health-check URL until the process is "ready".
  5. Sending SIGTERM / SIGKILL to stop the process.

Security rules enforced here:
  - shell=False always.
  - Scrubbed environment: only PATH, SystemRoot, SYSTEMDRIVE, TEMP, TMP forwarded.
  - No user environment variables leaked.
  - RAGLENS_PORT injected so uploaded RAGs can bind the right port.
  - CPU/RAM resource limits: NOT applied here (Windows lacks resource.setrlimit).
    If running on Linux/macOS these could be added per-process.
"""
from __future__ import annotations

import logging
import os
import platform
import shutil
import socket
import subprocess
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import sys
import httpx

logger = logging.getLogger("raglens.process_manager")

# How long to wait for the process to report healthy
HEALTH_CHECK_TIMEOUT = 120  # seconds
HEALTH_CHECK_INTERVAL = 2   # seconds

# Where extracted RAG directories live
UPLOADS_BASE = Path(os.environ.get("RAGLENS_UPLOADS_DIR", "uploads"))

# ------------------------------------------------------------------ helpers

def _find_free_port() -> int:
    """Bind to port 0, read assigned port, release socket."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]

def _safe_env() -> dict:
    """Return a minimal, scrubbed environment dict (no secrets from the host)."""
    env: dict = {}
    for key in ("PATH", "SystemRoot", "SYSTEMDRIVE", "TEMP", "TMP",
                 "HOME", "USERPROFILE", "TMPDIR"):
        if os.environ.get(key):
            env[key] = os.environ[key]
    return env

def _venv_python(venv_path: Path) -> Path:
    """Return the Python executable inside an isolated venv."""
    venv_p = Path(venv_path)
    if platform.system() == "Windows":
        return venv_p / "Scripts" / "python.exe"
    return venv_p / "bin" / "python"

def _venv_pip(venv_path: Path) -> Path:
    venv_p = Path(venv_path)
    if platform.system() == "Windows":
        return venv_p / "Scripts" / "pip.exe"
    return venv_p / "bin" / "pip"

def _find_executable(venv_path: Path, exe_name: str) -> Path:
    """Return an executable inside the isolated venv or fallback to system path."""
    venv_p = Path(venv_path)
    bin_dir = venv_p / ("Scripts" if platform.system() == "Windows" else "bin")
    if platform.system() == "Windows":
        cand = bin_dir / f"{exe_name}.exe"
        if cand.exists():
            return cand
    cand = bin_dir / exe_name
    if cand.exists():
        return cand
    system = shutil.which(exe_name)
    if system:
        return Path(system)
    return Path(exe_name)

# ------------------------------------------------------------------ manager

class ProcessManager:
    """
    Manages the lifecycle of one uploaded RAG process per project.
    All state is persisted to the DB via the caller (api/processes.py).
    This class is stateless: each method takes / returns data, never stores.
    """

    # ------------------------------------------------------------------
    # STEP 1: Create isolated venv and install requirements
    # ------------------------------------------------------------------
    def prepare(
        self,
        project_id: str,
        extracted_path: str,
    ) -> tuple[Path, str, str | None]:
        """
        Create an isolated venv at <extracted_path>/.raglens_venv using the active
        RAGLens Python interpreter (sys.executable) and run pip install -r requirements.txt.

        Returns: (venv_path, install_log, error_message)
        error_message is None on success.
        """
        extracted = Path(extracted_path)
        venv_path = extracted / ".raglens_venv"

        install_log_lines: list[str] = []
        error_message: str | None = None

        try:
            # ---- Create venv (uses active Python 3.12 interpreter) ----
            logger.info(f"[{project_id}] Creating isolated venv at {venv_path} using {sys.executable}")
            result = subprocess.run(
                [sys.executable, "-m", "venv", str(venv_path)],
                capture_output=True, text=True, timeout=60, shell=False,
            )
            install_log_lines.append("=== venv creation ===")
            install_log_lines.append(result.stdout or "")
            if result.returncode != 0:
                error_message = f"venv creation failed: {result.stderr[:500]}"
                return venv_path, "\n".join(install_log_lines), error_message

            # ---- pip install (if requirements.txt present) ----
            req_file = extracted / "requirements.txt"
            if req_file.exists():
                logger.info(f"[{project_id}] Installing requirements from {req_file}")
                pip_exe = str(_venv_pip(venv_path))
                pip_result = subprocess.run(
                    [pip_exe, "install", "-r", str(req_file), "--no-cache-dir"],
                    capture_output=True, text=True, timeout=300, shell=False,
                    env=_safe_env(),
                )
                install_log_lines.append("\n=== pip install ===")
                install_log_lines.append(pip_result.stdout[-3000:] if pip_result.stdout else "")
                if pip_result.returncode != 0:
                    stderr = pip_result.stderr[-1000:]
                    error_message = f"pip install failed (exit {pip_result.returncode}): {stderr}"
                    install_log_lines.append(f"STDERR: {stderr}")
            else:
                install_log_lines.append("No requirements.txt found — skipping pip install.")
                logger.info(f"[{project_id}] No requirements.txt found")

        except subprocess.TimeoutExpired:
            error_message = "venv/pip install timed out."
        except Exception as exc:
            error_message = f"Unexpected error during prepare: {exc}"
            logger.exception(f"[{project_id}] prepare failed")

        return venv_path, "\n".join(install_log_lines), error_message

    # ------------------------------------------------------------------
    # STEP 2: Detect the RAG entrypoint and start the process
    # ------------------------------------------------------------------
    def detect_entrypoint(
        self,
        extracted_path: str,
        framework: Optional[str] = None,
        entry_point: Optional[str] = None,
    ) -> tuple[str | None, str | None]:
        """
        Attempt to detect a conventional backend entrypoint to start.

        Returns: (command_str, error_message)
        command_str is e.g. "uvicorn app.main:app --host 127.0.0.1 --port {PORT}"
        or "streamlit run main.py --server.address 127.0.0.1 --server.port {PORT}"
        Returns (None, reason) if no entrypoint can be found.
        """
        root = Path(extracted_path)

        # 1. Look for a raglens.yaml config first (explicit override)
        cfg_file = root / "raglens.yaml"
        if cfg_file.exists():
            try:
                import yaml  # optional dep
                with open(cfg_file) as f:
                    cfg = yaml.safe_load(f)
                start_cmd = cfg.get("start_command")
                if start_cmd:
                    return start_cmd, None
            except Exception:
                pass

        # 2. Check for Streamlit framework or Streamlit patterns
        is_streamlit = (
            framework == "streamlit" or
            (entry_point and "streamlit" in (framework or "").lower())
        )
        if is_streamlit:
            if entry_point and (root / entry_point).exists():
                return f"streamlit run {entry_point} --server.address 127.0.0.1 --server.port {{PORT}}", None
            streamlit_candidates = ["main.py", "app.py", "streamlit_app.py", "src/main.py", "src/app.py"]
            for cand in streamlit_candidates:
                if (root / cand).exists():
                    return f"streamlit run {cand} --server.address 127.0.0.1 --server.port {{PORT}}", None
            return None, (
                "Could not auto-detect a Streamlit entrypoint file (e.g. main.py). "
                "Create a raglens.yaml at the root with: start_command: 'streamlit run your_script.py --server.address 127.0.0.1 --server.port {PORT}'"
            )

        # 3. Check for specific entry_point from analysis
        if entry_point and (root / entry_point).exists():
            if framework in ("fastapi", "asgi"):
                mod_name = entry_point.replace("/", ".").replace("\\", ".").rstrip(".py")
                return f"uvicorn {mod_name}:app", None
            elif framework in ("flask", "wsgi"):
                return f"python {entry_point}", None

        # 4. Scan for common patterns
        candidates = [
            (root / "backend" / "app" / "main.py", "uvicorn backend.app.main:app"),
            (root / "app" / "main.py",             "uvicorn app.main:app"),
            (root / "main.py",                     "uvicorn main:app"),
            (root / "server.py",                   "python server.py"),
            (root / "app.py",                      "python app.py"),
            (root / "backend" / "main.py",         "uvicorn backend.main:app"),
            (root / "src" / "main.py",             "uvicorn src.main:app"),
        ]
        for path, cmd_template in candidates:
            if path.exists():
                return cmd_template, None

        return None, (
            "Could not auto-detect an entrypoint. "
            "Create a raglens.yaml at the root with: start_command: 'uvicorn your.module:app' "
            "and re-upload the project."
        )

    def start(
        self,
        project_id: str,
        extracted_path: str,
        venv_path: str,
        port: int,
        log_path: str,
        start_command_override: Optional[str] = None,
        framework: Optional[str] = None,
        entry_point: Optional[str] = None,
    ) -> tuple[int | None, str | None]:
        """
        Launch the RAG subprocess.

        Returns: (pid, error_message)
        pid is None if launch failed.
        """
        extracted = Path(extracted_path)
        venv = Path(venv_path)
        python_exe = str(_venv_python(venv))

        # Determine the command to run
        if start_command_override:
            raw_cmd = start_command_override
        else:
            raw_cmd, err = self.detect_entrypoint(extracted_path, framework=framework, entry_point=entry_point)
            if err:
                return None, err

        # Inject port into command template
        cmd_str = raw_cmd.replace("{PORT}", str(port))

        # Split command into argv (no shell=True)
        # Support simple space-split (no globbing/pipe/redirect)
        if cmd_str.startswith("streamlit "):
            argv = cmd_str.split()
            argv[0] = str(_find_executable(venv, "streamlit"))
        elif cmd_str.startswith("uvicorn "):
            argv = cmd_str.split()
            # Ensure --host and --port are set
            if "--host" not in argv:
                argv += ["--host", "127.0.0.1"]
            if "--port" not in argv:
                argv += ["--port", str(port)]
            argv[0] = str(_find_executable(venv, "uvicorn"))
        elif cmd_str.startswith("python "):
            argv = cmd_str.split()
            argv[0] = python_exe
        else:
            argv = cmd_str.split()

        # Build safe environment
        env = _safe_env()
        env["RAGLENS_PORT"] = str(port)
        env["PORT"] = str(port)
        env["PYTHONPATH"] = str(extracted)

        log_file = open(log_path, "w", encoding="utf-8", errors="replace")

        try:
            logger.info(f"[{project_id}] Launching: {argv} in {extracted}")
            proc = subprocess.Popen(
                argv,
                cwd=str(extracted),
                env=env,
                stdout=log_file,
                stderr=subprocess.STDOUT,
                shell=False,
            )
            return proc.pid, None
        except FileNotFoundError as e:
            return None, f"Executable not found: {e}"
        except PermissionError as e:
            return None, f"Permission denied starting process: {e}"
        except Exception as e:
            logger.exception(f"[{project_id}] start failed")
            return None, f"Failed to start process: {e}"

    # ------------------------------------------------------------------
    # STEP 3: Wait for the process to report healthy
    # ------------------------------------------------------------------
    def wait_for_ready(
        self,
        project_id: str,
        port: int,
        health_path: str = "/health",
        timeout: int = HEALTH_CHECK_TIMEOUT,
    ) -> tuple[bool, str | None]:
        """
        Poll the health check endpoint until it returns 2xx or timeout.
        Does NOT import the user's code.

        Returns: (is_ready, error_message)
        """
        url = f"http://127.0.0.1:{port}{health_path}"
        deadline = time.time() + timeout

        logger.info(f"[{project_id}] Polling health at {url}")
        while time.time() < deadline:
            try:
                with httpx.Client(timeout=5) as client:
                    resp = client.get(url)
                    if resp.status_code < 400:
                        logger.info(f"[{project_id}] RAG is ready (HTTP {resp.status_code})")
                        return True, None
            except (httpx.ConnectError, httpx.TimeoutException):
                pass  # not up yet — keep polling
            except Exception as e:
                logger.warning(f"[{project_id}] health check error: {e}")

            time.sleep(HEALTH_CHECK_INTERVAL)

        return False, (
            f"RAG did not respond at {url} within {timeout}s. "
            "Check the process log for startup errors."
        )

    # ------------------------------------------------------------------
    # STEP 4: Stop the process
    # ------------------------------------------------------------------
    def stop(self, pid: int, project_id: str) -> str | None:
        """
        Send SIGTERM, wait 10s, then SIGKILL if still running.

        Returns error_message or None.
        """
        import signal

        try:
            if platform.system() == "Windows":
                subprocess.run(
                    ["taskkill", "/PID", str(pid), "/T", "/F"],
                    shell=False, capture_output=True, timeout=10
                )
            else:
                os.kill(pid, signal.SIGTERM)
                time.sleep(10)
                try:
                    os.kill(pid, 0)   # still alive?
                    os.kill(pid, signal.SIGKILL)
                    logger.warning(f"[{project_id}] PID {pid} required SIGKILL")
                except ProcessLookupError:
                    pass  # already dead
            return None
        except ProcessLookupError:
            return None  # already gone — that's fine
        except Exception as e:
            return f"Error stopping process {pid}: {e}"


def _find_uvicorn(venv: Path) -> Path:
    """Return uvicorn executable inside isolated venv."""
    if platform.system() == "Windows":
        candidate = venv / "Scripts" / "uvicorn.exe"
    else:
        candidate = venv / "bin" / "uvicorn"
    if candidate.exists():
        return candidate
    # Fall back to system uvicorn
    system = shutil.which("uvicorn")
    if system:
        return Path(system)
    return Path("uvicorn")


# Singleton instance
process_manager = ProcessManager()
