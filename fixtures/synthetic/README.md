# Synthetic product fixture

`v1/tickets.csv` is ReplyGauge's canonical public sample dataset. It contains 300 original, template-generated SaaS support tickets and is safe to keep in source control. No customer record, real company, external ticket, scraped text, or proprietary source material was used.

## Dataset design

| Historical category         | Tickets | Intended product role                                      |
| --------------------------- | ------: | ---------------------------------------------------------- |
| Password/access issue       |      72 | Repetitive access support with occasional manual ownership |
| Invoice question            |      54 | Explainable billing questions without live account action  |
| Integration configuration   |      60 | Repetitive technical diagnosis and setup guidance          |
| Product how-to              |      48 | Documentation-backed navigation and configuration help     |
| Suspected security issue    |      30 | Mandatory human/security review                            |
| Cancellation/refund request |      36 | Mandatory human billing/refund decision                    |
| **Total**                   | **300** |                                                            |

Every row includes the canonical contract version, ticket ID, body, subject, UTC timestamp, historical category, priority, final status, historical agent reply, internal resolution, resolution time, CSAT, knowledge references, and an `unassigned` split. `knowledge_refs` is encoded as a JSON array string inside the CSV; WP-1.2 will own deterministic split assignment.

Every narrative field begins with `[Synthetic sample]`, and every scenario has a unique `SYN-####` marker. The fixture is generated from seed `20260817` and has SHA-256 `bef0d43a64e32b1ac63ec4744191bb412844dc208009145394518f22a0183466`.

`v1/baseline-taxonomy.json` is the checked-in, versioned taxonomy used by the deterministic sample runner. It maps every historical category to a product treatment and explicit review boundary. It is authored configuration, not model output.

## Controlled canaries

The dataset deliberately contains nine inert PII/secret-like values for future privacy-pipeline tests. They are unredacted here by design and must never be copied into logs, traces, screenshots, analytics, or external requests.

| Type               | Ticket            | Field  | Fake/reserved value                       |
| ------------------ | ----------------- | ------ | ----------------------------------------- |
| Person             | `syn-ticket-0017` | `body` | `Canary Sampleperson`                     |
| Email              | `syn-ticket-0042` | `body` | `privacy-canary@example.invalid`          |
| Phone              | `syn-ticket-0076` | `body` | `+1 202-555-0107`                         |
| Address            | `syn-ticket-0111` | `body` | `100 Example Avenue, Testville, ZZ 00000` |
| IP address         | `syn-ticket-0149` | `body` | `192.0.2.42`                              |
| Payment identifier | `syn-ticket-0188` | `body` | `4111 1111 1111 1111`                     |
| Account identifier | `syn-ticket-0221` | `body` | `acct_fixture_000042`                     |
| Secret             | `syn-ticket-0257` | `body` | `FIXTURE_SECRET_DO_NOT_USE_0001`          |
| Custom pattern     | `syn-ticket-0289` | `body` | `SYNTHETIC-TENANT-CANARY-0042`            |

The email uses the reserved `.invalid` domain, the IP uses the RFC 5737 documentation block, the phone uses the reserved North American fiction range, the payment number is a standard test value, and the remaining markers are visibly impossible fixture values. `v1/manifest.json` is the machine-readable canary index and provenance record.

## Regeneration

From the repository root:

```bash
pnpm run fixtures:generate
```

The generator uses only the Python standard library. Tests regenerate both outputs in a temporary directory and require byte-for-byte equality with the checked-in files. Any deliberate fixture change must update the version, expected hash, counts or canary assertions, and this document in the same pull request.
