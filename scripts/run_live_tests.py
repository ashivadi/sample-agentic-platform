"""Start local chat dependencies and run live smoke tests or arithmetic evals."""

import argparse
import os
import signal
import subprocess
import sys
import time
from contextlib import contextmanager
from tempfile import TemporaryFile

import httpx
from dotenv import dotenv_values

from setup_dev_env import CHAT_ENV, ROOT_DIR, refresh_bedrock_token, setup


def wait_until_ready(url: str, *, headers=None, process=None) -> None:
    deadline = time.monotonic() + 120
    last_status = "no response"
    with httpx.Client(timeout=2, trust_env=False) as client:
        while time.monotonic() < deadline:
            if process is not None and process.poll() is not None:
                raise RuntimeError(
                    "Chat agent exited during startup. Run make dev agentic_chat to inspect its logs."
                )
            try:
                response = client.get(url, headers=headers)
                if response.status_code == 200:
                    return
                last_status = f"HTTP {response.status_code}"
            except httpx.RequestError:
                last_status = "connection unavailable"
            time.sleep(1)
    raise RuntimeError(f"Timed out waiting for {url} ({last_status}). Check the service logs.")


def run_pytest(base_url: str, test_path: str) -> int:
    test_env = os.environ.copy()
    test_env["AGENTIC_CHAT_BASE_URL"] = base_url
    command = [sys.executable, "-m", "pytest", "-m", "e2e", test_path]
    if test_path == "tests/evals":
        reports = ROOT_DIR / "tests" / "evals" / "reports"
        reports.mkdir(parents=True, exist_ok=True)
        command.extend([
            f"--junitxml={reports / 'evals.xml'}",
            f"--log-file={reports / 'evals.log'}",
            "--log-file-level=INFO",
            "--log-file-mode=w",
        ])
        print(f"Saving eval reports to {reports}", flush=True)
    return subprocess.run(
        command,
        cwd=ROOT_DIR,
        env=test_env,
        check=False,
    ).returncode


@contextmanager
def local_dependencies(with_bedrock: bool):
    print("Checking Docker...", flush=True)
    try:
        subprocess.run(
            ["docker", "info"], check=True, timeout=10,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise RuntimeError("Docker is unavailable. Start Docker Desktop or Docker Engine and retry.") from error

    setup()
    if with_bedrock:
        refresh_bedrock_token()

    running = subprocess.run(
        ["docker", "compose", "ps", "--status", "running", "--services"],
        cwd=ROOT_DIR, check=True, capture_output=True, text=True, timeout=10,
    )
    previously_running = set(running.stdout.split())
    started_services = []
    compose = ["docker", "compose", "up", "-d", "--wait", "--wait-timeout", "120"]
    try:
        # Track each attempted startup so partial failures also receive cleanup.
        started_services.extend(service for service in ("postgres", "redis") if service not in previously_running)
        print("Starting Postgres and Redis...", flush=True)
        subprocess.run([*compose, "postgres", "redis"], cwd=ROOT_DIR, check=True)
        if "litellm" not in previously_running:
            started_services.append("litellm")
        print("Starting LiteLLM...", flush=True)
        recreate = ["--force-recreate"] if with_bedrock else []
        subprocess.run([*compose, "--no-deps", *recreate, "litellm"], cwd=ROOT_DIR, check=True)
        yield
    finally:
        if started_services:
            if previously_running:
                print("Stopping and removing Compose services started for this test...", flush=True)
                subprocess.run(
                    ["docker", "compose", "rm", "--stop", "--force", *reversed(started_services)],
                    cwd=ROOT_DIR, check=True,
                )
            else:
                print("Shutting down the test stack with make dev:deps-stop...", flush=True)
                subprocess.run(["make", "dev:deps-stop"], cwd=ROOT_DIR, check=True)


def run_live_tests(
    port: int, with_bedrock: bool, test_path: str = "tests/e2e/test_agentic_chat_live.py"
) -> int:
    existing_url = os.environ.get("AGENTIC_CHAT_BASE_URL")
    if existing_url:
        if with_bedrock:
            raise ValueError(
                "Temporary key generation configures local Compose. "
                "Unset AGENTIC_CHAT_BASE_URL to manage the local stack, "
                "or omit WITH_BEDROCK_TEMP_API_KEY to test an existing endpoint."
            )
        print(f"Testing the existing agent at {existing_url}", flush=True)
        return run_pytest(existing_url, test_path)

    with local_dependencies(with_bedrock):
        # Match uv --env-file behavior: shell variables take precedence over the file.
        agent_env = os.environ.copy()
        for name, value in dotenv_values(CHAT_ENV).items():
            if value is not None:
                agent_env.setdefault(name, value)

        gateway_url = agent_env.get("LITELLM_API_ENDPOINT", "http://localhost:4000").rstrip("/")
        print("Waiting for LiteLLM readiness...", flush=True)
        wait_until_ready(
            f"{gateway_url}/health/readiness",
            headers={"Authorization": f"Bearer {agent_env['LITELLM_KEY']}"},
        )

        base_url = f"http://localhost:{port}"
        with httpx.Client(timeout=2, trust_env=False) as client:
            try:
                health = client.get(f"{base_url}/health")
                agent_running = health.status_code == 200 and health.json() == {"status": "healthy"}
            except (httpx.RequestError, ValueError):
                agent_running = False

        agent_process = None
        with TemporaryFile() as agent_log:
            try:
                if agent_running:
                    print(f"Reusing the running agent at {base_url}", flush=True)
                else:
                    print(f"Starting the chat agent at {base_url}...", flush=True)
                    # Run Uvicorn directly without reload so there is one process to clean up.
                    agent_process = subprocess.Popen(
                        [
                            sys.executable, "-m", "uvicorn",
                            "agentic_platform.agent.agentic_chat.server:app",
                            "--host", "127.0.0.1", "--port", str(port),
                        ],
                        cwd=ROOT_DIR / "src",
                        env=agent_env,
                        stdout=agent_log,
                        stderr=subprocess.STDOUT,
                    )
                    wait_until_ready(f"{base_url}/health", process=agent_process)

                return run_pytest(base_url, test_path)
            finally:
                if agent_process is not None and agent_process.poll() is None:
                    print("Stopping the chat agent started for this test...", flush=True)
                    agent_process.terminate()
                    try:
                        agent_process.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        agent_process.kill()
                        agent_process.wait()


def handle_termination(signum, frame):
    raise KeyboardInterrupt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--with-bedrock", action="store_true")
    parser.add_argument("--evals", action="store_true", help="Run arithmetic evals instead of the smoke test")
    args = parser.parse_args()
    signal.signal(signal.SIGTERM, handle_termination)
    try:
        test_path = "tests/evals" if args.evals else "tests/e2e/test_agentic_chat_live.py"
        raise SystemExit(run_live_tests(args.port, args.with_bedrock, test_path))
    except KeyboardInterrupt:
        print("Live test interrupted.", file=sys.stderr)
        raise SystemExit(130) from None
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        raise SystemExit(f"Live test setup failed: {error}") from None
