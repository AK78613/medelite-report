# Medelite Facility Assessment Report Generator

A Streamlit web app that generates facility assessment 
reports for nursing homes using live CMS Provider Data 
Catalog API data.

## How to Run Locally
pip install -r requirements.txt
streamlit run app.py

## Test CCN
Use CCN 686123 to validate the app.

## Tech Stack
- Python + Streamlit
- CMS Provider Data Catalog API (no API key needed)
- ReportLab (PDF export)
- python-docx (Word export)
- Plotly (charts)

## Deployment
Hosted on Streamlit Cloud.
