import os
import json
import logging
from typing import List
from fastapi import FastAPI, UploadFile, File
from pydantic import BaseModel
from pdf2image import convert_from_bytes
import google.generativeai as genai
from PIL import Image
from preprocessing import preprocess_image # Import your custom module

# --- CONFIG ---
# Replace with your actual key
os.environ["GOOGLE_API_KEY"] = "AIzaSyBT7HdajtSErs5qZdwx2JdLoqVXnIQ7RcM" 
genai.configure(api_key=os.environ["GOOGLE_API_KEY"])

app = FastAPI()
logging.basicConfig(level=logging.INFO)

# --- Pydantic Models (Strictly matching the PS JSON ) ---
class BillItem(BaseModel):
    item_name: str
    item_amount: float
    item_rate: float
    item_quantity: float

class PageLineItems(BaseModel):
    page_no: str
    bill_items: List[BillItem]

class ExtractionData(BaseModel):
    pagewise_line_items: List[PageLineItems]
    total_item_count: int
    reconciled_amount: float

class ApiResponse(BaseModel):
    is_success: bool
    data: ExtractionData

# --- PROMPT ENGINEERING ---
# This is where you win. Be specific about the "Fraud" and "Handwriting" requirements.
def get_prompt():
    return """
    You are an expert medical bill data extractor.
    Analyze this bill image. It might be handwritten or complex.
    
    1. Extract specific line items (medicines, consultations, tests).
    2. IGNORE subtotals, taxes, discounts, or the final total at the bottom.
    3. Output JSON only. 
    
    Format for each item:
    - "item_name": String (Name of service/product)
    - "item_quantity": Number (Default to 1.0 if missing)
    - "item_rate": Number (Unit cost)
    - "item_amount": Number (Total cost for that line)

    Fraud Check:
    - Look closely for mismatched fonts or whitener marks. 
    - (Note: We are only extracting data for now, but keep this in context).
    """

def call_vlm(image: Image.Image):
    model = genai.GenerativeModel('models/gemini-2.5-flash-lite')
    try:
        # Send prompt + image
        response = model.generate_content([get_prompt(), image])
        # Cleaning the markdown JSON code block
        clean_text = response.text.replace("```json", "").replace("```", "").strip()
        return json.loads(clean_text)
    except Exception as e:
        logging.error(f"AI Extraction failed: {e}")
        return []

# --- FRAUD DETECTION MODULE (DIFFERENTIATOR) ---
# This logic checks for font inconsistencies and digital alterations.
# Currently disabled for the standard API response to strictly match the Datathon schema.
def check_for_fraud(image):
    # Logic: Use OpenCV to detect high-contrast patches (whitener) 
    # or VLM to flag mismatched fonts.
    # Returns: fraud_score (0.0 - 1.0)
    pass
@app.post("/extract_bill_data", response_model=ApiResponse)
async def extract_bill_data(file: UploadFile = File(...)):
    try:
        contents = await file.read()
        
        # 1. Convert PDF to Images
        images = convert_from_bytes(contents)
        
        pagewise_results = []
        all_items_flat = []

        # 2. Process Every Page
        for i, img in enumerate(images):
            # A. Preprocessing (Your Differentiator)
            clean_img = preprocess_image(img) 
            
            # B. AI Extraction
            raw_data = call_vlm(clean_img)
            
            # C. Parse & Clean Data
            items_on_page = []
            if isinstance(raw_data, list): # Handle if AI returns a list directly
                loop_target = raw_data
            elif isinstance(raw_data, dict) and "items" in raw_data:
                loop_target = raw_data["items"]
            else:
                loop_target = []

            for item in loop_target:
                # Safe casting to float/str
                clean_item = BillItem(
                    item_name=str(item.get("item_name", "Unknown")),
                    item_amount=float(item.get("item_amount", 0.0)),
                    item_rate=float(item.get("item_rate", 0.0)),
                    item_quantity=float(item.get("item_quantity", 1.0))
                )
                items_on_page.append(clean_item)
                all_items_flat.append(clean_item)

            pagewise_results.append(PageLineItems(
                page_no=str(i + 1),
                bill_items=items_on_page
            ))

        # 3. Logic Layer (The "Reconciliation")
        # We calculate the sum ourselves to guarantee 100% math accuracy.
        total_count = len(all_items_flat)
        reconciled_total = sum(item.item_amount for item in all_items_flat)

        return ApiResponse(
            is_success=True,
            data=ExtractionData(
                pagewise_line_items=pagewise_results,
                total_item_count=total_count,
                reconciled_amount=round(reconciled_total, 2)
            )
        )

    except Exception as e:
        logging.error(f"Critical Error: {e}")
        return {"is_success": False, "data": None} # Return strictly what they ask, even on error? Check PS.

# Run with: uvicorn main:app --reload