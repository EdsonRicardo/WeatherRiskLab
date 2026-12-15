# ADR 0001: Modular monolith with hexagonal boundaries

## Status

Accepted for Sprint 0.

## Context

The first release has one insurance product, one planned weather source, and one web client. Payout and risk calculations need deterministic tests independent of live services.

## Decision

Deploy a single FastAPI backend and separate its code into domain, application, infrastructure, and API packages. Keep business calculations in the domain and introduce application interfaces where an actual use case needs an external capability. Use a separate React client and version API routes under `/api/v1`.

## Consequences

Business rules can be tested independently of HTTP, persistence, and weather providers. One backend process keeps local development and deployment simple. Package boundaries and dependency direction require ongoing review as modules grow.
