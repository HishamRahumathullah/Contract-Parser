import cv2
import numpy as np
from pdf2image import convert_from_path
import pytesseract
from typing import Dict, List

class OCRService:
    def __init__(self, dpi: int = 300):
        self.dpi = dpi

    def preprocess(self, image) -> np.ndarray:
        if len(image.shape) == 3:
            gray = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2GRAY)
        else:
            gray = np.array(image)
            
        # Denoise
        denoised = cv2.fastNlMeansDenoising(gray, None, 10, 7, 21)
        
        # Deskew
        coords = np.column_stack(np.where(denoised > 0))
        angle = cv2.minAreaRect(coords)[-1]
        if angle < -45:
            angle = -(90 + angle)
        else:
            angle = -angle
            
        if abs(angle) > 0.5:
            (h, w) = denoised.shape[:2]
            center = (w // 2, h // 2)
            M = cv2.getRotationMatrix2D(center, angle, 1.0)
            denoised = cv2.warpAffine(
                denoised, M, (w, h),
                flags=cv2.INTER_CUBIC,
                borderMode=cv2.BORDER_REPLICATE
            )
            
        # Contrast enhancement
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        enhanced = clahe.apply(denoised)
        
        # Binarization
        binary = cv2.adaptiveThreshold(
            enhanced, 255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY,
            11, 2
        )
        return binary

    def ocr_pdf(self, file_path: str) -> Dict:
        images = convert_from_path(file_path, dpi=self.dpi)
        pages = []
        total_confidence = 0
        
        for i, image in enumerate(images):
            processed = self.preprocess(image)
            data = pytesseract.image_to_data(processed, output_type=pytesseract.Output.DICT)
            confidences = [int(c) for c in data['conf'] if int(c) > 0]
            page_conf = sum(confidences) / len(confidences) if confidences else 0
            text = pytesseract.image_to_string(processed, lang='eng')
            
            pages.append({
                'page_number': i + 1,
                'text': text,
                'confidence': page_conf,
                'word_count': len(text.split())
            })
            total_confidence += page_conf
            
        avg_confidence = total_confidence / len(images) if images else 0
        needs_review = avg_confidence < 70
        
        return {
            'text': '\n'.join([p['text'] for p in pages]),
            'pages': pages,
            'average_confidence': avg_confidence,
            'needs_review': needs_review,
            'suggestion': self._get_suggestion(avg_confidence) if needs_review else None
        }

    def _get_suggestion(self, confidence: float) -> str:
        if confidence < 50:
            return "Scan quality is very poor. Please re-scan at 300+ DPI with clean, straight pages."
        elif confidence < 70:
            return "Scan quality is below threshold. Consider re-scanning or manual review."
        return ""
