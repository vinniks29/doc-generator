import base64, io, os, tempfile
from fastapi import FastAPI, UploadFile, File, HTTPException, Header
from fastapi.responses import JSONResponse

from pdfminer.high_level import extract_text as pdf_extract_text
from pdf2image import convert_from_bytes
import pytesseract
from PIL import Image

import pandas as pd
import docx  # python-docx
import docx2txt

app = FastAPI(title="Doc → Text Extractor")

MIN_PDF_TEXT_CHARS = int(os.getenv("MIN_PDF_TEXT_CHARS", "100"))
MAX_PAGES_OCR      = int(os.getenv("MAX_PAGES_OCR", "5"))
REQUIRE_API_KEY    = os.getenv("API_KEY") is not None

def require_key(x_api_key: str | None):
    if not REQUIRE_API_KEY:
        return
    if not x_api_key or x_api_key != os.getenv("API_KEY"):
        raise HTTPException(status_code=401, detail="Invalid API key")

@app.get("/healthz")
def healthz():
    return {"ok": True}

def read_pdf(bytes_data: bytes) -> str:
    # Try text layer first
    text = pdf_extract_text(io.BytesIO(bytes_data)) or ""
    if len(text.strip()) >= MIN_PDF_TEXT_CHARS:
        return text
    # OCR first N pages
    pages = convert_from_bytes(bytes_data, fmt="png", first_page=1, last_page=MAX_PAGES_OCR)
    ocr_text = [pytesseract.image_to_string(pg) for pg in pages]
    return "\n".join(ocr_text).strip()

def read_docx(bytes_data: bytes) -> str:
    # prefer docx2txt
    with tempfile.NamedTemporaryFile(suffix=".docx", delete=True) as tmp:
        tmp.write(bytes_data); tmp.flush()
        try:
            txt = docx2txt.process(tmp.name)
            if txt and txt.strip():
                return txt
        except Exception:
            pass
    # fallback: python-docx
    with io.BytesIO(bytes_data) as f:
        d = docx.Document(f)
        return "\n".join(p.text for p in d.paragraphs)

def read_xlsx_like(bytes_data: bytes) -> dict:
    csvs = {}
    xls = pd.ExcelFile(io.BytesIO(bytes_data))
    for sheet in xls.sheet_names:
        df = xls.parse(sheet)
        csvs[sheet] = df.to_csv(index=False)
    return csvs

def read_image(bytes_data: bytes) -> str:
    img = Image.open(io.BytesIO(bytes_data))
    return pytesseract.image_to_string(img)

def ext_from_name(name: str) -> str:
    return (name or "").lower().rsplit(".", 1)[-1] if "." in (name or "") else ""

def extract_any(filename: str, bytes_data: bytes) -> dict:
    ext = ext_from_name(filename)
    if ext == "pdf":
        text = read_pdf(bytes_data)
        return {"text": text, "csv_sheets": {}}
    if ext in ("docx",):
        text = read_docx(bytes_data)
        return {"text": text, "csv_sheets": {}}
    if ext in ("xlsx", "xls"):
        csvs = read_xlsx_like(bytes_data)
        joined = "\n\n".join(f"# Sheet: {k}\n{v}" for k, v in csvs.items())
        return {"text": joined, "csv_sheets": csvs}
    if ext in ("png", "jpg", "jpeg", "tif", "tiff", "bmp"):
        text = read_image(bytes_data)
        return {"text": text, "csv_sheets": {}}
    # fallback: treat like PDF
    text = read_pdf(bytes_data)
    return {"text": text, "csv_sheets": {}}

@app.post("/extract_b64")
def extract_b64(payload: dict, x_api_key: str | None = Header(default=None)):
    require_key(x_api_key)
    try:
        name = payload.get("filename") or "file.bin"
        content_b64 = payload["content_base64"]
        raw = base64.b64decode(content_b64)
        result = extract_any(name, raw)
        return JSONResponse({"filename": name, **result})
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/extract")
async def extract(file: UploadFile = File(...), x_api_key: str | None = Header(default=None)):
    require_key(x_api_key)
    try:
        data = await file.read()
        result = extract_any(file.filename, data)
        return JSONResponse({"filename": file.filename, **result})
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
