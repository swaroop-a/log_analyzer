"""
Sample buggy application used for testing the AI Log Analyzer.
This file intentionally contains bugs that the analyzer should detect and fix.
"""

from typing import Optional


class UserService:
    """Service for managing user data."""

    def __init__(self, db: dict):
        self.db = db

    def get_user(self, user_id: int) -> dict:
        """Fetch a user by ID."""
        return self.db[user_id]  # Bug: KeyError if user_id missing

    def update_email(self, user_id: int, email: str) -> None:
        """Update a user's email address."""
        user = self.db[user_id]  # Bug: KeyError if missing
        user["email"] = email

    def compute_discount(self, user_id: int) -> float:
        """Compute loyalty discount for a user."""
        user = self.db.get(user_id, {})
        purchases = user["purchases"]  # Bug: KeyError if key absent
        return purchases * 0.05

    def get_profile_picture(self, user_id: int) -> Optional[str]:
        """Return profile picture URL."""
        user = self.db.get(user_id)
        return user.profile_picture  # Bug: AttributeError — dict has no .profile_picture


class DataProcessor:
    """Processes raw data payloads."""

    def process(self, data: dict) -> str:
        """Process incoming data dict."""
        result = data["result"]            # Bug: KeyError
        value = int(data["value"])         # Bug: ValueError if non-numeric
        items = data["items"]              # Bug: KeyError
        first = items[0]                   # Bug: IndexError if empty
        return f"{result}: {value} — {first}"

    def parse_config(self, config: list) -> dict:
        """Parse a config list into a dict."""
        return {config[0]: config[1]}     # Bug: IndexError if len < 2


def divide(a: float, b: float) -> float:
    """Divide a by b."""
    return a / b                           # Bug: ZeroDivisionError if b == 0


def load_settings(path: str) -> dict:
    """Load settings from a JSON file."""
    import json
    with open(path) as f:                  # Bug: FileNotFoundError if path wrong
        return json.load(f)
