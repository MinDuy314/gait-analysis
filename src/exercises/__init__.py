"""Exercise library and safety-gated assessment matching (Feature 06)."""

from src.exercises.library import DEFAULT_EXERCISES, ensure_default_exercises
from src.exercises.matcher import suggest_exercises_for_session

__all__ = ["DEFAULT_EXERCISES", "ensure_default_exercises", "suggest_exercises_for_session"]
