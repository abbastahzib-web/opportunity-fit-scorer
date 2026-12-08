"""Opportunity fit scorer."""

from .core import Criterion, Result, Rubric, RubricError, load_rubric, score, score_all

__all__ = ["Criterion", "Result", "Rubric", "RubricError", "load_rubric", "score", "score_all"]
__version__ = "0.1.0"
