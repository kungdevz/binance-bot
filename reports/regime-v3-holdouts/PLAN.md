# Regime-Adaptive Concentrated LIFO & House-Money Alpha v3.0: one-shot hold-out PLAN (R5)

Spec: `.kiro/specs/regime-cashflow-v3/` (R5) · manual: `docs/NEXT_GEN_CASHFLOW_GRID_V3_MANUAL.md` · tool: `grid_bot/tools/regime_v3_report.py`.

Config hash: 0430f3f0327d918e2ae0be05849a9cdd260c74626d297fcccb71b6105c3f0c8d

The hash above is the SHA-256 of the canonical JSON in `runs.json` (the run-set hash): every run's config hash, CSV file and SHA-256, span, warm-up rule, `alpha_enabled`, `period`, spot and perp filters, and the git ids of the code. `run` refuses unless this file is tracked and clean, the run set rebuilt from the current code and data has this hash, and no `.holdout_ran` marker exists.

## Rules
- Zero parameter sweeps. Every constant comes from the manual or decisions D1–D8 (spec README). No parameter changes after results are read.
- Each cohort runs exactly once, in one foreground process. A second run needs `--force --reason` and a documented bug.
- 4 runs per coin: `r_earn` 0.035 (gate baseline) and 0.00 (diagnostic), each at 1.0x and 1.5x fees and slippage. Capital `C_0` = 10,000 USDT per coin.
- Gates use the 0.035 runs (1.0x and 1.5x). The 0.00 pair is reported beside them.
- Warm-up rule: load up to 120 days of history before the span start (clamped to the first row of the file). Scoring starts at `max(span start, exec time of the first ready daily row)`; for spans without a start date (cohorts 1 and 3) scoring starts at the first ready bar. Every frame is cut at the end time before the session sees it.
- Cash-flow audit before any verdict: `max |book_gap|` and `max |coin_gap|` <= 1e-9 on every bar of every run, and an end-to-end reconciliation (core equity change = realized + Earn settled - profit moved into V_alpha + swept to W_cf + unrealized coin value) <= 1e-6 USDT. A run with an error or a failed audit voids its cohort (no verdict).

## Step 7 gates (resolved 2026-12-28; boundaries inclusive)
1. Core total equity MDD <= 25.0%.
2. Operating principal integrity I_op >= 0.80 at every scored bar and >= 1.00 at the end.
3. Cash-flow wallet yield >= 6.5% per year on C_0 at 1.0x costs with `r_earn` 0.035.
4. >= 90.0% positive months over all full scored UTC months (>= 672 scored hours; WAIT and BEAR_CASH_OUT months included, D7).
5. At 1.5x: wallet yield >= 5.0% per year and core MDD <= 25.0%.

Informational (not gates): core MDD <= 20.0%; wallet yield >= 8.0% per year.

## Cohort pass criteria
- **c1**: all 3 coins GO and the equal-weight rollup passes the five hard gates.
- **c2**: all 3 coins GO and the equal-weight rollup passes the five hard gates.
- **c3**: all 8 coins GO.
- **d5**: information only (no decision power).
- **Line**: line GO = cohorts 1, 2 and 3 all GO; the D5 row never counts.
- Coin GO = all five hard gates (on the 0.035 runs). The portfolio rollup is the equal-weight sum of the three coins on shared scored hours (inner join on time; equity, inflow and V_alpha summed; `w_cf` = cumulative shared inflow; I_op weighted by C_0; C_0 = 30,000).

