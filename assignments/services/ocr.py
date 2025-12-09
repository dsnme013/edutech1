from mistralai import Mistral, DocumentURLChunk
import json
import os

# --------- Configure your Mistral API key ----------
# Prefer env var; fallback to hardcoded if you must

api_key = "pqN7EUeuFy1S2guDsdEr3nXXn9il1sjb"  # Replace with your API key

# Initialize Mistral client with API key
# api_key = os.getenv("MISTRAL_API_KEY")  # Make sure your .env has MISTRAL_API_KEY
client = Mistral(api_key=api_key)
# MISTRAL_API_KEY = os.getenv("MISTRAL_API_KEY", "")
# client = Mistral(api_key=MISTRAL_API_KEY)
# ---------------------------------------------------

def _process_ocr_by_url(signed_url: str):
    # include_image_base64=True helps with scanned docs/images
    ocr = client.ocr.process(
        document=DocumentURLChunk(document_url=signed_url),
        model="mistral-ocr-latest",
        include_image_base64=True
    )
    # Prefer reading from structured response object: pages[].markdown
    if hasattr(ocr, "pages") and ocr.pages:
        text = []
        for page in ocr.pages:
            page_md = getattr(page, "markdown", "") or ""
            text.append(page_md)
        return "\n".join(text).strip()

    # Fallback: parse JSON dump if needed
    data = json.loads(ocr.model_dump_json())
    chunks = data.get("chunks", [])
    if chunks:
        return "\n".join((c.get("text") or "") for c in chunks).strip()

    return ""

def extract_text_unified(uploaded_file):
    """
    Accepts a Django UploadedFile (PDF or image).
    Uploads bytes to Mistral Files -> Signed URL -> OCR -> returns text.
    """
    content = uploaded_file.read()
    uploaded_file.seek(0)

    up = client.files.upload(
        file={"file_name": uploaded_file.name, "content": content},
        purpose="ocr"
    )
    signed = client.files.get_signed_url(file_id=up.id, expiry=1)
    return _process_ocr_by_url(signed.url)