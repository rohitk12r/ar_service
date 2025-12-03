import json
import os
from datetime import datetime
from typing import List, Dict, Any

from fastapi import APIRouter, File, UploadFile

from src.service.ar_process_service import extract_claim_info_from_content

router = APIRouter(prefix="/ar_process", tags=["ar_process_api"])

# Load AI configuration
AI_CONFIG = {}
def reload_ai_config():
    """Reload AI configuration from file"""
    global AI_CONFIG
    try:
        config_file_path = os.path.join(os.path.dirname(__file__), "ai_config.json")
        with open(config_file_path, "r") as f:
            AI_CONFIG = json.load(f)
            print(f"Reloaded AI config from {config_file_path}: {AI_CONFIG}")
            return True
    except Exception as e:
        print(f"Warning: Could not reload ai_config.json: {e}")
        return False



@router.post('/process')
async def process(files: List[UploadFile] = File(...)):
    """Process multiple files"""
    results = []

    for file in files:
        try:
            content = await file.read()
            file_content = content.decode('utf-8')
            result = process_single_claim(file_content, file.filename)

            if result.get("success"):
                results.append(result)
        except Exception as e:
            print(f"Error processing {file.filename}: {e}")
            continue

    return {
        "success": True,
        "total_processed": len(results),
        "results": results
    }


def process_single_claim(file_content: str, file_name: str) -> Dict[str, Any]:
    """Process a single claim file and return all generated data"""
    start_time = datetime.now()

    # Reload config to ensure we have the latest API key
    reload_ai_config()

    try:
        # Extract claim information from ERA/EDA content
        claim_info = extract_claim_info_from_content(file_content, "uploaded_file.txt")

        if not claim_info:
            return {
                "success": False,
                "error": "Failed to extract claim information from file"
            }

        # Determine claim status
        status = "unknown"
        if claim_info.get("paid_amount", 0) > 0:
            if claim_info.get("paid_amount", 0) >= claim_info.get("charge_amount", 0):
                status = "paid"
            else:
                status = "partial"
        elif claim_info.get("denial_reason"):
            status = "denied"

        claim_info["status"] = status

        # Generate Availity data
        availity_data = None
        if AI_CONFIG.get("use_ai") and AI_CONFIG.get("ai_api_key"):
            try:
                availity_data = generate_dynamic_availity_data(
                    claim_info,
                    api_key=AI_CONFIG["ai_api_key"],
                    api_type=AI_CONFIG["ai_api_type"]
                )
            except Exception as e:
                print(f"Error generating Availity data: {e}")

        # Generate appeal letter if denied
        appeal_letter = None
        if status == "denied" and AI_CONFIG.get("use_ai") and AI_CONFIG.get("ai_api_key"):
            try:
                appeal_letter = generate_appeal_letter(
                    claim_info,
                    availity_data
                )
            except Exception as e:
                print(f"Error generating appeal letter: {e}")

        # Generate AR comment
        ar_comment = ""
        if AI_CONFIG.get("use_ai") and AI_CONFIG.get("ai_api_key"):
            try:
                ar_comment = generate_ai_ar_comment(
                    claim_info,
                    availity_data,
                    api_key=AI_CONFIG["ai_api_key"],
                    api_type=AI_CONFIG["ai_api_type"],
                    appeal_info=appeal_letter
                )
            except Exception as e:
                print(f"Error generating AR comment: {e}")
                ar_comment = f"Error generating AR comment: {str(e)}"
        else:
            ar_comment = f"Claim {claim_info.get('claim_id', 'N/A')} - Status: {status}"

        processing_time = (datetime.now() - start_time).total_seconds() * 1000

        return {
            "success": True,
            "file_name": file_name,
            "claim_data": claim_info,
            "availity_data": availity_data,
            "appeal_letter": appeal_letter,
            "ar_comment": ar_comment,
            "processing_time": processing_time
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "file_name": file_name
        }

def generate_dynamic_availity_data(claim_info, era_content="", api_key=None, api_type="openai"):
    print(f"⚠️ Using fallback Availity data generation for claim {claim_info.get('claim_id', 'Unknown')}")
    return {
        "claim_id": claim_info.get("claim_id", "Unknown"),
        "patient_name": claim_info.get("patient_name", "Unknown"),
        "status": "unknown",
        "insurance_name": "Unknown Insurance",
        "notes": "Fallback data - AI functions not available"
    }

def generate_appeal_letter(claim_info, availity_data=None):
    print(f"⚠️ Using fallback appeal generation for claim {claim_info.get('claim_id', 'Unknown')}")
    return {
        "claim_id": claim_info.get("claim_id", "Unknown"),
        "patient_name": claim_info.get("patient_name", "Unknown"),
        "appeal_type": "Medical Necessity",
        "appeal_letter": f"Fallback appeal letter for claim {claim_info.get('claim_id', 'Unknown')}",
        "generated_date": "2024-01-01"
    }

def generate_ai_ar_comment(claim_info, availity_data=None, era_content="", appeal_info=None, api_key=None,
                           api_type="openai"):
    print(f"⚠️ Using fallback AR comment generation for claim {claim_info.get('claim_id', 'Unknown')}")
    return f"Fallback AR comment for claim {claim_info.get('claim_id', 'Unknown')} - Status: {claim_info.get('status', 'unknown')}"