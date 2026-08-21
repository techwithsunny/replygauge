# ResolveLab public regression summary

> Synthetic evidence only. These deterministic results are not a production benchmark,
> customer result, or promise of live deflection.

## Reproducibility ledger

| Field | Value |
| --- | --- |
| Fixture version | `1.0.0` |
| Dataset SHA-256 | `sha256:bef0d43a64e32b1ac63ec4744191bb412844dc208009145394518f22a0183466` |
| Split seed | `20260817` |
| Runner revision | `eb6964a008e5` |
| Methodology version | `1.0.0` |
| Model configuration | `deterministic-no-model` |
| Threshold configuration | `sample-baseline-v1` |
| Model calls | `0` |

## Anonymous 300-ticket sample

The public path uses 300 generated tickets with a stratified 210/45/45 train/validation/test split.

| Metric | Value | Status | Sample size | Interpretation |
| --- | ---: | --- | ---: | --- |
| `projected_deflection` | 16% | `estimated` | 300 | candidate category share multiplied by held-out safe decision accuracy |
| `human_review_rate` | 84% | `estimated` | 300 | one minus projected deflection; all non-candidate tickets remain human reviewed |
| `quality` | 100% | `measured` | 7 | held-out tickets meeting evidence and historical resolution checks divided by held-out candidate tickets |
| `cost` | $0.00 | `measured` | 0 | sum of model-provider charges; this deterministic baseline makes no model calls |
| `latency` | 33 ms | `heuristic` | 0 | sum of deterministic local activity estimates; excludes provider and network time |

The product how-to candidate is evaluated on 7 held-out tickets. Evidence coverage and safe-decision accuracy are both 100% in this synthetic subset.

## Held-out evaluator: baseline versus gated candidate

Source fixture: `held_out_evaluator_unit_v1` (4 cases). Deterministic synthetic unit fixture; not production performance.

| Metric | Human-only baseline | Gated candidate |
| --- | ---: | ---: |
| Projected deflection | 0% | 25% |
| Human-review rate | 100% | 75% |
| Quality | Unavailable | 100% |
| Cost per evaluated ticket | $0.00 | $0.01 |
| Cost per projected resolved ticket | Unavailable | $0.04 |
| Per-ticket p95 latency | 0 ms | 400 ms |

Routing accuracy is 75%; macro F1 is approximately `0.73335`. Reply human review is 50% and abstention is 25%.

### Threshold coverage

| Confidence threshold | Automation coverage |
| ---: | ---: |
| `0.70` | 50% |
| `0.80` | 25% |
| `0.95` | 0% |

At the strictest threshold, coverage becomes 0% and quality becomes unavailable; ResolveLab does not turn missing quality evidence into a zero score.

## Verification

The executable assertions live in [`services/api/tests/test_held_out_evaluation.py`](../../services/api/tests/test_held_out_evaluation.py). The anonymous sample contract is verified in [`services/api/tests/test_sample_evaluation.py`](../../services/api/tests/test_sample_evaluation.py).

Regenerate this document and the sample brief with:

```bash
pnpm run evidence:generate
```
