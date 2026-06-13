from presidio_analyzer import AnalyzerEngine
from presidio_anonymizer import AnonymizerEngine
from typing import Dict, List

class PIIService:
    def __init__(self):
        self.analyzer = AnalyzerEngine()
        self.anonymizer = AnonymizerEngine()
        
        # Enable only relevant recognizers for legal docs
        self.enabled_recognizers = [
            "US_SSN", "CREDIT_CARD", "US_PASSPORT", "US_BANK_NUMBER",
            "US_ITIN", "PHONE_NUMBER", "EMAIL_ADDRESS"
        ]

    def redact(self, text: str) -> Dict:
        results = self.analyzer.analyze(text=text, language='en')
        filtered_results = [r for r in results if r.entity_type in self.enabled_recognizers]
        
        anonymized = self.anonymizer.anonymize(
            text=text,
            analyzer_results=filtered_results
        )
        
        return {
            'redacted_text': anonymized.text,
            'redactions': [
                {'type': r.entity_type, 'start': r.start, 'end': r.end, 'replacement': text[r.start:r.end]}
                for r in filtered_results
            ]
        }
