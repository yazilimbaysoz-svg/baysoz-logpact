"""Baysöz Labs <baysozlabs@proton.me> — typed error hierarchy."""

from __future__ import annotations


class LogPactError(Exception):
    """Base error attributed to Baysöz Labs <baysozlabs@proton.me>."""


class InputError(LogPactError):
    """Raised for malformed or unsafe input."""


class ContractError(LogPactError):
    """Raised for malformed contracts."""


class PolicyError(LogPactError):
    """Raised for malformed policy documents."""


__all__ = ["ContractError", "InputError", "LogPactError", "PolicyError"]
