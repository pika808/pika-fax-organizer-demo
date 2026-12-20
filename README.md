# Local Patient Fax Organizer

User-friendly local Streamlit app for sorting and summarizing patient faxes (PDFs + TIFFs).  
Designed for non-technical users and HIPAA-conscious workflows (everything stays on the machine).

## Features
- Folder picker / path input
- Patient detection from name patterns (FIRST_MIDDLE_LAST style, e.g. JOHN_SMITH_DOE)
- Groups all faxes per patient across time
- Unread alerts (🟡 New / 🟢 Read)
- Urgent keyword flagging (🔴)
- Date-broken summaries
- Optional local Ollama LLM for better summaries
- Persistent read/unread status

## Hardware for best experience (Ollama)
- Recommended: 16–24 GB VRAM GPU + 64 GB system RAM
- Good: RTX 4070/4080 class or better
- Models: `llama3.1:8b` (fast) or larger if you have the VRAM

## Run locally
```bash
# Install once
pip install streamlit pymupdf pytesseract pillow python-dateutil
# Install Tesseract OCR system package for scanned TIFFs
# Install Ollama from ollama.com then: ollama pull llama3.1:8b

cd fax_app
streamlit run app.py
```
Open http://localhost:8501

## Google Colab testing
1. Upload the `fax_app` folder (or just `app.py` + `samples/`) to Colab.
2. Install deps in a cell:
```python
!pip install streamlit pymupdf pytesseract pillow reportlab python-dateutil
!apt-get install -y tesseract-ocr
```
3. Run with:
```python
!streamlit run app.py --server.port 8501 --server.address 0.0.0.0 &
```
4. Use the Colab proxy URL that appears, or ngrok if preferred.

Sample faxes are in `samples/` (fake names and data only).

## Urgent handling recommendations
- Start with in-app red flags + dedicated urgent list.
- Avoid pasting PHI into regular email/SMS.
- Safe later option: generic “new urgent item — open the local app” notification only.
- Optional desktop notifications or sound alerts.

## Next steps
- Plug in Ollama for richer summaries (code already has the hook).
- Add folder browser widget for pure point-and-click.
- Add patient folder creation / move files.
- Add more robust date parsing and OCR preprocessing.
