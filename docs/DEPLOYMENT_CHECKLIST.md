# Deployment & Submission Checklist

## 1. Streamlit Community Cloud Deployment
1. Open [share.streamlit.io](https://share.streamlit.io) and sign in with GitHub.
2. Select repository: `Vankudoth-Sunil-Kumar/zippto-night-owl-genai-analytics`, branch: `main`, main file: `app.py`.
3. *(Optional)* Add `OPENAI_API_KEY` in **App Settings → Secrets** for live LLM mode; otherwise Page 6 runs in clearly labelled **Deterministic Fallback Mode**.
4. Verify the deployed URL opens in an **incognito browser window** without login.

## 2. Pre-Submission Verification
- [x] Public GitHub repository with structured commit history.
- [x] All 17 `pytest` checks passing (`pytest -v`).
- [x] Database rebuild verified (`python scripts/rebuild_db.py`).
- [x] All 12 business questions and 1-page CFO memo in `REPORT.md` match dashboard numbers.
- [x] Live Streamlit dashboard URL tested in incognito and added to `README.md`: https://zippto-night-owl-avvd8tk3ybcnc88anrenh7.streamlit.app/
