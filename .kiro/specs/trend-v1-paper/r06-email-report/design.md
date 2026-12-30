# R6 – Human-readable e-mail report with a summary: design
Section R6 of [trend-v1-paper](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

- Store: `vault_history(strategy_id)` (all snapshots in time order) and `positions(strategy_id)` (open and closed).
- Tool: `profile_summary(store, sid)` returns a dict (numbers only); `cmd_report(store, names, run_url=None)` returns `(subject, html)`. 24-hour window = `last_ts_utc − 24 h` (ISO strings compare in time order). Max drawdown = max over snapshots of `(peak E_total − E_total) / peak E_total`. Days running = `(last_ts − start_ts + 1 h) / 24 h`.
- HTML: one `<table>` per block with inline `style` attributes, green / red for gains / losses, `html.escape` on every text value.
- Workflow: step "Report" (always, `|| true`) writes `state/report.html` and `subject.txt`; the subject goes to a step output; mail steps use `html_body: file://state/report.html`, `body: file://state/dashboard.txt` and the subject. "Prepare mail files" creates a fallback `report.html` and subject.
