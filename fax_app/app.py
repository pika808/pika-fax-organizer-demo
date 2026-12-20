import streamlit as st
import os
import re
import json
from pathlib import Path
from datetime import datetime
import fitz  # pymupdf
from PIL import Image
import io

# Optional: try OCR
try:
    import pytesseract
    OCR_AVAILABLE = True
except ImportError:
    OCR_AVAILABLE = False

st.set_page_config(page_title="Pika's Patient Fax Organizer", page_icon="📠", layout="wide")

# Persistent state file
STATE_FILE = Path("data/read_status.json")
STATE_FILE.parent.mkdir(exist_ok=True)

def load_status():
    if STATE_FILE.exists():
        with open(STATE_FILE) as f:
            return json.load(f)
    return {}

def save_status(status):
    with open(STATE_FILE, "w") as f:
        json.dump(status, f, indent=2)

def extract_text_from_pdf(path):
    try:
        doc = fitz.open(path)
        text = ""
        for page in doc:
            text += page.get_text()
        doc.close()
        if len(text.strip()) < 50 and OCR_AVAILABLE:
            # fallback OCR on first page as image
            doc = fitz.open(path)
            pix = doc[0].get_pixmap()
            img = Image.open(io.BytesIO(pix.tobytes("png")))
            text = pytesseract.image_to_string(img)
            doc.close()
        return text
    except Exception as e:
        return f"[Error reading file: {e}]"

def extract_text_from_tiff(path):
    if not OCR_AVAILABLE:
        return "[OCR not available for TIFF]"
    try:
        img = Image.open(path)
        return pytesseract.image_to_string(img)
    except Exception as e:
        return f"[Error reading TIFF: {e}]"

def extract_text(path):
    path = Path(path)
    if path.suffix.lower() == ".pdf":
        return extract_text_from_pdf(path)
    elif path.suffix.lower() in [".tif", ".tiff"]:
        return extract_text_from_tiff(path)
    return ""

def detect_patient_name(text, filename):
    # Look for patterns like FIRST MIDDLE LAST or FIRST_MIDDLE_LAST
    # Prefer explicit "Patient: NAME" then fallback to filename
    patterns = [
        r"Patient:\s*([A-Z][A-Z\s]+(?:DOE|SMITH|GARCIA|JONES|WILLIAMS|BROWN|DAVIS|MILLER|WILSON|MOORE|TAYLOR|ANDERSON|THOMAS|JACKSON|WHITE|HARRIS|MARTIN|THOMPSON|GARCIA|MARTINEZ|ROBINSON|CLARK|RODRIGUEZ|LEWIS|LEE|WALKER|HALL|ALLEN|YOUNG|HERNANDEZ|KING|WRIGHT|LOPEZ|HILL|SCOTT|GREEN|ADAMS|BAKER|GONZALEZ|NELSON|CARTER|MITCHELL|PEREZ|ROBERTS|TURNER|PHILLIPS|CAMPBELL|PARKER|EVANS|EDWARDS|COLLINS|STEWART|SANCHEZ|MORRIS|ROGERS|REED|COOK|MORGAN|BELL|MURPHY|BAILEY|RIVERA|COOPER|RICHARDSON|COX|HOWARD|WARD|TORRES|PETERSON|GRAY|RAMIREZ|JAMES|WATSON|BROOKS|KELLY|SANDERS|PRICE|BENNETT|WOOD|BARNES|ROSS|HENDERSON|COLEMAN|JENKINS|PERRY|POWELL|LONG|PATTERSON|HUGHES|FLORES|WASHINGTON|BUTLER|SIMMONS|FOSTER|GONZALES|BRYANT|ALEXANDER|RUSSELL|GRIFFIN|DIAZ|HAYES))",
        r"([A-Z]{2,}_[A-Z]{2,}_[A-Z]{2,})",  # JOHN_SMITH_DOE style
    ]
    for pat in patterns:
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            name = m.group(1).strip().upper().replace(" ", "_")
            # normalize to FIRST_MIDDLE_LAST if possible
            parts = [p for p in name.split("_") if p]
            if len(parts) >= 3:
                return "_".join(parts[:3])
            return name
    # fallback from filename
    base = Path(filename).stem.upper()
    m = re.search(r"([A-Z]+_[A-Z]+_[A-Z]+)", base)
    if m:
        return m.group(1)
    return "UNKNOWN_PATIENT"

def detect_date(text, filename):
    # simple date extraction
    date_patterns = [
        r"(January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},\s+\d{4}",
        r"(\d{1,2}/\d{1,2}/\d{4})",
        r"(\d{4}-\d{2}-\d{2})",
    ]
    for pat in date_patterns:
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            return m.group(0)
    # from filename
    m = re.search(r"(\d{4}[-_]\d{2}[-_]\d{2})", filename)
    if m:
        return m.group(1).replace("_", "-")
    return "Unknown date"

URGENT_KEYWORDS = [
    "urgent", "stat", "emergency", "critical", "immediate", "asap",
    "chest pain", "stroke", "bleeding", "unresponsive", "severe",
    "call immediately", "needs attention", "priority"
]

