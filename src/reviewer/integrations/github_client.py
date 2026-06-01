"""GitHub API integration client supporting live queries and high-fidelity mock sandboxes."""

from __future__ import annotations

import httpx
from typing import Any

from reviewer.config import Settings, get_settings
from reviewer.logging import get_logger
from reviewer.models import ReviewComment

logger = get_logger(__name__)

# High-fidelity mock pull requests and git diffs for sandbox runs
MOCK_PR_DETAILS = {
    "repo_name": "JinoPrinx/self-healing-code-reviewer",
    "pr_number": 12,
    "branch_name": "feature/analytics-reporting",
    "commit_sha": "d6a3f6789e02c982b123d4567890123456789abc",
    "title": "Introduce analytics routes and SQL queries",
    "author": "junior_dev_bob",
}

# Contains:
# 1. pep8 naming violation in src/reviewer/utils.py (def parsePRDiff)
# 2. SQL injection vulnerability in src/reviewer/database.py (f"SELECT * FROM...")
MOCK_PR_DIFF = """diff --git a/src/reviewer/utils.py b/src/reviewer/utils.py
index b123456..c789012 100644
--- a/src/reviewer/utils.py
+++ b/src/reviewer/utils.py
@@ -9,5 +9,8 @@
-def validate_rules(rules):
-    pass
+def parsePRDiff(diff_text):
+    # Parses the git diff file contents
+    files = []
+    return files
diff --git a/src/reviewer/database.py b/src/reviewer/database.py
index e345678..f901234 100644
--- a/src/reviewer/database.py
+++ b/src/reviewer/database.py
@@ -40,6 +40,9 @@
-async def fetch_pr_details(session, pr_id):
-    return await session.get(PullRequestRecord, pr_id)
+async def get_raw_pr(session, repo_name):
+    # Dynamic SQL string concatenation representing security risk
+    query = f"SELECT * FROM pull_requests WHERE repo_name = '{repo_name}'"
+    result = await session.execute(text(query))
+    return result.scalars().all()
"""

MOCK_FILE_CONTENTS = {
    "src/reviewer/utils.py": """\"\"\"Utility functions for reviewing module.\"\"\"

def validate_rules(rules):
    pass

def parsePRDiff(diff_text):
    # Parses the git diff file contents
    files = []
    return files
""",
    "src/reviewer/database.py": """\"\"\"Database query operations.\"\"\"
from sqlalchemy import text
from reviewer.database.models import PullRequestRecord

async def get_raw_pr(session, repo_name):
    # Dynamic SQL string concatenation representing security risk
    query = f"SELECT * FROM pull_requests WHERE repo_name = '{repo_name}'"
    result = await session.execute(text(query))
    return result.scalars().all()
"""
}


