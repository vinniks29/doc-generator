# Doc → Text Extractor (Render)

A tiny FastAPI service that converts PDF/DOCX/XLS/XLSX/Images into **plain text** (and CSV for spreadsheets). 
Perfect as a pre-processor for Salesforce → OpenAI structured extraction.

## Deploy on Render (Docker)

1. Fork this repo to GitHub.
2. In Render: **New > Web Service > Build & Deploy from a Git repository** (or **Blueprint** with `render.yaml`).
3. Pick a plan:
   - **Free** (sleeps) for testing
   - **Starter** for production (no cold start)
4. After deploy, copy your **API_KEY** from Render → Service → Environment.

## Endpoints

- `GET /healthz` → `{"ok": true}`
- `POST /extract_b64` (recommended for Salesforce)
  ```json
  { "filename": "order.pdf", "content_base64": "<base64 bytes>" }
  ```
  **Headers:** `X-API-Key: <your key>`
- `POST /extract` (multipart upload, great for curl/Postman)
  Form field: `file=<binary>`

**Response**
```json
{
  "filename": "order.pdf",
  "text": "...plain text here...",
  "csv_sheets": { "Sheet1": "a,b,c\n1,2,3\n" }  // only for Excel inputs
}
```

## Local run (Docker)

```bash
docker build -t doc-extractor .
docker run -p 8080:8080 -e API_KEY=devkey doc-extractor
curl http://localhost:8080/healthz
```

## Salesforce wiring

1. Create a **Named Credential**:
   - **Name:** `DocExtractor`
   - **URL:** `https://<your-service>.onrender.com`
   - **Auth:** No Auth
   - **Custom Header:** `X-API-Key` = your key (set on the Named Credential so Apex doesn’t need to add it).

2. Apex callout snippet:
```apex
Http h = new Http();
HttpRequest req = new HttpRequest();
req.setMethod('POST');
req.setEndpoint('callout:DocExtractor/extract_b64');
req.setHeader('Content-Type','application/json');
req.setTimeout(120000);

String b64 = EncodingUtil.base64Encode(cv.VersionData); // from ContentVersion
Map<String,Object> body = new Map<String,Object>{
    'filename' => fileName,
    'content_base64' => b64
};
req.setBody(JSON.serialize(body));

HttpResponse res = h.send(req);
if (res.getStatusCode() != 200) throw new CalloutException('Extractor HTTP ' + res.getStatusCode() + ': ' + res.getBody());

Map<String,Object> out = (Map<String,Object>)JSON.deserializeUntyped(res.getBody());
String text = (String) out.get('text');

OpenAiOrderExtractionClient.ExtractionDto dto =
    OpenAiOrderExtractionClient.extractFromText(fileName, text);
```

## Notes
- OCR uses **Tesseract**; tune `MAX_PAGES_OCR` for long PDFs.
- `.doc` (legacy) is not supported; ask for `.docx` or extend the image to install LibreOffice to auto-convert.
- For tables in PDFs, consider adding `camelot`/`tabula-py` later to return structured CSVs.
