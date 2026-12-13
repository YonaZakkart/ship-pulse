![ShipPulse — Ship with evidence](docs/images/readme-banner.svg)

# ShipPulse

Check a public HTTPS app for response times, HTTPS and headers. Get measured evidence and three practical next steps, in English or Spanish.

[![Demo](docs/images/demo-button.svg)](https://ship-pulse-test.vercel.app/)

[Example report](https://ship-pulse-test.vercel.app/sample/index.html) · [Agentverse](https://agentverse.ai/agents/details/agent1qf0uyp2jv9m9hgnn3wndep7xzvj4j5j2ztkehtpn7hpg5385jcnps74hqxw/profile)

## How it works

1. Enter your public HTTPS URL. No web login required.
2. Follow live progress while ShipPulse runs a small, bounded check.
3. Review the findings, switch to **Plain language**, and copy the suggested fixes.

Measures response times, HTTP errors, HTTPS and selected headers. Reports include a deterministic score and three recommendations. Large responses keep useful findings with a provisional score; recent reports can be reopened during cooldown.

Checks target ten samples, with at most twenty HTTP requests and a five-minute domain cooldown. This is a small observation, not a load test. The free backend may need time to wake up.

## Documentation

- [Using ShipPulse and reading reports](docs/product-guide.md)
- [Local development](docs/getting-started.md) · [Deployment](docs/deployment.md)
- [Architecture](docs/architecture.md) · [API, limits and scoring](docs/audit-api.md)
- [Conversational agent](docs/agent.md) · [Validation and real report](docs/validation.md)

Built with React, TypeScript, FastAPI and uAgents. Web and chat share one audit service. No paid AI calls.

## License

[MIT](LICENSE) © 2026 YonaZakkart.
