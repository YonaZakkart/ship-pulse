"""Publish only the public demo assets to a static Hugging Face Space."""

import argparse
from pathlib import Path

from huggingface_hub import CommitOperationAdd, HfApi

ASSETS = ("README.md", "index.html", "styles.css", "app.js")
DEMO_DIR = Path(__file__).resolve().parents[1] / "spaces" / "demo"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-id", help="Account/Space; defaults to your-account/ship-pulse")
    args = parser.parse_args()
    api = HfApi()
    identity = api.whoami()
    repo_id = args.repo_id or f"{identity['name']}/ship-pulse"
    for name in ASSETS:
        path = DEMO_DIR / name
        if not path.is_file() or path.is_symlink():
            raise SystemExit(f"Missing or unsafe demo asset: {name}")
    api.create_repo(repo_id, repo_type="space", space_sdk="static", private=False, exist_ok=True)
    info = api.space_info(repo_id)
    if info.sdk != "static":
        raise SystemExit("The existing Space is not static; refusing to change its SDK.")
    api.create_commit(
        repo_id,
        repo_type="space",
        commit_message="feat(demo): publish the bilingual ShipPulse sample report",
        operations=[
            CommitOperationAdd(path_in_repo=name, path_or_fileobj=str(DEMO_DIR / name))
            for name in ASSETS
        ],
    )
    print(f"Published static demo: https://huggingface.co/spaces/{repo_id}")
    host = api.space_info(repo_id).host
    print(f"Live page: {host}")
    print("Sample data only. Live audits and agent integration are not deployed by this script.")


if __name__ == "__main__":
    main()
