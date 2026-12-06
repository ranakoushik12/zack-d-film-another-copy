"""User approval gate before expensive API calls or final production renders."""

from __future__ import annotations

import os
import sys


class ApprovalRequiredError(RuntimeError):
    """Raised when an action requires user confirmation that was not granted."""


def require_user_approval(action_description: str, approved_flag: bool = False) -> None:
    """Enforce explicit user approval before paid API calls or production renders."""
    if approved_flag or os.environ.get("STUDIO_AUTO_APPROVE", "").lower() == "true":
        return

    if not sys.stdin.isatty():
        raise ApprovalRequiredError(
            f"Approval required before '{action_description}'. "
            "Re-run interactively and confirm, or pass --approve."
        )

    print(f"\n[APPROVAL REQUIRED] {action_description}")
    response = input("Proceed? [y/N]: ").strip().lower()
    if response not in ("y", "yes"):
        raise ApprovalRequiredError(f"Operation cancelled by user: {action_description}")
