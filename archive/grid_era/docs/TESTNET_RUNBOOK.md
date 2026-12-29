# Testnet runbook (hand-off)

Run the bot against the **Binance testnet** for ≥ 24 h, including a restart, on a machine that can reach Binance.
This is the last open item of Phase 2 (`.kiro/specs/stabilize-and-deploy/tasks.md`, Requirement 9.7).

No real money is involved: `bot-live` in `compose.yaml` is fixed to `BINANCE_ENV=testnet` and `ALLOW_MAINNET=false`.

## 0. What "done" means

| # | Check | How to see it |
|---|---|---|
| 1 | Bot runs ≥ 24 h without crashing | `podman-compose ps` shows `bot-live` up; no `Traceback` in the log |
| 2 | Candles arrive and indicators are stored | log `[RUNNER] connected`, status tool `candles: last open=...` keeps moving |
| 3 | At least one real BUY fill becomes a position | log `Grid BUY filled @ ...`; status `positions=N` |
| 4 | Orders and balances read without errors | no `[ERROR]` lines with `-2015`, `-1013`, `-2019`, `-4061` |
| 5 | Restart keeps state | after `restart`: `[RUNNER] stopped; state saved`, then `[STATE] restored positions=N`; held levels are **not** bought again |
| 6 | Hedge opens/closes if price falls into the danger zone (may not happen in 24 h) | log `[HEDGE] scale-in` / `[HEDGE] CLOSE`; status `futures rows` |

Items 1–5 are required. Item 6 depends on the market; note "not triggered" if it does not happen.

## 1. Machine requirements
- Outbound HTTPS/WSS to `testnet.binance.vision`, `stream.testnet.binance.vision`, `testnet.binancefuture.com`.
- `git`, and `podman` + `podman-compose` (or Docker with `docker compose`; replace `podman-compose` with `docker compose` below).
- Any CPU architecture: build natively on that machine (no `--platform` needed).
- A correct system clock (Binance rejects requests with `-1021` if the clock is off by more than ~1 s).

## 2. Get the code
```bash
git clone https://github.com/kungdevz/binance-grid-bot.git
cd binance-grid-bot
git checkout feat/dynamodb-phase1-fixes
```

## 3. Testnet API keys and funds
1. **Spot testnet:** https://testnet.binance.vision/ → log in with GitHub → *Generate HMAC_SHA256 Key*. Spot testnet accounts normally come with test balances (USDT, BNB, …).
2. **Futures testnet:** https://testnet.binancefuture.com/ → log in → *API Key* tab. The account should show test USDT.
   - In the futures UI set **position mode = One-way** (not Hedge Mode).
   - If the site no longer issues futures testnet keys (Binance has been moving futures testing to "Demo Trading"), write that down and continue with spot only. Hedge orders will then fail with logged errors; this is a finding for Phase 2, not a blocker for checks 1–5.
3. Funding needed with the defaults (`INITIAL_CAPITAL=1000`, `RESERVE_RATIO=0.3`): spot ≥ 700 USDT free, futures ≥ 300 USDT available.

## 4. Configure
```bash
cp .env.example .env
# edit .env: paste the 4 testnet keys; keep the other defaults for the first run
```
Recommended for a 24 h validation: `TIMEFRAME=5m` (≈ 288 candles per day, so the grid actually trades). `1h` gives only 24 candles and may produce no trades.

`.env` is gitignored. Never commit it, never paste keys into chats or tickets.

## 5. Build and preflight
```bash
podman build -t localhost/binance-grid-bot:local -f Containerfile .
#   behind a TLS-intercepting corporate proxy only: add --secret id=ca,src=/path/to/ca-bundle.crt

podman-compose up -d dynamodb
podman-compose run --rm bot-live python -m grid_bot.tools.preflight
```
Preflight is read-only (no orders). All checks must be `PASS` before you start. Common fixes are in §9.

## 6. Start the run
```bash
podman-compose up -d bot-live
podman-compose logs -f bot-live          # Ctrl-C stops following, not the bot
```
Expected first lines:
```
[LiveGridStrategy] initialized env=testnet
[RUNNER] backfill done last_ts=...; connecting wss://stream.testnet.binance.vision/ws/bnbusdt@kline_5m
[RUNNER] connected ...
```
Then one block of strategy logs per closed candle.

## 7. During the run
Every few hours:
```bash
podman-compose run --rm bot-live python -m grid_bot.tools.status
```
It prints the last candle, saved positions/hedge/budget, order counts and the latest balances.

**Restart test** (do it once, after the first BUY fill):
```bash
podman-compose restart bot-live
podman-compose logs --tail 40 bot-live
```
Expect `[RUNNER] stopped; state saved` from the old container, then `[STATE] restored positions=N hedge=...` from the new one. A `[RECONCILE] ...` line is only expected if balances changed outside the bot; copy it into the results if it appears.

**Optional reconnect test:** disconnect the network for ~1 minute. Expect `[RUNNER] websocket error ... reconnect in Ns`, and after reconnect possibly `[RUNNER] gap of N candle(s) ... backfilling indicators`.

## 8. Finish and report
```bash
podman-compose stop bot-live
podman-compose logs --no-color bot-live > testnet-run.log
podman-compose run --rm -e STATUS_JSON=1 bot-live python -m grid_bot.tools.status > testnet-status.txt
podman-compose down            # DynamoDB data stays in the dynamodb-data volume
```
Send back:
1. `testnet-status.txt` and `testnet-run.log` (logs do not contain API keys; still skim them before sharing).
2. The table from §0 with PASS / FAIL / not triggered per row.
3. Start/end time, `TIMEFRAME`, `SYMBOL`, and any `[ERROR]` / `[WARN]` lines with a short note.

## 9. Troubleshooting

| Symptom (log or preflight) | Likely cause | Fix |
|---|---|---|
| `-2015 Invalid API-key, IP, or permissions` | wrong key set, mainnet key used, or IP restriction on the key | use testnet keys in the `*_TEST` variables; remove IP restriction |
| `-1021 Timestamp for this request is outside of the recvWindow` | clock drift | enable NTP time sync |
| `-4061 Order's position side does not match` / preflight "HEDGE MODE is on" | futures account in Hedge Mode | switch to One-way mode in the futures UI |
| `-2019 Margin is insufficient` | futures wallet too small | lower `INITIAL_CAPITAL` / `RESERVE_RATIO` or add test USDT |
| `BUY skipped: cost ... below min notional` | order size < 5 USDT | raise `ORDER_SIZE_USDT` or `INITIAL_CAPITAL` |
| `[RUNNER] websocket error` repeating | WSS blocked by network/proxy | allow `stream.testnet.binance.vision:443` |
| `BINANCE_ENV=mainnet requires ALLOW_MAINNET=true` | env changed by hand | do not change it; testnet only |
| No trades after hours | price did not touch the grid | expected in quiet markets; try `TIMEFRAME=5m` |

## 10. Safety rules
- Testnet only. Do not set `BINANCE_ENV=mainnet` or `ALLOW_MAINNET=true`; mainnet needs explicit approval from the owner.
- Only one `bot-live` container per symbol and table prefix. Do not run `podman-compose run bot-live` without `python -m grid_bot.tools...` (that would start a second bot).
