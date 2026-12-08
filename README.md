# NSE RS Scanner V3 — Full NSE Equity Universe

## Files
- `app.py` — Streamlit dashboard
- `requirements.txt` — Python dependencies

## Deploy
Upload all files to the root of your GitHub repository and set the Streamlit main file path to `app.py`.

## Daily refresh behavior
- The app uses Streamlit caching to avoid downloading the full universe on every rerun.
- The refresh cache key changes by India Standard Time date and by a pre-close/post-close session.
- After 4:15 PM IST, the first app visit or browser reload uses a new post-close cache slot and downloads the latest available Yahoo Finance history.
- Use **Refresh all data now** in the sidebar to force a new download.
- Streamlit Community Cloud does not guarantee a scheduled job while an app is sleeping or not being visited. This setup refreshes on the first visit/reload in the post-close window; it is not a guaranteed background cron job.
- Yahoo Finance data can be delayed, incomplete, or rate-limited. Failed tickers are excluded from calculations.

## Notes
- Main universe: NSE main-board EQ securities. SME is optional/experimental.
- Sector labels are only assigned for symbols present in the built-in mapping; other symbols appear as `Unmapped`.
- This is a research scanner, not investment advice.
