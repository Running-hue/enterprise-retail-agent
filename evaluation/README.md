# Agent evaluation

`cases.json` contains deterministic route, tool, status, evidence, report, and security expectations. Run all 36 rules cases with:

```cmd
python scripts/run_evaluation.py --mode rules
```

Qwen mode uses the configured DashScope account and incurs model calls:

```cmd
python scripts/run_evaluation.py --mode qwen --limit 20
```

Raw results are written under ignored `outputs/evaluation/`. Metrics are measured from actual runs; failed cases retain mismatch reasons. No API key is printed.