## Cohorts, files and spans
| Cohort | Coins | Spot file | Span | Perp + funding | alpha | period |
|---|---|---|---|---|---|---|
| c1 | BTC, ETH, BNB | `data/<SYM>_1h_pyr_holdout.csv` | first bar → 2021-11-22 (exclusive) | none | False | temporal |
| c2 | BTC, ETH, BNB | `data/<SYM>_1h_pyr_calib.csv` | 2025-12-22 → 2026-12-22 (exclusive) | `<SYM>_PERP_1h_1857d.csv`, `<SYM>_FUNDING_1857d.csv` | True | current |
| c3 | SOL, XRP, LINK, UNI, AVAX, NEAR, AAVE, SUI | `data/<SYM>_1h_harv_xs.csv` | first bar → 2026-12-22 (exclusive) | none | False | current |
| d5 | BTC, ETH, BNB | `data/<SYM>_1h_pyr_calib.csv` | 2021-11-22 → 2025-12-15 (exclusive) | `<SYM>_PERP_1h_1857d.csv`, `<SYM>_FUNDING_1857d.csv` | True | current |

Per-coin files (SHA-256 of the CSV as checked at run time):

| Cohort | Symbol | Spot CSV | SHA-256 |
|---|---|---|---|
| c1 | BTCUSDT | `data/BTCUSDT_1h_pyr_holdout.csv` | `3e32304e9117a78e77e073f9616db415d0fb5705768d3710b7b787467b05e9bf` |
| c1 | ETHUSDT | `data/ETHUSDT_1h_pyr_holdout.csv` | `f0e53f59b9fbc1fe07c9bdee4cbdf6922345adb9358ba39eb2a7b19ce4ec9705` |
| c1 | BNBUSDT | `data/BNBUSDT_1h_pyr_holdout.csv` | `539becade87674b104696e6e947a7b4e8687402e92e47b731a878581a62df046` |
| c2 | BTCUSDT | `data/BTCUSDT_1h_pyr_calib.csv` | `a31afd52e927b8d595b1c2b8e442e5bb53c87ff5a8e9ba07d133bfa56595f6c9` |
| c2 | ETHUSDT | `data/ETHUSDT_1h_pyr_calib.csv` | `3751a64d8bb67fe088482c6da4638be3b6f543f7b85c84325f112131d77ade1d` |
| c2 | BNBUSDT | `data/BNBUSDT_1h_pyr_calib.csv` | `6edbea9db7336653035794c63517238fd3cc2ef6582c271680ed3ebf408a6925` |
| c3 | SOLUSDT | `data/SOLUSDT_1h_harv_xs.csv` | `cb9d8808c493c2250576ce98b128e09383abf94fdd9457de3605ce09357b613c` |
| c3 | XRPUSDT | `data/XRPUSDT_1h_harv_xs.csv` | `96e6fc8455c5baf23a65573b3292ad98243c9deb0d139a7257d1800154b7e808` |
| c3 | LINKUSDT | `data/LINKUSDT_1h_harv_xs.csv` | `24c0ee05bc81b1741d47636ae67950a54dcbdbf4bd1bb9b33005371d8de184a8` |
| c3 | UNIUSDT | `data/UNIUSDT_1h_harv_xs.csv` | `fec3a0803639a0e3322488f5e0b5a8baf2d50418e3f1402ec1170c924b274931` |
| c3 | AVAXUSDT | `data/AVAXUSDT_1h_harv_xs.csv` | `96e949777942143c2e051c4fe26ea1b673b26cfa91159e4865d49445c89c3d09` |
| c3 | NEARUSDT | `data/NEARUSDT_1h_harv_xs.csv` | `cc2c989a70420406db52674c91c77dcb54cc28293766350dc3a9f5a901b5c0b7` |
| c3 | AAVEUSDT | `data/AAVEUSDT_1h_harv_xs.csv` | `8abee3645c09442948ec18d20858f885640069316099043144598e7786fe9ee6` |
| c3 | SUIUSDT | `data/SUIUSDT_1h_harv_xs.csv` | `bc968c9f33ea05c4e27c50e5c4cbff47e188797ab1677f48a2bf3e5707a0ec92` |
| d5 | BTCUSDT | `data/BTCUSDT_1h_pyr_calib.csv` | `a31afd52e927b8d595b1c2b8e442e5bb53c87ff5a8e9ba07d133bfa56595f6c9` |
| d5 | ETHUSDT | `data/ETHUSDT_1h_pyr_calib.csv` | `3751a64d8bb67fe088482c6da4638be3b6f543f7b85c84325f112131d77ade1d` |
| d5 | BNBUSDT | `data/BNBUSDT_1h_pyr_calib.csv` | `6edbea9db7336653035794c63517238fd3cc2ef6582c271680ed3ebf408a6925` |

