"""Measurements and advice must be deterministic and refer to observed evidence."""

from datetime import UTC, datetime

from shippulse.reports import Sample, TLSInfo, diagnose, summarize


def healthy_metrics():
    return summarize(
        [Sample(elapsed_ms=100, status_code=200)] * 10,
        target=10,
        requests_used=10,
        statuses=[200] * 10,
    )


def test_limited_bodies_are_provisional_even_with_complete_tls_and_healthy_headers():
    metrics = summarize(
        [Sample(elapsed_ms=100, status_code=200, body_limited=True)] * 10,
        target=10,
        requests_used=10,
        statuses=[200] * 10,
    )
    tls = TLSInfo(verified=True, expires_at=datetime(2027, 12, 12, tzinfo=UTC), days_remaining=365)
    headers = {
        "strict-transport-security": "max-age=31536000",
        "x-content-type-options": "nosniff",
        "cache-control": "no-store",
        "content-type": "application/json",
    }
    report = diagnose(metrics, tls, headers, "en")
    assert report.provisional and report.grade is None
    assert report.score <= 89
    assert metrics.error_rate == 0 and metrics.body_limited_samples == 10
    assert "not the full download" in report.summary.caveat


def test_security_findings_do_not_claim_a_missing_cache_policy_when_it_is_present():
    tls = TLSInfo(verified=True, expires_at=datetime(2027, 12, 12, tzinfo=UTC), days_remaining=365)
    report = diagnose(
        healthy_metrics(), tls, {"cache-control": "no-store", "content-type": "text/html"}, "en"
    )
    assert report.grade == "Review Recommended"
    assert "cache" not in [f.code for f in report.findings]


def test_urgent_certificate_issue_precedes_smaller_latency_and_availability_penalties():
    metrics = summarize(
        [Sample(elapsed_ms=2000, status_code=200)] * 9 + [Sample(elapsed_ms=2000, status_code=503)],
        target=10,
        requests_used=10,
        statuses=[200] * 9 + [503],
    )
    tls = TLSInfo(verified=True, expires_at=datetime(2026, 12, 12, tzinfo=UTC), days_remaining=-1)
    report = diagnose(metrics, tls, {}, "es")
    assert report.findings[0].code == "tls_expiry"
    assert report.findings[0].priority == "high"


def test_missing_observations_do_not_assert_a_critical_outage():
    metrics = summarize([], target=10, requests_used=0, statuses=[], stop_reason="deadline")
    report = diagnose(metrics, TLSInfo(), {}, "es")
    assert report.grade is None and report.provisional
    assert "no confirma" in report.summary.assessment


def test_plain_explanation_uses_measured_counts_and_localizes_actions_and_checks():
    tls = TLSInfo(verified=True, expires_at=datetime(2027, 12, 12, tzinfo=UTC), days_remaining=365)
    for locale, expected in (("es", "comprobaciones"), ("en", "checks")):
        report = diagnose(healthy_metrics(), tls, {"content-type": "text/html"}, locale)
        assert "10" in report.summary.checked and expected in report.summary.checked
        assert report.summary.caveat
        assert len(report.findings) == 3
        assert all(
            f.simple.title and f.simple.meaning and f.simple.action and f.simple.check
            for f in report.findings
        )
        assert all(f.priority in ("high", "medium", "low") for f in report.findings)
    assert report.scoring_version == "shippulse-3"


def test_cache_example_is_safe_for_a_page_with_unknown_personalization():
    tls = TLSInfo(verified=True, expires_at=datetime(2027, 12, 12, tzinfo=UTC), days_remaining=365)
    report = diagnose(
        healthy_metrics(),
        tls,
        {
            "strict-transport-security": "max-age=31536000",
            "x-content-type-options": "nosniff",
            "content-type": "application/json",
        },
        "en",
    )
    cache = next(f for f in report.findings if f.code == "cache")
    assert "private" in cache.snippet.code
    assert "immutable" not in cache.snippet.code


