"""Simulation script to run the Self-Healing Code Reviewer pipeline on mock PR diffs."""

import argparse
import asyncio
import sys
from pathlib import Path

# Add src to python path to import reviewer modules
sys.path.append(str(Path(__file__).parent.parent / "src"))

from reviewer.config import get_settings
from reviewer.database import init_db
from reviewer.vectorstore import StyleGuideStore
from reviewer.agents.graph import process_pull_request

async def main():
    parser = argparse.ArgumentParser(description="Simulate pull request AI code review and test generation.")
    parser.add_argument("--repo", default="JinoPrinx/demo-app", help="Mock repository name")
    parser.add_argument("--pr", type=int, default=1, help="Mock pull request number")
    
    args = parser.parse_args()
    
    print("=" * 60)
    print("  Self-Healing Code Reviewer — Simulation CLI")
    print("=" * 60)
    print(f"Target Repo: {args.repo}")
    print(f"PR Number:   {args.pr}")
    
    # 1. Initialize databases
    print("\n[1/3] Initializing SQLite database schema...")
    await init_db()
    print("Database schema loaded successfully.")
    
    # 2. Seed Chroma Vector DB
    print("\n[2/3] Initializing and seeding Chroma Vector DB style guidelines...")
    store = StyleGuideStore()
    store.seed_default_rules()
    rules = store.get_all_rules()
    print(f"Vector store seeded with {len(rules)} style and security guidelines.")
    
    # 3. Process review graph
    print(f"\n[3/3] Initiating Multi-Agent Review Graph for {args.repo} #{args.pr}...")
    result = await process_pull_request({
        "repo_name": args.repo,
        "pr_number": args.pr
    })
    
    print("\n" + "=" * 60)
    print("  Simulation Results Summary")
    print("=" * 60)
    print(f"Audit PR ID:        {result['pr_id']}")
    print(f"Status:             {result['status']}")
    print(f"Suggestions Found:  {result['suggestions_count']}")
    print(f"Test Suites Built:  {result['tests_count']}")
    print(f"Duration:           {result['duration_ms']:.2f} ms")
    if result["errors"]:
        print(f"Errors encountered: {result['errors']}")
    print("=" * 60)
    print("\nDone! Start the API backend and Next.js dashboard to inspect details.")

if __name__ == "__main__":
    asyncio.run(main())
