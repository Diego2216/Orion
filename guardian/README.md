# V2.0 — offline research only
Preserved V1: guardian.py and test_guardian.py. Run from guardian/:
```
python -m unittest -v
python research.py /path/replay_events.json /path/ticks-directory --out ./research_output
```
Uses only completed candles and tick buckets strictly prior to entry; local timezone fixed UTC-3. Thresholds based on fixed numerical grid or chronological training quantiles (until 14 Dec). Candidates ranked on training net with 50% minimum retained trades and training drawdown not above baseline. Family leaders frozen before evaluation on 15–23 Dec. Missing features veto (fail closed). Descriptive family leaders failing eligibility are labelled. Historical test period has already been examined in prior research; no truly untouched data. This veto-only method does not re-run PortsRobust, change exits or model interactions between trades; execution risk, spread/slippage, and exact intrabar sequencing remain unverified. Real data and individual research outputs must remain local; not committed. No real orders.
