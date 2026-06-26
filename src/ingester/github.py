"""
GitHub PR ingester.

Pulls PRs (title, body, review comments, commit messages) from a public or
private repo via the GitHub REST API and returns them as a flat list of
Document dicts ready for chunking + embedding.
"""

from __future__ import annotations
import os
import time
import requests
from dataclasses import dataclass, asdict
from typing import Iterator


GITHUB_API = "https://api.github.com"


@dataclass
class Document:
    id: str          # e.g. "pr-142-body" or "pr-142-comment-7"
    text: str        # the raw text content
    metadata: dict   # pr_number, url, author, created_at, type


def _headers() -> dict:
    token = os.getenv("GITHUB_TOKEN")
    h = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


def _paginate(url: str, params: dict | None = None) -> Iterator[dict]:
    """Yield all items across paginated GitHub API responses."""
    params = {**(params or {}), "per_page": 100, "page": 1}
    while True:
        r = requests.get(url, headers=_headers(), params=params, timeout=30)
        r.raise_for_status()
        items = r.json()
        if not items:
            break
        yield from items
        if "next" not in r.links:
            break
        params["page"] += 1
        time.sleep(0.1)  # be a polite API citizen


def fetch_pr_documents(owner: str, repo: str, max_prs: int = 200) -> list[Document]:
    """
    Fetch closed PRs and expand each into one or more Documents:
      - PR body (description)
      - Each review comment (the *why* usually lives here)
      - Each commit message in the PR

    Args:
        owner:   GitHub org or user, e.g. "octocat"
        repo:    Repo name, e.g. "hello-world"
        max_prs: Cap on PRs to ingest (newest-first). Default 200.

    Returns:
        Flat list of Document objects.
    """
    docs: list[Document] = []
    pr_url = f"{GITHUB_API}/repos/{owner}/{repo}/pulls"
    pr_params = {"state": "closed", "sort": "updated", "direction": "desc"}

    for pr in _paginate(pr_url, pr_params):
        if len([d for d in docs if "body" in d.id]) >= max_prs:
            break

        num = pr["number"]
        base_meta = {
            "pr_number": num,
            "pr_url": pr["html_url"],
            "author": pr["user"]["login"] if pr.get("user") else "unknown",
            "created_at": pr.get("created_at", ""),
            "title": pr.get("title", ""),
            "repo": f"{owner}/{repo}",
        }

        # PR body / description
        body = (pr.get("body") or "").strip()
        if body:
            docs.append(Document(
                id=f"pr-{num}-body",
                text=f"PR #{num}: {pr.get('title', '')}\n\n{body}",
                metadata={**base_meta, "type": "pr_body"},
            ))

        # Review comments (inline + general)
        comments_url = f"{GITHUB_API}/repos/{owner}/{repo}/pulls/{num}/comments"
        for c in _paginate(comments_url):
            text = (c.get("body") or "").strip()
            if text:
                docs.append(Document(
                    id=f"pr-{num}-comment-{c['id']}",
                    text=text,
                    metadata={**base_meta, "type": "review_comment", "comment_url": c.get("html_url", "")},
                ))

        # Issue comments (general discussion thread)
        issue_comments_url = f"{GITHUB_API}/repos/{owner}/{repo}/issues/{num}/comments"
        for c in _paginate(issue_comments_url):
            text = (c.get("body") or "").strip()
            if text:
                docs.append(Document(
                    id=f"pr-{num}-issue-comment-{c['id']}",
                    text=text,
                    metadata={**base_meta, "type": "issue_comment", "comment_url": c.get("html_url", "")},
                ))

        time.sleep(0.05)

    return docs
