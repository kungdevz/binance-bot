# R5 – Fills: requirements

Section R5 of [pyramid-grid](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

1. A grid buy SHALL fill when low ≤ B × (1 − 0.03%); a sell when high ≥ S × (1 + 0.03%). Both fill at the trigger price.
2. The bar path SHALL be open → low → high → close on up bars and open → high → low → close on down bars. An adverse-path option SHALL exist. Several fills per bar are allowed.
3. Grid fills SHALL pay the maker fee (0.1%), with the buy fee taken in coin.
4. Bulk unlock fills SHALL pay the taker fee plus the manual's 3-part slippage, with 1m ATR = 1h ATR ÷ √60.
5. Gap fills SHALL happen at the next bar's open.
