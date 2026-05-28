import os
import numpy as np
from python.app.config import load_system_config

_ocr_model = None

def get_ocr_model():
    global _ocr_model
    if _ocr_model is None:
        config = load_system_config()
        if not config.get("ocr_enabled", True):
            print("OCR is disabled in system config.")
            return None
        
        try:
            print("Loading local PaddleOCR engine...")
            from paddleocr import PaddleOCR
            # Enable angle classifier to auto-rotate scanned profiles
            _ocr_model = PaddleOCR(use_angle_cls=True, lang='en', show_log=False)
            print("PaddleOCR engine loaded successfully.")
        except Exception as e:
            print(f"Failed to initialize PaddleOCR: {e}. Please ensure paddlepaddle and paddleocr are installed.")
            _ocr_model = None
    return _ocr_model

def extract_text_from_pdf_ocr(pdf_path: str) -> str:
    ocr = get_ocr_model()
    if ocr is None:
        return "OCR engine offline or disabled."

    try:
        import fitz  # PyMuPDF is extremely fast and robust for rendering PDF pages on Windows
    except ImportError:
        print("PyMuPDF (fitz) is not installed. Attempting installation or fallback...")
        return "PyMuPDF not available for PDF rendering. Run 'pip install pymupdf'."

    extracted_text_blocks = []
    
    try:
        print(f"Running PaddleOCR on scanned PDF: {pdf_path}")
        doc = fitz.open(pdf_path)
        
        for page_num in range(len(doc)):
            page = doc.load_page(page_num)
            # Render page to a high-resolution image (300 DPI is optimal for OCR)
            zoom = 2.0  # 2x zoom = 150-200 DPI depending on page, very fast and accurate
            mat = fitz.Matrix(zoom, zoom)
            pix = page.get_pixmap(matrix=mat)
            
            # Convert pixmap to numpy array
            img_data = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.h, pix.w, pix.n)
            
            # If image has an alpha channel, drop it
            if pix.n == 4:
                img_data = img_data[:, :, :3]
                
            print(f"Processing PDF page {page_num + 1}/{len(doc)} (resolution: {pix.w}x{pix.h})...")
            
            # Run PaddleOCR
            result = ocr.ocr(img_data, cls=True)
            
            if result and result[0]:
                for line in result[0]:
                    text_line = line[1][0]
                    extracted_text_blocks.append(text_line)
                    
        doc.close()
        
        full_text = "\n".join(extracted_text_blocks)
        print(f"Scanned PDF OCR complete. Extracted {len(full_text)} characters.")
        return full_text

    except Exception as e:
        print(f"Error during OCR extraction: {e}")
        return f"OCR processing failed: {str(e)}"
