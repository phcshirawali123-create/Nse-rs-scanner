# NSE RS Scanner Pro V4

## Included
- NSE Mainboard EQ equity universe from the NSE equity master.
- SME stocks, ETFs and mutual-fund units excluded.
- Daily and Weekly relative-strength calculations vs NIFTY 50.
- StockMojo-inspired colored Leading / Improving / Lagging / Weakening cards.
- Sector rotation chart, All Stocks RS, Top 20 dual-timeframe view, Sector Top 5, Breakout + Volume, CSV exports.
- 24-hour NSE universe cache and 12-hour price-data cache to make repeat browsing faster.
- Larger Yahoo Finance download batches with threaded downloads.

## Deploy from mobile
1. Extract this ZIP on your phone.
2. Open your existing GitHub repository.
3. Replace `app.py` and `requirements.txt` with the files from this folder.
4. Commit changes.
5. Open Streamlit Community Cloud and reboot the existing app.

## Notes
- The first full-universe download can still take time and Yahoo Finance may throttle or omit symbols. Subsequent visits use Streamlit cache for up to 12 hours.
- Press **Refresh all data now** only when you intentionally want to clear cached data and fetch again.
- Sector mapping is limited to symbols explicitly mapped in the app; unmapped stocks remain `Unmapped`.
- RS Rating is a percentile within the downloaded universe, not an official NSE rating.
