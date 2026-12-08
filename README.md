# NSE RS Scanner Pro V3 — Full NSE Equity Universe

## Install / deploy
Replace the repository's `app.py` and `requirements.txt` with these files, commit, then reboot the existing Streamlit Cloud app.

## What changed
- Downloads NSE's official main-board securities register at runtime and includes securities with series `EQ`.
- Optional experimental SME universe.
- Downloads Yahoo Finance price history in batches.
- Daily/Weekly RS, all-scored-stocks table and CSV, Top 20, breakout/volume scan.
- Sector mapping is provided only for the explicitly mapped symbols. Other securities are labelled `Unmapped` until a verified sector/index membership file is added.

## Important limitations
"All universe" means all securities in the NSE main-board EQ register, not all actively traded/liquid stocks. Yahoo Finance coverage is incomplete and large batch scans can be throttled or slow. NSE's securities master does not itself supply full sector/index membership. SME inclusion is experimental. Use minimum price/volume filters to narrow the scan. Data is for research, not trading execution or advice.
