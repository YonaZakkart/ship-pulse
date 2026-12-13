# Using ShipPulse

[Home](../README.md) · [Documentation](README.md)

Submit a public HTTPS URL to get measured evidence and three next steps in English or Spanish. The web dashboard requires no login. The linked example uses illustrative data and contacts no target websites.

## Try it

1. Open the live demo; no login is required for the web dashboard.
2. Enter your public HTTPS app URL and run a check. Watch the elapsed timer and sample count; the free backend can take longer to wake up.
3. Review the measurements and three suggested next steps. Switch to **Plain language** to read the explanations, actions and verification steps.
4. Reopen the recent report during the five-minute domain cooldown, or explore the illustrative example without contacting any target.

For the conversational entry point, use the public [ShipPulse Agentverse profile](https://agentverse.ai/agents/details/agent1qf0uyp2jv9m9hgnn3wndep7xzvj4j5j2ztkehtpn7hpg5385jcnps74hqxw/profile). Agentverse conversations have been confirmed by the builder; final ASI:One UI acceptance is tracked separately.

<details>
<summary>See a real deployed report in Spanish</summary>

![A real ShipPulse report showing ten samples, response timings, HTTPS verification and three recommendations in Spanish](images/live-report-es.png)

Captured from the public dashboard on December 13, 2026 while checking its own Vercel deployment. This is one small observation; its timings and score can change. The screenshot is separate from the illustrative example.

</details>

## Reading reports and following progress

After a successful check, **View recent report** reopens the last report for the same normalized input URL (including its query) and report language during the remaining domain cooldown. The label makes clear that no new check runs, and the countdown shows when a fresh check becomes available. This keeps only one report and URL key in page memory; a reload clears them. No additional HTTP request, target traffic or quota consumption occurs when reopening. Changing the URL/query/language does not reuse an unrelated report. Actual network checks retain the shared five-minute domain cooldown. Failed jobs now expose the remaining wait immediately, rather than requiring another submission to discover it.

Completed reviews include **Technical / Plain language** reading controls. Plain language explains what was checked, what the observations mean, what to do, and how to verify a change. It keeps the same score and measurements, with technical snippets available on demand. Switching modes does not start another audit. Reports from older backends remain readable in technical mode; the plain-language control becomes available when the report includes the new explanations. Report text retains the language requested when the audit was created.

While a check is running, an elapsed timer starts at submission and the stage list separates connecting to the service, queueing, target validation, HTTPS inspection, sample collection, and report preparation. Before a job is accepted, the UI says **Connecting to the audit service**. After eight seconds it explains that the free service may be waking up; it does not claim that the target is already being validated or that a cold start is confirmed.

The existing bounded polling reads actual server progress: finished samples, sample target, HTTP requests used, and the request limit. The sample bar advances only when response checks finish, including failed attempts. Redirects use requests without adding samples; partial checks keep their actual count. Preparation is indeterminate and there is no estimated completion percentage or remaining-time promise. Fast stages can finish between polls. Older backends still show the timer and stage list without invented sample counts. **Stop waiting** stops local polling; the server may still complete its bounded job. The timer is separate from target latency, and screen readers announce status changes without reading every clock tick.

## Scope

An audit is a small external observation, not a load test or security certification. The five-minute domain cooldown is shared between web and agent checks. Reports and pending jobs are temporary and can disappear on restart. See [API limits and scoring](audit-api.md) for coverage and safety details. Persistent history and measured before/after comparisons are outside the current MVP.