| Symbol | Perp CSV SHA-256 | Funding CSV SHA-256 |
|---|---|---|
| BTCUSDT | `0ab8de49207651df8000f2e0668fab1effa9ec383680a88af40647006966734b` | `ee0b94e30055577d261f88a5c621a1d709665f777d5df6770d67bb79b57d2369` |
| ETHUSDT | `6a5c50b4fb51c5aa554aaaa1b1610a537847119bbcf95892a5a39597e13bb5b7` | `c91acd3376786f547e0850adba8b835efb6569a4f0e8e52d87450d9a75e00b43` |
| BNBUSDT | `2106fee4142ab26c6216e53ce6441edaad82a77400e4273dc1bb5dc72816fbf2` | `353e7189e975f3fa1012ef0c8f5ae432ac3d1693fd00b50e6db5c59db6bd56ce` |

Perp filters (public USD-M `exchangeInfo` snapshot `grid_bot/strategy/regime_v3/perp_filters.json`, fetched 2026-12-29T12:14:35+00:00); `PerpFilters` use **MARKET_LOT_SIZE (pod orders are market orders)**:

| Symbol | step | min qty | min notional |
|---|---|---|---|
| BTCUSDT | 0.001 | 0.001 | 50.0 |
| ETHUSDT | 0.001 | 0.001 | 20.0 |
| BNBUSDT | 0.01 | 0.01 | 5.0 |

Spot filters are today's (`grid_bot/strategy/harvester/filters.json`), except the BNB tick override 0.0001 for `period` = temporal (cohort 1).

## Run matrix (config hash per run)

