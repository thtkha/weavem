"""Small, data-only diagnostics shared by headless clients and adapters."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Diagnostic:
    code: str
    message: str
    location: str
    severity: str = 'error'
    remediation: str | None = None

    def __post_init__(self) -> None:
        if any(not isinstance(value, str) or not value for value in (self.code, self.message, self.location)):
            raise ValueError('diagnostic code, message and location must be non-empty strings')
        if self.severity not in {'error', 'warning', 'info'}:
            raise ValueError('diagnostic severity must be error, warning or info')
        if self.remediation is not None and not isinstance(self.remediation, str):
            raise ValueError('diagnostic remediation must be a string or None')

    def to_mapping(self) -> dict:
        result = {'code': self.code, 'severity': self.severity,
                  'message': self.message, 'location': self.location}
        if self.remediation is not None:
            result['remediation'] = self.remediation
        return result
