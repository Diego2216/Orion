# ORION — UI design & offline research
Private workspace. Root = isolated Builder design preview; guardian/ = independent offline research engine. No real replay, raw financial data, credentials or broker integration are committed. No deployment or execution of orders.

## Preview
Run `npm run dev` (Node, zero dependencies) on port 3000. Synthetic sample only, deliberately coarse; no data source connected. Do not copy the mock JSON to Tiago's production terminal.

## Builder
Connect ONLY the private Diego2216/Orion repository and work on design/builder-v2. Use design/BUILDER_PROMPT.md. Modify theme and presentational HTML only; export the diff for Tiago to review with Antigravity. The original operational JS is preserved in index.html (the additional preview guard/bootstrap must NOT be merged into production). Main is a checkpoint, not production.

## Loss Guardian
See guardian/README.md. Original research V1 code and tests retained. V2 only researches historical veto rules, no new signals, no integration. Real inputs stay local.