class GitHubClient:
    """Communicates with GitHub API to fetch branch diffs and post review approvals/commits."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.is_demo = self.settings.is_demo
        self.token = self.settings.github_token.get_secret_value()
        
        # Configure authorization headers for production API calls
        self.headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if self.token:
            self.headers["Authorization"] = f"Bearer {self.token}"

    async def get_pr_details(self, repo_name: str, pr_number: int) -> dict[str, Any]:
        """Fetch general pull request details (title, branch, commit SHA)."""
        if self.is_demo:
            return {**MOCK_PR_DETAILS, "repo_name": repo_name, "pr_number": pr_number}

        url = f"https://api.github.com/repos/{repo_name}/pulls/{pr_number}"
        async with httpx.AsyncClient() as client:
            r = await client.get(url, headers=self.headers)
            if r.status_code != 200:
                raise RuntimeError(f"GitHub API error {r.status_code}: {r.text}")
            
            data = r.json()
            return {
                "repo_name": repo_name,
                "pr_number": pr_number,
                "branch_name": data["head"]["ref"],
                "commit_sha": data["head"]["sha"],
                "title": data["title"],
                "author": data["user"]["login"],
            }

    async def get_pr_diff(self, repo_name: str, pr_number: int) -> str:
        """Fetch raw git diff text of the pull request."""
        if self.is_demo:
            return MOCK_PR_DIFF

        url = f"https://api.github.com/repos/{repo_name}/pulls/{pr_number}"
        
        # Request raw diff using special GitHub header media type
        diff_headers = {**self.headers, "Accept": "application/vnd.github.diff"}
        
        async with httpx.AsyncClient() as client:
            r = await client.get(url, headers=diff_headers)
            if r.status_code != 200:
                raise RuntimeError(f"GitHub API error {r.status_code} fetching diff: {r.text}")
            return r.text

    async def get_file_content(self, repo_name: str, commit_sha: str, file_path: str) -> str:
        """Fetch original file raw content at the specified commit reference."""
        if self.is_demo:
            return MOCK_FILE_CONTENTS.get(file_path, "# File content empty in demo mode")

        # Fetch using raw user content or repository contents API
        url = f"https://api.github.com/repos/{repo_name}/contents/{file_path}?ref={commit_sha}"
        
        async with httpx.AsyncClient() as client:
            r = await client.get(url, headers=self.headers)
            if r.status_code != 200:
                raise RuntimeError(f"GitHub API error {r.status_code} fetching file content: {r.text}")
            
            # The API returns base64 encoded content
            import base64
            data = r.json()
            content_b64 = data.get("content", "")
            return base64.b64decode(content_b64).decode("utf-8")

    async def post_review_comments(
        self, repo_name: str, pr_number: int, commit_sha: str, suggestions: list[ReviewComment]
    ) -> None:
        """Post review suggestions directly onto the pull request files as inline comments."""
        logger.info("posting_github_comments", repo_name=repo_name, count=len(suggestions))
        if self.is_demo:
            # Simulated delay
            logger.info("mock_comments_posted_successfully")
            return

        url = f"https://api.github.com/repos/{repo_name}/pulls/{pr_number}/reviews"
        
        # Prepare comments payload
        comments = []
        for sug in suggestions:
            # We must specify file path, line number, and body comment markdown
            if sug.line_number:
                body = sug.description
                if sug.suggested_code:
                    body += f"\n\n```suggestion\n{sug.suggested_code}\n```"
                    
                comments.append({
                    "path": sug.file_path,
                    "line": sug.line_number,
                    "side": "RIGHT", # Reviewing additions
                    "body": body
                })
                
        payload = {
            "commit_id": commit_sha,
            "body": "💡 **AI Self-Healing Code Reviewer Report**\n\nI have scanned this PR's changes against our coding guidelines and found several style or security issues. Please review suggestions below.",
            "event": "COMMENT",
            "comments": comments
        }
        
        async with httpx.AsyncClient() as client:
            r = await client.post(url, headers=self.headers, json=payload)
            if r.status_code not in {200, 201}:
                raise RuntimeError(f"GitHub API error {r.status_code} posting review: {r.text}")
            logger.info("github_review_comments_posted_successfully")

    async def commit_fixes(
        self, repo_name: str, branch_name: str, file_path: str, new_content: str, commit_message: str
    ) -> str:
        """Commit the modified code directly back to the pull request branch.

        Returns:
            The commit SHA string of the new commit.
        """
        logger.info("committing_fixes_to_branch", repo_name=repo_name, branch=branch_name, path=file_path)
        if self.is_demo:
            logger.info("mock_commit_created_successfully")
            return "mock-new-sha-a1b2c3d4e5f67890"

        # 1. Fetch current file metadata (we need the 'sha' of the existing file to update it)
        url = f"https://api.github.com/repos/{repo_name}/contents/{file_path}?ref={branch_name}"
        async with httpx.AsyncClient() as client:
            r = await client.get(url, headers=self.headers)
            if r.status_code != 200:
                raise RuntimeError(f"GitHub API error {r.status_code} finding metadata: {r.text}")
            file_sha = r.json().get("sha")

        # 2. Put updated base64 encoded content
        import base64
        encoded_content = base64.b64encode(new_content.encode("utf-8")).decode("utf-8")
        
        payload = {
            "message": commit_message,
            "content": encoded_content,
            "sha": file_sha,
            "branch": branch_name
        }
        
        async with httpx.AsyncClient() as client:
            r = await client.put(url, headers=self.headers, json=payload)
            if r.status_code not in {200, 201}:
                raise RuntimeError(f"GitHub API error {r.status_code} committing file: {r.text}")
            
            new_commit_sha = r.json()["commit"]["sha"]
            logger.info("commit_pushed_successfully", sha=new_commit_sha)
            return new_commit_sha
