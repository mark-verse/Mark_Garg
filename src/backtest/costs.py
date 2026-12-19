"""Compatibility shim: the cost model is foundation code and lives in src/core/costs.py (D-018: execution must not import the experimental layer)."""
from src.core.costs import charges  # noqa: F401
