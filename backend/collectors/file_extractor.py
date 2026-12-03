import requests
from io import BytesIO
from pypdf import PdfReader
from datetime import datetime, timezone
import hashlib

from urllib.parse import urlparse

from backend.database import save_post
from backend.collectors.change_detector import detect_content_change
from backend.collectors.http_utils import fetch_with_retry

import pytesseract
from pdf2image import convert_from_bytes

pytesseract.pytesseract.tesseract_cmd = (
    r"D:\AI_Tools\Tesseract\tesseract.exe"
)

def extract_pdf_text(pdf_url):
    headers = {
        "User-Agent": "PublicWebMonitor/1.0 (research data collection)"
    }

    response = fetch_with_retry(
        pdf_url,
        headers=headers,
        timeout=30
    )

    # Verify that the downloaded file is a PDF
    if not response.content.startswith(b"%PDF"):
        response_text = response.text.lower()

        restricted_phrases = [
            "access denied",
            "request blocked",
            "authentication required",
            "sign in to continue",
            "log in to continue",
            "verify you are human",
            "unusual traffic",
            "security challenge"
        ]

        matched_indicators = [
            phrase for phrase in restricted_phrases
            if phrase in response_text
        ]

        if matched_indicators:
            raise PermissionError(
                "ACCESS_RESTRICTED: " + ", ".join(matched_indicators)
            )

        raise ValueError("The URL did not return a valid PDF file.")

    reader = PdfReader(BytesIO(response.content))

    extracted_pages = []

    for page_number, page in enumerate(reader.pages, start=1):
        page_text = page.extract_text() or ""

        if not page_text.strip():
            images = convert_from_bytes(
                response.content,
                first_page=page_number,
                last_page=page_number,
                poppler_path=r"C:\Users\Rituparna Addy\miniconda3\Library\bin"
            )

            if images:
                page_text = pytesseract.image_to_string(images[0])

        if page_text.strip():
            extracted_pages.append(
                f"Page {page_number}\n{page_text}"
            )

    full_text = "\n\n".join(extracted_pages)

    content_hash = hashlib.sha256(
        full_text.encode("utf-8")
    ).hexdigest()

    return {
        "source_url": pdf_url,
        "total_pages": len(reader.pages),
        "text": full_text,
        "content_hash": content_hash,
        "collected_at": datetime.now(timezone.utc).isoformat()
    }


def save_pdf_document(pdf_url, topic):
    try:
        result = extract_pdf_text(pdf_url)
        
    except PermissionError as error:
        return {
            "status": "ACCESS_RESTRICTED",
            "message": str(error),
            "records_saved": 0
        }

    text = result.get("text", "").strip()

    if not text:
        return {
            "status": "NO_CONTENT",
            "message": "No extractable text found in PDF.",
            "records_saved": 0
        }

    change = detect_content_change(pdf_url, text)

    if change["status"] == "UNCHANGED":
        print("PDF content unchanged. Skipping storage.")
        return {
            "status": "UNCHANGED",
            "records_saved": 0,
            "content_length": len(text)
        }

    post_id = hashlib.sha256(
        (pdf_url + change["content_hash"]).encode("utf-8")
    ).hexdigest()

    post = {
        "post_id": post_id,
        "topic": topic,
        "text": text,
        "author": None,
        "date": result["collected_at"],
        "url": pdf_url,
        "likes": 0,
        "reposts": 0,
        "replies": 0,
        "language": None
    }

    inserted = save_post(post)

    return {
        "status": "SUCCESS",
        "records_saved": inserted,
        "content_length": len(text)
    }


def bulk_extract_documents(document_urls, topic, max_documents=10):
    results = []

    unique_urls = list(dict.fromkeys(document_urls))

    for document_url in unique_urls[:max_documents]:
        extension = urlparse(document_url).path.lower()

        if not extension.endswith(".pdf"):
            results.append({
                "url": document_url,
                "status": "UNSUPPORTED_FORMAT",
                "records_saved": 0
            })
            continue

        try:
            result = save_pdf_document(document_url, topic)

        except Exception as error:
            result = {
                "status": "ERROR",
                "message": str(error),
                "records_saved": 0
            }

        results.append({
            "url": document_url,
            **result
        })

    return {
        "documents_discovered": len(unique_urls),
        "documents_processed": len(results),
        "documents_remaining": max(0, len(unique_urls) - max_documents),
        "results": results
    }