| Run id | Config hash | alpha | period | r_earn | cost | Decision |
|---|---|---|---|---|---|---|
| `c1:BTCUSDT:e0.035:x1.0` | `177e0c85d85749c45f1f3331945e521413f2444b5895e95787dffbfccce473d9` | False | temporal | 0.035 | 1.0 | yes |
| `c1:BTCUSDT:e0.035:x1.5` | `8ee8cdecf596c580dfb1e460221359708439e1377b8cc20155ccde1b35ed6961` | False | temporal | 0.035 | 1.5 | yes |
| `c1:BTCUSDT:e0.000:x1.0` | `076142e3d6376553a187fb28339480f03f38eaa4f79ccbca4d550251fff7ef44` | False | temporal | 0.0 | 1.0 | yes |
| `c1:BTCUSDT:e0.000:x1.5` | `ffe7cce385cd2d7e32baf9cad68a1714cf6c1ad41a73c8df4642d93b55fc9d39` | False | temporal | 0.0 | 1.5 | yes |
| `c1:ETHUSDT:e0.035:x1.0` | `ace312c8acec40e0ac8e74a5065060d38633b416c44e76ebfb131f830631d0a3` | False | temporal | 0.035 | 1.0 | yes |
| `c1:ETHUSDT:e0.035:x1.5` | `b5e2d59ac177ee5146df18025b07e450c386012577f1f18db37dee04de4aac97` | False | temporal | 0.035 | 1.5 | yes |
| `c1:ETHUSDT:e0.000:x1.0` | `d01aa59811aac7c1a5a4847207f80e66cd39bad1ca145ca78637fcb512632400` | False | temporal | 0.0 | 1.0 | yes |
| `c1:ETHUSDT:e0.000:x1.5` | `6b5ab0668ad0074770a829a46dbcaa638ba7f04e426454c0ca8e20ca59314b2b` | False | temporal | 0.0 | 1.5 | yes |
| `c1:BNBUSDT:e0.035:x1.0` | `3163be6d1b630d6b77c234e3808a5394657868cc1f9210d18728b156be18684c` | False | temporal | 0.035 | 1.0 | yes |
| `c1:BNBUSDT:e0.035:x1.5` | `21109cf821b150ab5c9e43b841b87988b8adc986ee9cfbeaafb7a60cd6126efb` | False | temporal | 0.035 | 1.5 | yes |
| `c1:BNBUSDT:e0.000:x1.0` | `ec9737961bd0fc66a9b1408708cca25d5f034579ea3f40c667a0b503186d337b` | False | temporal | 0.0 | 1.0 | yes |
| `c1:BNBUSDT:e0.000:x1.5` | `0fbd77e661a4aee5ad00b5496c35e6c880ed2001c324276d47e0bc877a86dab5` | False | temporal | 0.0 | 1.5 | yes |
| `c2:BTCUSDT:e0.035:x1.0` | `dc4e12915859bc7a91d9eb0178815e90d4c70dd74b93f0bd922597cc8b1ff9e9` | True | current | 0.035 | 1.0 | yes |
| `c2:BTCUSDT:e0.035:x1.5` | `363f5f05f836e527bc67a2b073fe6002b6358b72b1e2f4d5cd6842aadc99e200` | True | current | 0.035 | 1.5 | yes |
| `c2:BTCUSDT:e0.000:x1.0` | `383faadc4683f0a0dba46e6f24e100ccebbd9978b21e490e056f77988bc4d289` | True | current | 0.0 | 1.0 | yes |
| `c2:BTCUSDT:e0.000:x1.5` | `c7f7bb49dad270620ffb6f4b4420425a3114b578151ff4884a63c2ee397fefbe` | True | current | 0.0 | 1.5 | yes |
| `c2:ETHUSDT:e0.035:x1.0` | `73a28b0153ebdaaaee46ee34241e47707cbdfb9e4ddc97db09596be875344de5` | True | current | 0.035 | 1.0 | yes |
| `c2:ETHUSDT:e0.035:x1.5` | `b4e24f750ebf6029dd5d67b8990c9f7c47a32c94ffba376a4b9df7c81275d7de` | True | current | 0.035 | 1.5 | yes |
| `c2:ETHUSDT:e0.000:x1.0` | `d5fb311c94bf1484ad713d8607c1394039f182f69fe4dcd79ab198c1b83a931f` | True | current | 0.0 | 1.0 | yes |
| `c2:ETHUSDT:e0.000:x1.5` | `5a8d9ed8d9b1c48c0d9d74610f960390b08acdc685a0b733b612290ca30bf38b` | True | current | 0.0 | 1.5 | yes |
| `c2:BNBUSDT:e0.035:x1.0` | `d419a66357a8b7de9373a62bac5b1881959000bd05d4ff8e1aa6900918bd5d76` | True | current | 0.035 | 1.0 | yes |
| `c2:BNBUSDT:e0.035:x1.5` | `7a0392772452c79d23a0c6defa962ee49219338f0282ebcd5a8d5b32967eb012` | True | current | 0.035 | 1.5 | yes |
| `c2:BNBUSDT:e0.000:x1.0` | `0786cdd298be9885d7a62be375cf951367890b5cf2b914a5635ce7e6a7d043d6` | True | current | 0.0 | 1.0 | yes |
| `c2:BNBUSDT:e0.000:x1.5` | `e800051b2141895fb47e40d24ff09909c2bb63a8f206a2f014ad795b700cc2c2` | True | current | 0.0 | 1.5 | yes |
| `c3:SOLUSDT:e0.035:x1.0` | `0a446d94bc6a191391f3b3fa9ca33f9be6fedb2aaa7c95ae06ce526314eb8890` | False | current | 0.035 | 1.0 | yes |
| `c3:SOLUSDT:e0.035:x1.5` | `f6eb0d8eac422ae714f488d9f2564bef3d455f22698aef16ab13c1f2fd3584a3` | False | current | 0.035 | 1.5 | yes |
| `c3:SOLUSDT:e0.000:x1.0` | `551695ace49bc85347d31e62ea8d0b2f9b91c40b13dcc13b29dfbacd127940e5` | False | current | 0.0 | 1.0 | yes |
| `c3:SOLUSDT:e0.000:x1.5` | `6f71938013e2531fe8fc9d8913745e26513ed5768dacd3d8c84eb0f27e8d9f6b` | False | current | 0.0 | 1.5 | yes |
| `c3:XRPUSDT:e0.035:x1.0` | `8a62d977cb36f20efa4a7614b47960ee4f9acd5c89a6eae7305392989a74649e` | False | current | 0.035 | 1.0 | yes |
| `c3:XRPUSDT:e0.035:x1.5` | `a245b176f4437a38a184eca52c02796d36bf31bad6d612dc4b6073ccc8204c79` | False | current | 0.035 | 1.5 | yes |
| `c3:XRPUSDT:e0.000:x1.0` | `a97756db1ad2fb30046e7181be2da08742c3e34a7cfe1e0a6b90950a25ab5134` | False | current | 0.0 | 1.0 | yes |
| `c3:XRPUSDT:e0.000:x1.5` | `58746ea5820f7fbbab704235458ecbc39e391e76992b6d40ddc6f556775a361e` | False | current | 0.0 | 1.5 | yes |
| `c3:LINKUSDT:e0.035:x1.0` | `b47e20259549cd62f0bdd6c3b030bc95a91bd986f2cf47313802ca146fd61b0f` | False | current | 0.035 | 1.0 | yes |
| `c3:LINKUSDT:e0.035:x1.5` | `94d154b150b82e3e1782a828e8e98df7bc0e3b027f50df6a917d0cef1c383276` | False | current | 0.035 | 1.5 | yes |
| `c3:LINKUSDT:e0.000:x1.0` | `255474ce05f1c32f2fb03d97ca15c0cd7dc59127a0f5c2b35aa05366b0a6e9a9` | False | current | 0.0 | 1.0 | yes |
| `c3:LINKUSDT:e0.000:x1.5` | `a4baf0aedab0786950500bdbb6fda3105c584fae4d935fee73feb4083438da15` | False | current | 0.0 | 1.5 | yes |
| `c3:UNIUSDT:e0.035:x1.0` | `9462939c413a724962e7b677a84511a683602603dfef4ce6eab8a1973a3a33f9` | False | current | 0.035 | 1.0 | yes |
| `c3:UNIUSDT:e0.035:x1.5` | `75a74ca26c5b388f734506a56e9e115dda6007399c97256c218ff0ef8f9711ff` | False | current | 0.035 | 1.5 | yes |
| `c3:UNIUSDT:e0.000:x1.0` | `2ae18f159e219da8129550fa5ea3963bd38a7734e8233650b9c1e64e5aee6f4c` | False | current | 0.0 | 1.0 | yes |
| `c3:UNIUSDT:e0.000:x1.5` | `a5989035c2f08d3f31973c004daba9c37288aad162d59619481332466f0ab7dc` | False | current | 0.0 | 1.5 | yes |
| `c3:AVAXUSDT:e0.035:x1.0` | `70a0f9938bf2ddd93d35e7c0edc11895dccb65af575bbe2605a49a7fb40ffbd9` | False | current | 0.035 | 1.0 | yes |
| `c3:AVAXUSDT:e0.035:x1.5` | `19bc53c21215389707646d5ab902ab2c19366c0b27636b167225610763e3f4a2` | False | current | 0.035 | 1.5 | yes |
| `c3:AVAXUSDT:e0.000:x1.0` | `9f1cefec28575966299e6514953c1a7810e557db93d69cdffa3c2933ecd95555` | False | current | 0.0 | 1.0 | yes |
| `c3:AVAXUSDT:e0.000:x1.5` | `17873e9ee8b35bac2bb61ffcb9d9f50971fe2a3c7d1954b1e51924533da14d2f` | False | current | 0.0 | 1.5 | yes |
| `c3:NEARUSDT:e0.035:x1.0` | `b17cf8ebc364656a351dfa442c060fe097fa3c094e45adc4d4e07a9784c8bde0` | False | current | 0.035 | 1.0 | yes |
| `c3:NEARUSDT:e0.035:x1.5` | `c0c5eba5c873539d02cba5c0d2a98718c218e8d2ee7c0ac6b0252b918c3ccdb5` | False | current | 0.035 | 1.5 | yes |
| `c3:NEARUSDT:e0.000:x1.0` | `ab70022dac225f8fffaae1015b0ed75102b81af5ed94154b792a598d3070accc` | False | current | 0.0 | 1.0 | yes |
| `c3:NEARUSDT:e0.000:x1.5` | `7217246e4a718d6b4b2b20c84a90d6076f786bc97b41365aee942bc34adaeea4` | False | current | 0.0 | 1.5 | yes |
| `c3:AAVEUSDT:e0.035:x1.0` | `eed5858d9309e20f79d2ba784d9d1fdc38552a427e535f964d8bf498b5d917e4` | False | current | 0.035 | 1.0 | yes |
| `c3:AAVEUSDT:e0.035:x1.5` | `6aebefe4534f45237e5e63cdbd70b6bc23f401ee33ae65b11882b5afb54df890` | False | current | 0.035 | 1.5 | yes |
| `c3:AAVEUSDT:e0.000:x1.0` | `b83cb2fa14b3b23e059463aa640adea83416f22ce098bb9784acb8401b74a480` | False | current | 0.0 | 1.0 | yes |
| `c3:AAVEUSDT:e0.000:x1.5` | `7662383c1c1e43e7560009b02795911ae044847938a4af650438e6cf6299cdda` | False | current | 0.0 | 1.5 | yes |
| `c3:SUIUSDT:e0.035:x1.0` | `18d703db534a96f5a112b64099260a2e726a641d0cb5e00657295ae814d13558` | False | current | 0.035 | 1.0 | yes |
| `c3:SUIUSDT:e0.035:x1.5` | `e44fabf8f559206b777afb1a2495fba991cd2393cd56bfde5e1b138e2e1f7cbb` | False | current | 0.035 | 1.5 | yes |
| `c3:SUIUSDT:e0.000:x1.0` | `be788b0d2020f326dd03159523ec44eea081da5a8b0373643094ed7cd50c53c8` | False | current | 0.0 | 1.0 | yes |
| `c3:SUIUSDT:e0.000:x1.5` | `bf065b07fa940273f128bf5658ff61bddd984cc7bb2c34c76be6098661697875` | False | current | 0.0 | 1.5 | yes |
| `d5:BTCUSDT:e0.035:x1.0` | `dc4e12915859bc7a91d9eb0178815e90d4c70dd74b93f0bd922597cc8b1ff9e9` | True | current | 0.035 | 1.0 | information only |
| `d5:BTCUSDT:e0.035:x1.5` | `363f5f05f836e527bc67a2b073fe6002b6358b72b1e2f4d5cd6842aadc99e200` | True | current | 0.035 | 1.5 | information only |
| `d5:BTCUSDT:e0.000:x1.0` | `383faadc4683f0a0dba46e6f24e100ccebbd9978b21e490e056f77988bc4d289` | True | current | 0.0 | 1.0 | information only |
| `d5:BTCUSDT:e0.000:x1.5` | `c7f7bb49dad270620ffb6f4b4420425a3114b578151ff4884a63c2ee397fefbe` | True | current | 0.0 | 1.5 | information only |
| `d5:ETHUSDT:e0.035:x1.0` | `73a28b0153ebdaaaee46ee34241e47707cbdfb9e4ddc97db09596be875344de5` | True | current | 0.035 | 1.0 | information only |
| `d5:ETHUSDT:e0.035:x1.5` | `b4e24f750ebf6029dd5d67b8990c9f7c47a32c94ffba376a4b9df7c81275d7de` | True | current | 0.035 | 1.5 | information only |
| `d5:ETHUSDT:e0.000:x1.0` | `d5fb311c94bf1484ad713d8607c1394039f182f69fe4dcd79ab198c1b83a931f` | True | current | 0.0 | 1.0 | information only |
| `d5:ETHUSDT:e0.000:x1.5` | `5a8d9ed8d9b1c48c0d9d74610f960390b08acdc685a0b733b612290ca30bf38b` | True | current | 0.0 | 1.5 | information only |
| `d5:BNBUSDT:e0.035:x1.0` | `d419a66357a8b7de9373a62bac5b1881959000bd05d4ff8e1aa6900918bd5d76` | True | current | 0.035 | 1.0 | information only |
| `d5:BNBUSDT:e0.035:x1.5` | `7a0392772452c79d23a0c6defa962ee49219338f0282ebcd5a8d5b32967eb012` | True | current | 0.035 | 1.5 | information only |
| `d5:BNBUSDT:e0.000:x1.0` | `0786cdd298be9885d7a62be375cf951367890b5cf2b914a5635ce7e6a7d043d6` | True | current | 0.0 | 1.0 | information only |
| `d5:BNBUSDT:e0.000:x1.5` | `e800051b2141895fb47e40d24ff09909c2bb63a8f206a2f014ad795b700cc2c2` | True | current | 0.0 | 1.5 | information only |

