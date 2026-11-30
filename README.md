# USD/INR Currency Economics Dashboard

Streamlit dashboard: PPP & misalignment, interest rate parity & carry trade, International Fisher Effect.
Data: `data/USD_INR_Master_Dataset.csv` (FRED, monthly, Nov 2021 - Mar 2025).

## Run on your computer
1. Install Python 3.10+ from https://www.python.org/downloads/ (tick "Add Python to PATH" on Windows).
2. Put all these files in one folder `usdinr-dashboard` (keep the `data` subfolder with the CSV inside it).
3. Open a terminal in that folder and run:
   ```
   pip install -r requirements.txt
   streamlit run app.py
   ```
4. Your browser opens at http://localhost:8501 (open it manually if not).
5. Optional: `python test_calcs.py` re-runs the calculation checks.

## Deploy online (for submission)
1. Create a free GitHub account and a new **public** repository.
2. Upload `app.py`, `calcs.py`, `requirements.txt`, `README.md`, `test_calcs.py` and the `data` folder (Add file > Upload files).
3. Go to https://share.streamlit.io, sign in with GitHub, click **Create app**.
4. Choose your repository, branch `main`, main file `app.py`, then **Deploy**.
5. After ~2 minutes you get a URL like `https://your-app-name.streamlit.app`. Submit that link.
