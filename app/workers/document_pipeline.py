import json
from app.workers.queue import SQLiteQueue
from app.services.ocr_service import OCRService
from app.services.pii_service import PIIService
from app.services.ai_orchestrator import ai_orchestrator
from app.services.storage_service import StorageService
from app.services.search_service import SearchService

queue = SQLiteQueue()
ocr = OCRService()
pii = PIIService()
storage = StorageService()
search = SearchService()

async def process_document(job_id: str, contract_id: str, r2_key: str, is_scanned: bool):
    try:
        # Download from R2
        file_path = f"/tmp/{contract_id}"
        # ... logic to download from R2 would go here ...
        # e.g., storage.s3.download_file(storage.bucket, r2_key, file_path)
        
        text = ""
        # OCR or text extraction
        if is_scanned:
            ocr_result = ocr.ocr_pdf(file_path)
            if ocr_result['needs_review']:
                # Flag for human review
                pass
            text = ocr_result['text']
        else:
            # pdfplumber for native PDFs
            import pdfplumber
            with pdfplumber.open(file_path) as pdf:
                text = '\n'.join([page.extract_text() or '' for page in pdf.pages])
                
        # PII redaction
        redacted = pii.redact(text)
        
        # AI extraction
        clause_types = ["termination", "confidentiality", "indemnity", "liability", "governing_law"]
        result = await ai_orchestrator.extract_clauses(redacted['redacted_text'], clause_types)
        
        # Store results
        parsed_json = json.dumps(result)
        # ... store to R2, PostgreSQL, Meilisearch ...
        
        # Search index
        if result and "clauses" in result:
            for clause in result["clauses"]:
                search.index_clause({
                    "id": str(uuid.uuid4()),
                    "contract_id": contract_id,
                    "clause_type": clause.get("type"),
                    "text_content": clause.get("text"),
                    "risk_level": clause.get("risk_level", "medium"),
                    "confidence_score": clause.get("confidence_score", 0.0)
                })

        queue.complete(job_id)
    except Exception as e:
        queue.fail(job_id, str(e), retry=True)
