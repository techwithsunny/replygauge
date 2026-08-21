# ResolveLab 90-second product video script

The committed WebM is silent and carries these ideas as on-screen captions. This script can be used as
a voice-over without changing the product claims.

| Time        | Screen                        | Voice-over                                                                                                                            |
| ----------- | ----------------------------- | ------------------------------------------------------------------------------------------------------------------------------------- |
| 00:00–00:05 | Landing page                  | “ResolveLab evaluates support automation before a team puts it in front of customers.”                                                |
| 00:05–00:13 | Completed sample summary      | “This anonymous run uses 300 synthetic tickets, a fixed split seed, and zero model calls.”                                            |
| 00:13–00:21 | Three-moment guide            | “The decision trail moves from repetition, to rejection, to a bounded pilot.”                                                         |
| 00:21–00:32 | Category table                | “Six recurring categories become visible, but volume is only the first signal.”                                                       |
| 00:32–00:44 | Rejected access candidate     | “The highest-volume opportunity is not auto-resolved. Ownership and identity evidence keep it with a person.”                         |
| 00:44–00:56 | Product how-to candidate      | “A documentation-backed how-to category earns the candidate lane after held-out checks.”                                              |
| 00:56–01:06 | Metric ledger                 | “Measured quality stays separate from projected deflection, estimated review, heuristic latency, and actual provider cost.”           |
| 01:06–01:16 | Activity trace                | “Every step records attempts, schemas, duration, versions, and cost without exposing ticket text.”                                    |
| 01:16–01:30 | Worker-termination simulation | “The failure lab injects a safe worker termination so retries and the final outcome are visible before anyone trusts the happy path.” |

## Recording rules

- Use only `/sample?autostart=1` and its bundled failure simulation.
- Keep the “synthetic” labels and metric statuses visible.
- Do not record a desktop, terminal, account menu, upload, credential, notification, or browser history.
- Do not describe projected deflection as actual deflection or fixture timing as deployed latency.
- Regenerate `manifest.json` after any capture change.
