import re
import structlog

PII_PATTERNS = [
    (r'\d{3}-\d{2}-\d{4}', '[SSN]'),
    (r'\d{4}[\s-]?\d{4}[\s-]?\d{4}[\s-]?\d{4}', '[CC]'),
    (r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}', '[EMAIL]'),
]

def redact_pii(text: str) -> str:
    for pattern, replacement in PII_PATTERNS:
        text = re.sub(pattern, replacement, text)
    return text

structlog.configure(
    processors=[
        structlog.processors.TimeStamper(fmt="iso"),
        lambda _, __, event_dict: {k: redact_pii(v) if isinstance(v, str) else v 
                                   for k, v in event_dict.items()},
        structlog.processors.JSONRenderer(),
    ]
)

logger = structlog.get_logger()
