# R6 – Human-readable e-mail report with a summary: requirements
Section R6 of [trend-v1-paper](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)
User feedback 2026-12-30 on the first report: "mail is not for human format and no summary results".

1. `python -m grid_bot.tools.trend_v1_paper report --db ... --html <file> --subject-file <file> [--run-url <url>]` SHALL write an HTML report and a one-line subject. It reads the database only.
2. Subject: date of the last bar and, per profile, `E_total` and its change since start in percent, and the number of open positions.
3. The report SHALL start with a plain-language summary per profile: `E_total`, change since start (USDT and %), change over the last 24 hours, max drawdown of `E_total` since start, `C_op`, `W_cf`, `I_op`, open positions, closed trades (count, wins, realized P&L, average R).
4. It SHALL list the last 24 hours of activity (entries, exits with reason, P&L and R, sweeps to `W_cf`), or say that nothing happened.
5. Open positions: symbol, quantity, entry, mark, stop, distance to stop in %, unrealized USDT and R.
6. Signals: per symbol the latest 23:00 UTC evaluation (close, distance to `H_20d_prev`, distance to `SMA_120d`, `ER_14d`, signal yes / no), or a note that the first evaluation is the next 23:00 UTC bar.
7. Run health and graduation progress: hours processed, days running out of 90, closed positions out of 8 per profile, last bar time.
8. HTML uses inline styles only (e-mail clients drop style sheets) and escapes every value. The plain-text `dashboard.txt` stays as the text part.
9. The workflow SHALL send this HTML with the generated subject, and keep `report.html` on `paper-state`.