def is_urgent(text):
    lower = text.lower()
    return any(kw in lower for kw in URGENT_KEYWORDS)

def simple_summary(text, date):
    # Extractive fallback (replace with Ollama later)
    lines = [l.strip() for l in text.splitlines() if l.strip() and len(l.strip()) > 20]
    key = lines[:6] if lines else ["No extractable content."]
    return f"**Date: {date}**\n" + "\n".join(f"- {l}" for l in key[:5])

# ---------------- UI ----------------

st.warning("**DEMO MODE — FAKE DATA ONLY**  \nThis version contains only synthetic test faxes. Do not upload real patient information.")

st.title("📠 Pika's Patient Fax Organizer")
st.caption("Fully local • HIPAA-conscious • Works with PDFs & TIFFs")

st.sidebar.header("Settings")
default_folder = "samples" if Path("samples").exists() else str(Path(__file__).parent / "samples")
folder_path = st.sidebar.text_input("Folder path containing faxes", value=default_folder)
use_ollama = st.sidebar.checkbox("Use local Ollama for summaries (recommended)", value=False)
ollama_model = st.sidebar.text_input("Ollama model", value="llama3.1:8b") if use_ollama else None

if st.sidebar.button("Scan / Refresh Folder") or "patients" not in st.session_state:
    status = load_status()
    patients = {}
    folder = Path(folder_path)
    if not folder.exists():
        st.error(f"Folder not found: {folder}")
    else:
        files = list(folder.glob("*.pdf")) + list(folder.glob("*.tif")) + list(folder.glob("*.tiff"))
        progress = st.progress(0)
        for i, fpath in enumerate(files):
            text = extract_text(fpath)
            patient = detect_patient_name(text, fpath.name)
            date = detect_date(text, fpath.name)
            urgent = is_urgent(text)
            file_id = str(fpath.resolve())
            read = status.get(file_id, False)
            if patient not in patients:
                patients[patient] = []
            patients[patient].append({
                "path": str(fpath),
                "name": fpath.name,
                "date": date,
                "text": text,
                "urgent": urgent,
                "read": read,
                "file_id": file_id
            })
            progress.progress((i + 1) / max(len(files), 1))
        # sort faxes by date-ish
        for p in patients:
            patients[p].sort(key=lambda x: x["date"])
        st.session_state.patients = patients
        st.session_state.status = status
        st.success(f"Found {len(files)} faxes for {len(patients)} patients.")

if "patients" in st.session_state:
    patients = st.session_state.patients
    status = st.session_state.status

    # Patient list with alerts
    st.subheader("Patients")
    cols = st.columns([3, 1, 1])
    cols[0].write("**Patient**")
    cols[1].write("**Status**")
    cols[2].write("**Urgent**")

    for patient, faxes in sorted(patients.items()):
        unread = any(not f["read"] for f in faxes)
        has_urgent = any(f["urgent"] and not f["read"] for f in faxes)
        status_icon = "🟡 New" if unread else "🟢 Read"
        urgent_icon = "🔴 URGENT" if has_urgent else ""
        with st.container():
            c1, c2, c3, c4 = st.columns([3, 1, 1, 1])
            c1.write(f"**{patient.replace('_', ' ')}**" if unread else patient.replace("_", " "))
            c2.write(status_icon)
            c3.write(urgent_icon)
            if c4.button("Open", key=f"open_{patient}"):
                st.session_state.selected = patient

    # Detail view
    if "selected" in st.session_state:
        patient = st.session_state.selected
        st.divider()
        st.header(patient.replace("_", " "))
        faxes = patients[patient]
        st.write(f"{len(faxes)} fax(es)")

        for fax in faxes:
            with st.expander(f"{fax['date']} — {fax['name']}" + (" 🔴 URGENT" if fax["urgent"] else ""), expanded=not fax["read"]):
                st.write(simple_summary(fax["text"], fax["date"]))
                if not fax["read"]:
                    if st.button("Mark as Read", key=f"read_{fax['file_id']}"):
                        status[fax["file_id"]] = True
                        fax["read"] = True
                        save_status(status)
                        st.rerun()
                else:
                    st.caption("Marked as read")

        # Optional Ollama summary of all
        if use_ollama and st.button("Generate full patient summary with Ollama"):
            combined = "\n\n".join([f"Date: {f['date']}\n{f['text'][:1500]}" for f in faxes])
            prompt = f"Summarize the following patient faxes chronologically. Be concise, list key findings by date, and highlight any urgent items.\n\n{combined}"
            try:
                import subprocess
                result = subprocess.run(
                    ["ollama", "run", ollama_model, prompt],
                    capture_output=True, text=True, timeout=120
                )
                st.markdown(result.stdout or result.stderr)
            except Exception as e:
                st.error(f"Ollama not available or error: {e}. Using extractive summary instead.")
                st.write("Install Ollama and pull the model for better summaries.")

st.sidebar.markdown("---")
st.sidebar.info("For production: run `streamlit run app.py` locally. Install Tesseract for OCR on scanned TIFFs. Use Ollama for high-quality summaries.")
