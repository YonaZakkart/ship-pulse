"""Create a private local seed if needed, then display only the public agent address."""

import argparse
import os
import secrets
from pathlib import Path

from dotenv import dotenv_values
from uagents_core.identity import Identity

from shippulse.settings import Settings


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--create-seed", action="store_true")
    args = parser.parse_args()
    path = Path(".env")
    if args.create_seed:
        current = os.environ.get("AGENT_SEED_PHRASE") or dotenv_values(path).get(
            "AGENT_SEED_PHRASE"
        )
        if not current:
            values = dotenv_values(path)
            if "AGENT_SEED_PHRASE" in values:
                raise SystemExit("AGENT_SEED_PHRASE is empty; set it privately in .env.")
            prefix = "\n" if path.exists() and path.stat().st_size else ""
            with path.open("a", encoding="utf-8") as file:
                file.write(f"{prefix}AGENT_SEED_PHRASE={secrets.token_urlsafe(48)}\n")
            path.chmod(0o600)
            print("Private seed created in .env. Copy it to Render without sharing it in chat.")
        else:
            print("Existing identity preserved.")
    settings = Settings()
    identity = Identity.from_seed(settings.agent_seed_phrase.get_secret_value(), 0)
    print(f"Public agent address: {identity.address}")


if __name__ == "__main__":
    main()
