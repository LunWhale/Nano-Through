"""Hard call budgets and cost estimates.

Never allow silent retries to inflate spend. Every provider create() must go
through CallBudget.reserve() before the network request.
"""
from __future__ import annotations

import json
import threading
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


class BudgetExceeded(RuntimeError):
    pass


@dataclass
class CostEstimate:
    """Rough pre-run estimate for UI display. Not a billing guarantee."""
    layers: int
    calls_per_layer: float
    price_per_call: float
    currency: str = "CNY"
    notes: str = ""

    @property
    def expected_calls(self) -> float:
        return self.layers * self.calls_per_layer

    @property
    def expected_cost(self) -> float:
        return self.expected_calls * self.price_per_call

    def as_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["expected_calls"] = self.expected_calls
        d["expected_cost"] = round(self.expected_cost, 4)
        return d


@dataclass
class CallBudget:
    path: Path
    limit: int
    used: int = 0
    log: list[dict[str, Any]] = field(default_factory=list)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def __post_init__(self) -> None:
        self.path = Path(self.path)
        if self.path.exists():
            data = json.loads(self.path.read_text())
            self.limit = int(data.get("limit", self.limit))
            self.used = int(data.get("used", 0))
            self.log = list(data.get("log") or [])
        else:
            self._persist()

    def remaining(self) -> int:
        return max(0, self.limit - self.used)

    def summary(self) -> dict[str, Any]:
        return {"limit": self.limit, "used": self.used, "remaining": self.remaining()}

    def reserve(self, n: int = 1, *, part: str = "", phase: str = "") -> None:
        if n <= 0:
            return
        with self._lock:
            if self.used + n > self.limit:
                raise BudgetExceeded(
                    f"call budget exceeded: used={self.used} limit={self.limit} need={n}"
                )
            self.used += n
            self.log.append({
                "ts": time.time(),
                "n": n,
                "part": part,
                "phase": phase,
                "used_after": self.used,
            })
            self._persist()

    def _persist(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps({
            "limit": self.limit,
            "used": self.used,
            "remaining": self.remaining(),
            "log": self.log,
        }, ensure_ascii=False, indent=2))
        tmp.replace(self.path)


def estimate_job_cost(
    layers: int,
    *,
    mask_pass: bool = True,
    complete_pass: bool = True,
    price_per_call: float = 0.08,
    currency: str = "CNY",
    contingency: float = 0.15,
) -> CostEstimate:
    """Estimate cost for a supervised extraction job.

    Default assumes 1 mask + 1 completion per layer that wants completion.
    contingency covers rare re-registration failures that still must not
    auto-retry under a hard budget.
    """
    calls = 0.0
    if mask_pass:
        calls += 1.0
    if complete_pass:
        calls += 1.0
    # overlays without completion only need mask-ish isolation once
    expected = layers * calls * (1.0 + contingency)
    return CostEstimate(
        layers=layers,
        calls_per_layer=calls * (1.0 + contingency),
        price_per_call=price_per_call,
        currency=currency,
        notes="Includes contingency. Hard budgets still enforce exact limits.",
    )