def test_nearest_rank_percentiles_and_error_accounting() -> None:
    samples = [Sample(elapsed_ms=float(n), status_code=200) for n in range(1, 11)]
    samples.append(Sample(error="transport"))
    metrics = summarize(
        samples,
        target=12,
        requests_used=13,
        statuses=[301] + [200] * 10,
        stop_reason="request_budget",
    )
    assert metrics.p50_ms == 5
    assert metrics.p95_ms == 10 and metrics.max_ms == 10
    assert metrics.transport_errors == 1 and metrics.error_rate == 1 / 11
    assert metrics.status_counts == {"301": 1, "200": 10}
    assert metrics.partial and metrics.samples_collected == 11


def test_unknown_latency_and_tls_never_produce_a_ready_grade() -> None:
    metrics = summarize(
        [Sample(error="transport")], target=10, requests_used=1, statuses=[], stop_reason="deadline"
    )
    assert metrics.p50_ms is None and metrics.p95_ms is None
    report = diagnose(metrics, TLSInfo(), {}, "en")
    assert report.score == 0 and report.grade != "Production Ready"
    assert report.provisional and len(report.findings) == 3
    assert not {"hsts", "nosniff", "cache", "csp"}.intersection(f.code for f in report.findings)


def test_no_samples_have_unknown_latency_and_error_rate() -> None:
    metrics = summarize([], target=10, requests_used=0, statuses=[], stop_reason="deadline")
    assert metrics.error_rate is None and metrics.p95_ms is None
    report = diagnose(metrics, TLSInfo(), {}, "en")
    assert report.score == 0 and report.provisional


def test_recommendations_are_localized_stable_and_safe_text() -> None:
    metrics = summarize(
        [Sample(elapsed_ms=100, status_code=200)] * 10,
        target=10,
        requests_used=10,
        statuses=[200] * 10,
    )
    tls = TLSInfo(verified=True, expires_at=datetime(2027, 12, 12, tzinfo=UTC), days_remaining=365)
    headers = {
        "strict-transport-security": "max-age=31536000",
        "x-content-type-options": "nosniff",
        "cache-control": "no-store",
        "content-type": "application/json",
    }
    english = diagnose(metrics, tls, headers, "en")
    spanish = diagnose(metrics, tls, headers, "es")
    assert english == diagnose(metrics, tls, headers, "en")
    assert english.score == spanish.score == 100
    assert english.grade == spanish.grade == "Production Ready"
    assert english.mode == "deterministic"
    assert len(english.findings) == len(spanish.findings) == 3
    assert english.findings[0].title != spanish.findings[0].title
    assert all(f.kind == "maintenance" for f in english.findings)
    assert all(f.evidence for f in english.findings)


def test_fast_failing_responses_are_critical_and_missing_html_headers_have_evidence() -> None:
    metrics = summarize(
        [Sample(elapsed_ms=1, status_code=503)] * 10,
        target=10,
        requests_used=10,
        statuses=[503] * 10,
    )
    report = diagnose(
        metrics, TLSInfo(verified=True, days_remaining=40), {"content-type": "text/html"}, "es"
    )
    assert report.grade == "Critical" and report.score <= 40
    first = report.findings[0]
    assert first.code == "availability"
    assert any(e.metric == "error_rate" and e.value == 1 for e in first.evidence)


def test_partial_or_unknown_data_is_provisional_and_policy_depends_on_content() -> None:
    metrics = summarize(
        [Sample(elapsed_ms=100, status_code=200)],
        target=10,
        requests_used=1,
        statuses=[200],
        stop_reason="deadline",
    )
    tls = TLSInfo(verified=True, expires_at=datetime(2027, 12, 12, tzinfo=UTC), days_remaining=365)
    report = diagnose(metrics, tls, {"content-type": "application/json"}, "en")
    assert report.provisional and report.grade is None and report.score <= 89
    assert all(f.code != "csp" for f in report.findings)
    healthy = summarize(
        [Sample(elapsed_ms=100, status_code=200)] * 10,
        target=10,
        requests_used=10,
        statuses=[200] * 10,
    )
    html = diagnose(
        healthy,
        tls,
        {
            "content-type": "text/html",
            "strict-transport-security": "max-age=1",
            "x-content-type-options": "nosniff",
        },
        "en",
    )
    assert any(f.code == "csp" for f in html.findings)
    assert any(f.code == "cache" for f in html.findings)
