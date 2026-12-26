# Zippto Night Owl: are late-night orders making or losing money?

**Live dashboard:** https://zippto-night-owl-kwp65ejzs7h6smvrreyb5h.streamlit.app

## Business problem
Zippto launched 00:00 to 04:00 IST delivery and waived the fee for a random half of users. Is night delivery profitable, do customers repeat, and does free delivery raise night orders?

## Key findings (28 September to 22 November 2026)
- Contribution margin per order: night −₹21.52, day ₹97.17
- Worst city: Hyderabad, −₹52.14 per night order
- Night repeat rate: 85.72%
- Free delivery: +14.86% night orders per assigned user, but 31% less margin per user before store cost

## Data and cleaning
340,249 raw order rows. City spellings fixed, UTC converted to IST, 3,702 duplicates and 900 test rows removed, refunds linked by `order_id` (suffix `-R`). Result: 316,981 delivered orders. The raw dataset is not included; the CSVs here are summaries.

## Files
- `zippto.ipynb`: analysis notebook
- `q1_q12_queries.sql`: DuckDB SQL for all 12 questions
- `app.py`: Streamlit dashboard

## Run
```
pip install -r requirements.txt
streamlit run app.py
```

## Recommendation
End free night delivery, pilot fewer night stores in Hyderabad and Gurugram, and review against break-even after 8 weeks.

## Tools
Python, pandas, DuckDB, Streamlit, Plotly. AI assistance (Claude) was used for code and drafting.