## Code fingerprint (git ids at the plan commit)

- `grid_bot/strategy/regime_v3`: `518453694c6827a77029cc7050035f76379fbc13`
- `grid_bot/strategy/harvester`: `e664bb7f47d10f6724d3119bf39840d065c5e4af`
- `grid_bot/strategy/pyramid`: `512ed8ef5224a2f87f3318b3b9107eedfda8cb8d`
- `grid_bot/tools/regime_v3_report.py`: `7eef560c4dd939fc7f1cf46f89af16d527f3ac28`
- `grid_bot/tools/pyramid_guard.py`: `0e5bea6ca3cacf6b0c0df897061d6a07e52c28e1`

## Disclosures
- The 2025-12-22 → 2026-12-22 span was seen by Pyramid study diagnostics (windows up to 2026-11-22), so cohort 2 is not fully clean.
- Cohort 1 has no perp data (the files start 2021-11-22): the pod is off and the split is 70/30/0 (D6). The 2017-2021 files had their first 100 warm-up days and an R2 data check read earlier; no study scored them.
- Tier B (cohort 3) is a 2026 survivor list: survivorship bias flatters it. SUI is scored after its own warm-up from 2023-05-03 12:00.
- Spot filters are today's snapshot except the BNB tick override. Perp filters are today's snapshot.
- Klines have about 28 outage gaps (2017-2026), the same hours on all coins. Days with gaps are dropped by the complete-24h-day rule (R1).
- The D5 row (2021-11-22 → 2025-12-15, seen) runs once for information; it has no decision power. Its scoring starts at the first ready bar (about 2021-12-12) because the file holds only 100 days before 2021-11-22.
- Funding rows marked `Estimated` (the month after the last published archive file) are an estimate; their count in each scored span is reported in `results.json`.
- The end-to-end reconciliation tolerance (1e-6 USDT) is looser than the per-bar 1e-9 gap limit because the 1e-9 limit was only shown on 1-year synthetic runs (<= 3.7e-12); 4-year real runs are longer.
- Wallet yield = W_cf_end / C_0 x 8760 / scored hours (simple annual rate).

