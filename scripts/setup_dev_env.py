"""Create the local Compose and agentic_chat environment files."""

import argparse
import os
import re
import secrets
from datetime import timedelta
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory

from dotenv import dotenv_values, set_key

ROOT_DIR = Path(__file__).resolve().parents[1]
COMPOSE_ENV = ROOT_DIR / ".env"
CHAT_ENV = ROOT_DIR / "src/agentic_platform/agent/agentic_chat/.env"
KEY_PLACEHOLDER = "REPLACE_WITH_LOCAL_LITELLM_KEY"


def read_key(path: Path, variable: str) -> str | None:
    if not path.exists() and not path.is_symlink():
        return None
    with path.open(encoding="utf-8") as env_file:
        key = dotenv_values(stream=env_file, interpolate=False).get(variable)
    if not key or key == KEY_PLACEHOLDER:
        raise ValueError(f"Set {variable} in {path.relative_to(ROOT_DIR)} and rerun setup.")
    return key


def create_env(path: Path, key: str) -> None:
    if not re.fullmatch(r"[A-Za-z0-9._~+/=-]+", key):
        raise ValueError("The existing LiteLLM key cannot be copied as a plain .env value.")

    template = path.with_name("env.example").read_text(encoding="utf-8")
    if KEY_PLACEHOLDER not in template:
        raise ValueError(f"Missing key placeholder in {path.with_name('env.example').relative_to(ROOT_DIR)}.")

    # Publish a complete, owner-only file without replacing an existing one.
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent) as env_file:
        env_file.write(template.replace(KEY_PLACEHOLDER, key))
        env_file.flush()
        try:
            os.link(env_file.name, path)
        except FileExistsError:
            return
    print(f"Created {path.relative_to(ROOT_DIR)}")


def setup() -> None:
    compose_key = read_key(COMPOSE_ENV, "LITELLM_MASTER_KEY")
    chat_key = read_key(CHAT_ENV, "LITELLM_KEY")

    if compose_key is None:
        create_env(COMPOSE_ENV, chat_key or f"sk-{secrets.token_hex(32)}")
        # Another setup process may have created the root file first.
        compose_key = read_key(COMPOSE_ENV, "LITELLM_MASTER_KEY")
        if compose_key is None:
            raise ValueError("The root .env disappeared during setup. Rerun setup.")

    if chat_key is None:
        create_env(CHAT_ENV, compose_key)
        chat_key = read_key(CHAT_ENV, "LITELLM_KEY")

    if compose_key != chat_key:
        raise ValueError("Set LITELLM_KEY in the agentic_chat .env to match LITELLM_MASTER_KEY in the root .env.")

    print("Local environment files are ready.")


def refresh_bedrock_token() -> None:
    from aws_bedrock_token_generator import provide_token
    from botocore.exceptions import BotoCoreError, ClientError

    region = os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION")
    if not region:
        raise ValueError("Set AWS_REGION to the region LiteLLM should use for Bedrock.")
    if COMPOSE_ENV.is_symlink():
        raise ValueError("Use a regular root .env file to store the Bedrock token.")

    try:
        token = provide_token(region=region, expiry=timedelta(hours=1))
    except (BotoCoreError, ClientError, OSError, RuntimeError, ValueError):
        raise ValueError("Could not generate a Bedrock token. Check the AWS profile, session, and region.") from None

    # Publish the token and its matching region together after both updates succeed.
    with TemporaryDirectory(dir=COMPOSE_ENV.parent) as staging_dir:
        staged_env = Path(staging_dir) / ".env"
        staged_env.write_bytes(COMPOSE_ENV.read_bytes())
        set_key(staged_env, "AWS_BEARER_TOKEN_BEDROCK", token)
        set_key(staged_env, "AWS_REGION_NAME", region)
        staged_env.chmod(0o600)
        staged_env.replace(COMPOSE_ENV)

    print("Updated the short-lived Bedrock token and region in the root .env.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--with-bedrock", action="store_true", help="Generate a short-lived Bedrock token")
    args = parser.parse_args()
    try:
        setup()
        if args.with_bedrock:
            refresh_bedrock_token()
    except (OSError, ValueError) as error:
        raise SystemExit(f"Local environment setup failed: {error}") from None
