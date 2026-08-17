# Contract conformance fixtures

These files contain minimal, deliberately synthetic wire examples for WP-0.3. They are not the 300-ticket product fixture scheduled for WP-0.4.

Both the Python Pydantic models and TypeScript validators read `v1/manifest.json` and must agree with every expected result. Invalid fixtures are retained because rejection behaviour is part of the public contract.

Rules:

- never copy real support text into this directory;
- use deterministic UUIDs, timestamps, and hashes;
- add a valid and invalid case when a contract rule changes;
- increment the wire `contract_version` only through a reviewed compatibility change.
