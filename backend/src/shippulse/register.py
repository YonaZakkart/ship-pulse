"""Register the deployed audit agent without printing local credentials."""

import argparse
import os
from urllib.parse import urlsplit

import httpx
from dotenv import dotenv_values
from uagents_core.identity import Identity

from shippulse.settings import Settings


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--endpoint", required=True, help="Public HTTPS /chat endpoint")
    args = parser.parse_args()
    endpoint = urlsplit(args.endpoint)
    if (
        endpoint.scheme != "https"
        or not endpoint.hostname
        or endpoint.username
        or endpoint.password
        or endpoint.query
        or endpoint.fragment
        or endpoint.path != "/chat"
        or endpoint.port not in (None, 443)
    ):
        raise SystemExit("Expected a public HTTPS /chat endpoint without credentials or a query.")
    settings = Settings()
    identity = Identity.from_seed(settings.agent_seed_phrase.get_secret_value(), 0)
    # Never register an address against a service running another seed.
    with httpx.Client(timeout=90, trust_env=False, follow_redirects=False) as client:
        health = client.get(f"https://{endpoint.netloc}/health")
        health.raise_for_status()
        if health.json().get("agent_address") != identity.address:
            raise SystemExit(
                "The deployed and local agent identities differ; registration aborted."
            )
        if health.json().get("stage") != "chat-audits" or not health.json().get("audits_enabled"):
            raise SystemExit(
                "Deploy the conversational auditor before updating its public listing."
            )

    api_key = os.environ.get("AGENTVERSE_API_KEY") or dotenv_values(".env").get(
        "AGENTVERSE_API_KEY"
    )
    if not api_key:
        raise SystemExit("Configure AGENTVERSE_API_KEY privately in .env before registering.")

    # The registration SDK's logger is used only by this local CLI, never the server.
    from uagents_core.utils.registration import (
        AgentverseRequestError,
        RegistrationRequestCredentials,
        register_chat_agent,
    )

    try:
        registered = register_chat_agent(
            name="ShipPulse",
            endpoint=args.endpoint,
            active=True,
            credentials=RegistrationRequestCredentials(
                agent_seed_phrase=settings.agent_seed_phrase.get_secret_value(),
                agentverse_api_key=api_key,
            ),
            track_interactions=False,
            description=(
                "Audit a public HTTPS app: measured latency, TLS, score and three fixes. EN/ES."
            ),
            readme=(
                "# ShipPulse\n\n"
                "A reliability assistant for newly deployed web applications.\n\n"
                "## Current capabilities\n"
                "Send one public HTTPS URL. ShipPulse runs bounded reliability checks and returns "
                "p50/p95/max latency, error rate, HTTP statuses, TLS evidence, "
                "a deterministic score "
                "and exactly three recommendations with configuration snippets. "
                "An initial acknowledgement is followed by the report in the same conversation. "
                "English and Spanish are supported, without paid AI calls.\n\n"
                "Checks share the dashboard's SSRF guard, rate limits and five-minute domain "
                "cooldown. Reports and language preferences are temporary; "
                "the free host may sleep. "
                "This small sample is not a load test or security certification.\n\n"
                "Prefix your message with `en:` or `es:` to choose a language. "
                "Do not send credentials or private URLs.\n"
            ),
            starter_prompts=[
                "en: Audit https://ship-pulse-test.vercel.app/",
                "es: Audita https://ship-pulse-test.vercel.app/",
            ],
            metadata={"is_public": "True"},
        )
    except AgentverseRequestError as error:
        response = getattr(error.from_exc, "response", None)
        code = getattr(response, "status_code", "unavailable")
        raise SystemExit(
            f"Agentverse registration failed (HTTP {code}); no credentials printed."
        ) from None
    if not registered:
        raise SystemExit("Agentverse did not confirm registration.")
    print(f"Registered public agent: {identity.address}")
    print(f"Endpoint: {args.endpoint}")


if __name__ == "__main__":
    main()
