from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class PaymentProviderAdapter:
    transient_failures_before_success: int = 1
    calls: int = 0

    def health_check(self, provider: str) -> dict[str, Any]:
        self.calls += 1
        if self.calls <= self.transient_failures_before_success:
            raise TimeoutError(f"{provider} health endpoint timed out")
        return {
            "provider": provider,
            "status": "degraded",
            "p95_callback_latency_ms": 3100,
            "incident": "Provider callback latency above payment-service timeout",
        }

