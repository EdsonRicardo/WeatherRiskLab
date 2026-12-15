# Weather Risk Lab engineering instructions

- Communicate with the project owner in Brazilian Portuguese. Write code, identifiers, comments, technical documentation, and application interfaces in English.
- Work only within the approved sprint. Stop at its end and wait for approval before starting the next sprint. Request approval for significant architectural changes and record decisions in `docs/adr/`.
- Keep the backend a modular monolith with hexagonal boundaries. Keep the domain independent of FastAPI, SQLAlchemy, external APIs, and infrastructure frameworks. Apply SOLID, KISS, DRY, and YAGNI to concrete requirements.
- Write automated tests for relevant business rules and regressions. Test strict thresholds, coverage caps, complete and incomplete years, and invalid input when those rules are introduced. Run the documented checks and report actual outcomes and blockers.
- Use `Decimal` for money. Validate units, timezones, dates, coverage limits, and missing observations. Preserve missing data and identify all synthetic fixtures explicitly. Use real observations for historical results and never fabricate weather data or test results.
- Use Python 3.13.17 and the project virtual environment executable. Keep development scripts compatible with Windows PowerShell 5.1. Use project-local dependencies and avoid changes to system settings, global tools, or existing Python installations.
- Protect credentials and secrets, preserve unrelated files, and obtain approval before introducing paid services or pushing to external repositories.
- Keep `README.md`, requirements, business rules, architecture, roadmap, glossary, and ADRs aligned with approved project changes.
