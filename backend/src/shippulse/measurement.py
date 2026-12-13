"""Collect small end-to-end samples within one shared HTTP and time budget."""

import asyncio
import time
from collections.abc import Callable
from typing import Literal

import httpx

from shippulse.audits import AuditFailure, AuditPolicy, InspectionResult, ProgressReporter, Stage
from shippulse.callbacks import Resolver, resolve_addresses
from shippulse.inspection import NetworkInspector, RequestBudget
from shippulse.reports import Sample, summarize


class MeasurementRunner:
    def __init__(
        self,
        *,
        policy: AuditPolicy | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
        resolver: Resolver = resolve_addresses,
    ) -> None:
        self.policy = policy or AuditPolicy()
        self.network = NetworkInspector(policy=self.policy, transport=transport, resolver=resolver)

    async def inspect(
        self,
        url: str,
        claim_domain: Callable[[str], None],
        *,
        time_budget: float | None = None,
        progress: ProgressReporter | None = None,
    ) -> InspectionResult:
        budget = RequestBudget(self.policy.max_requests)
        duration = self.policy.deadline if time_budget is None else time_budget
        # Leave a small margin for bounded, local diagnosis and serialization.
        cutoff = time.monotonic() + max(0, duration - min(0.05, duration * 0.05))
        samples: list[Sample] = []
        last: InspectionResult | None = None
        stop: Literal["complete", "deadline", "request_budget"] = "complete"
        aborted = 0

        def notify(stage: Stage) -> None:
            if progress:
                progress(stage, samples_completed=len(samples), requests_used=budget.used)

        def network_progress(
            stage: Stage, *, samples_completed: int | None = None, requests_used: int | None = None
        ) -> None:
            notify(stage if not samples else "measuring")

        for index in range(self.policy.target_samples):
            notify("validating" if index == 0 else "measuring")
            remaining = cutoff - time.monotonic()
            if remaining <= 0:
                stop = "deadline"
                break
            if budget.used >= budget.limit:
                stop = "request_budget"
                break
            started = time.monotonic()
            previous_requests = budget.used
            previous_observations = len(budget.responses)
            try:
                async with asyncio.timeout(remaining):
                    part = await self.network.inspect(
                        url, claim_domain, budget=budget, progress=network_progress
                    )
            except TimeoutError:
                aborted = int(budget.used > previous_requests)
                stop = "deadline"
                break
            except AuditFailure as error:
                if error.code == "request_budget_exhausted":
                    aborted = int(budget.used > previous_requests)
                    stop = "request_budget"
                    break
                if error.code == "http_error":
                    samples.append(
                        Sample(
                            error="transport",
                            body_limited=any(
                                observation.body_limited
                                for observation in budget.responses[previous_observations:]
                            ),
                        )
                    )
                    notify("measuring")
                    continue
                # Security/size/redirect failures always fail closed. They do
                # not become a favorable partial report after earlier success.
                raise
            samples.append(
                Sample(
                    elapsed_ms=round((time.monotonic() - started) * 1000, 3),
                    status_code=part.observations[-1].status_code,
                    body_limited=any(observation.body_limited for observation in part.observations),
                )
            )
            last = part
            notify("measuring")
        if last is None:
            raise AuditFailure("deadline_exceeded" if stop == "deadline" else "http_error")
        metrics = summarize(
            samples,
            target=self.policy.target_samples,
            requests_used=budget.used,
            statuses=[obs.status_code for obs in budget.responses],
            stop_reason=stop,
            aborted_samples=aborted,
        )
        return InspectionResult(
            kind="audit",
            final_url=last.final_url,
            requests_used=budget.used,
            observations=budget.responses,
            measurements=metrics,
            tls=last.observations[-1].tls,
            final_headers=last.observations[-1].headers,
        )
