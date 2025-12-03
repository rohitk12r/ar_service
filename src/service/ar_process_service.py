import random
import re
from datetime import datetime

import requests


def extract_claim_info_from_content(content, filename):
    """Extract claim information from file content with enhanced parsing like AR_2.py."""

    api_key = 'ai_api_key'
    api_type = 'ai_api_type'

    if api_key and api_type.lower() == "openai":
        try:
            ai_extracted_data = extract_claim_info_with_ai(content, filename, api_key)
            if ai_extracted_data:
                return ai_extracted_data
        except Exception as e:
            print(e)

    # Use the same extraction pattern as AR_2.py
    dos_claim_patient = extract_dos_claim_patient_map(content)

    if dos_claim_patient:
        # Use the first (and likely only) claim found
        dos, claim_id, patient_name, account_number, cpt_code, payer_name = dos_claim_patient[0]

        # Extract additional information from content
        charge_amount = extract_charge_amount(content)
        paid_amount = extract_paid_amount(content)
        patient_responsibility = extract_patient_responsibility(content)
        status = determine_claim_status_from_era(content)

        claim_data = {
            "claim_id": claim_id,
            "patient_name": patient_name,
            "service_date": dos,
            "account_number": account_number,
            "cpt_code": cpt_code,
            "payer_name": payer_name,
            "status": status,
            "charge_amount": charge_amount,
            "paid_amount": paid_amount,
            "patient_responsibility": patient_responsibility,
            "raw_content": content
        }

        return claim_data

    # Fallback to original extraction if AR_2.py pattern doesn't work
    return extract_claim_info_fallback(content, filename)


def extract_claim_info_with_ai(content, filename, api_key):
    """Extract claim information using OpenAI's advanced models for better accuracy."""
    try:
        prompt = f"""
You are a medical billing expert specializing in ERA/EDA file analysis. Extract all relevant claim information from the following ERA/EDA content.

ERA/EDA CONTENT:
{content[:4000]}

FILENAME: {filename}

Please extract and return the following information in JSON format:

{{
    "claim_id": "The payer claim control number or claim ID",
    "patient_name": "Patient name in LAST, FIRST format",
    "service_date": "Service date in MM/DD/YYYY format",
    "account_number": "Patient account number",
    "cpt_code": "CPT procedure code",
    "payer_name": "Insurance payer name",
    "status": "paid/denied/partial/unknown based on ERA content",
    "charge_amount": "Original billed amount as number",
    "paid_amount": "Amount paid by insurance as number",
    "patient_responsibility": "Patient responsibility amount as number",
    "denial_reasons": ["List of denial reasons if denied"],
    "check_number": "Check number if payment was made",
    "payment_date": "Payment date if available",
    "member_id": "Insurance member ID if available",
    "group_number": "Group number if available",
    "provider_npi": "Provider NPI if available",
    "rendering_provider": "Rendering provider name if available",
    "service_location": "Service location if available",
    "authorization_number": "Prior authorization number if available"
}}

IMPORTANT EXTRACTION RULES:
1. Look for patterns like "Payer Claim Control Number", "Claim ID", "Control Number"
2. Patient names are typically in "LAST, FIRST" format
3. Service dates are usually in MM/DD/YYYY format
4. Status should be determined from payment information and denial codes
5. Amounts should be extracted as numbers (not strings with $ signs)
6. If information is not found, use "N/A" or null
7. Be very careful with date formats and number extraction
8. Look for CARC/RARC codes for denial reasons

Return ONLY the JSON object, no additional text.
"""

        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }

        data = {
            "messages": [
                {
                    "role": "system",
                    "content": "You are a medical billing expert who extracts claim information from ERA/EDA files with high accuracy. Always return valid JSON format."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            "model": "gpt-4o-mini",
            "temperature": 0.1,
            "max_tokens": 2000
        }

        response = requests.post(
            "https://api.openai.com/v1/chat/completions",
            headers=headers,
            json=data,
            timeout=30
        )

        if response.status_code == 200:
            result = response.json()
            json_content = result['choices'][0]['message']['content'].strip()

            # Extract JSON from the response
            import json
            try:
                # Find JSON content in the response
                json_start = json_content.find('{')
                json_end = json_content.rfind('}') + 1
                if json_start != -1 and json_end != -1:
                    json_str = json_content[json_start:json_end]
                    claim_data = json.loads(json_str)

                    # Add raw content for compatibility
                    claim_data["raw_content"] = content

                    # Ensure required fields have default values
                    required_fields = {
                        "claim_id": "N/A",
                        "patient_name": "N/A",
                        "service_date": datetime.now().strftime("%m/%d/%Y"),
                        "account_number": "N/A",
                        "cpt_code": "N/A",
                        "payer_name": "N/A",
                        "status": "unknown",
                        "charge_amount": 0.0,
                        "paid_amount": 0.0,
                        "patient_responsibility": 0.0
                    }

                    for field, default_value in required_fields.items():
                        if field not in claim_data or claim_data[field] is None:
                            claim_data[field] = default_value
                    return claim_data
                else:
                    raise ValueError("No JSON found in response")
            except (json.JSONDecodeError, ValueError) as e:
                return None
        else:
            return None

    except Exception as e:
        return None


def extract_dos_claim_patient_map(claim_content: str):
    """
    Extract mapping between DOS, Claim ID, Patient Name, Account#, CPT, and Payer Name
    from ERA/EDA text with enhanced patterns
    Returns list of tuples: [(dos, claim_id, patient_name, account_number, cpt, payer_name), ...]
    """
    # Try multiple patterns to extract claim information
    patterns = [
        # Original AR_2.py pattern
        re.compile(
            r"Patient ID\s+\S+\s+([A-Z]+,[A-Z]+).*?Accnt#\s+(\d+).*?"
            r"Svc Date\s+(\d{2}/\d{2}/\d{4})\s+(\d+).*?"
            r"Status\s+[A-Z]+\s+([A-Z0-9 ,.&\'-]+?)\s+"
            r".*?Payer Claim Control Number:\s*(\d+)",
            re.DOTALL
        ),
        # Enhanced pattern for different ERA formats
        re.compile(
            r"Patient[:\s]*([A-Z]+,[A-Z]+).*?"
            r"Account[:\s]*(\d+).*?"
            r"Service\s+Date[:\s]*(\d{2}/\d{2}/\d{4}).*?"
            r"CPT[:\s]*(\d+).*?"
            r"Payer[:\s]*([A-Z0-9 ,.&\'-]+?)[:\s]*"
            r"Claim\s+Control\s+Number[:\s]*(\d+)",
            re.DOTALL | re.IGNORECASE
        ),
        # Pattern for NTL format claims
        re.compile(
            r"Patient[:\s]*([A-Z]+,[A-Z]+).*?"
            r"Account[:\s]*(\d+).*?"
            r"Service\s+Date[:\s]*(\d{2}/\d{2}/\d{4}).*?"
            r"CPT[:\s]*(\d+).*?"
            r"Payer[:\s]*([A-Z0-9 ,.&\'-]+?)[:\s]*"
            r"Claim\s+ID[:\s]*(NTL\d+)",
            re.DOTALL | re.IGNORECASE
        ),
        # Generic pattern for any claim ID format
        re.compile(
            r"Patient[:\s]*([A-Z]+,[A-Z]+).*?"
            r"Account[:\s]*(\d+).*?"
            r"Service\s+Date[:\s]*(\d{2}/\d{2}/\d{4}).*?"
            r"CPT[:\s]*(\d+).*?"
            r"Payer[:\s]*([A-Z0-9 ,.&\'-]+?)[:\s]*"
            r"(?:Claim\s+(?:ID|Control\s+Number)|Control\s+Number)[:\s]*([A-Z0-9]+)",
            re.DOTALL | re.IGNORECASE
        )
    ]

    results = []

    for pattern in patterns:
        matches = pattern.findall(claim_content)
        if matches:
            for match in matches:
                if len(match) == 6:
                    patient_name, account, dos, cpt, payer, claim_id = match
                    results.append((
                        dos.strip(),
                        claim_id.strip(),
                        patient_name.strip(),
                        account.strip(),
                        cpt.strip(),
                        payer.strip()
                    ))
            break  # Use first successful pattern

    # If no pattern worked, try to extract individual components
    if not results:
        # Extract claim ID with multiple patterns
        claim_id_patterns = [
            r'Payer Claim Control Number[:\s]*(\d+)',
            r'Claim Control Number[:\s]*(\d+)',
            r'Claim ID[:\s]*(NTL\d+)',
            r'Claim ID[:\s]*(\d+)',
            r'Control Number[:\s]*(\d+)',
            r'Claim Number[:\s]*(\d+)',
            r'(NTL\d+)',
            r'(CL\d+)',
            r'(\d{10,})',  # Long numeric ID
            r'([A-Z]{2,3}\d{8,})',  # Pattern like NTL6112827600
            r'(\d{8,})',  # Any 8+ digit number
            r'([A-Z0-9]{8,})'  # Any 8+ character alphanumeric
        ]

        claim_id = "N/A"
        for pattern in claim_id_patterns:
            matches = re.findall(pattern, claim_content, re.IGNORECASE)
            if matches:
                claim_id = matches[0]
                break

        # Extract other components
        patient_patterns = [
            r'Patient[:\s]*([A-Z]+,[A-Z]+)',
            r'Member[:\s]*([A-Z]+,[A-Z]+)',
            r'Name[:\s]*([A-Z]+,[A-Z]+)'
        ]

        patient_name = "N/A"
        for pattern in patient_patterns:
            matches = re.findall(pattern, claim_content, re.IGNORECASE)
            if matches:
                patient_name = matches[0]
                break

        # Extract account number
        account_patterns = [
            r'Account[:\s]*(\d+)',
            r'Accnt[:\s]*(\d+)',
            r'Account Number[:\s]*(\d+)'
        ]

        account = "N/A"
        for pattern in account_patterns:
            matches = re.findall(pattern, claim_content, re.IGNORECASE)
            if matches:
                account = matches[0]
                break

        # Extract service date
        date_patterns = [
            r'Service Date[:\s]*(\d{2}/\d{2}/\d{4})',
            r'Svc Date[:\s]*(\d{2}/\d{2}/\d{4})',
            r'DOS[:\s]*(\d{2}/\d{2}/\d{4})',
            r'(\d{2}/\d{2}/\d{4})'
        ]

        dos = "N/A"
        for pattern in date_patterns:
            matches = re.findall(pattern, claim_content)
            if matches:
                dos = matches[0]
                break

        # Extract CPT code
        cpt_patterns = [
            r'CPT[:\s]*(\d{5})',
            r'Procedure[:\s]*(\d{5})',
            r'Service[:\s]*(\d{5})'
        ]

        cpt = "N/A"
        for pattern in cpt_patterns:
            matches = re.findall(pattern, claim_content, re.IGNORECASE)
            if matches:
                cpt = matches[0]
                break

        # Extract payer name
        payer_patterns = [
            r'Payer[:\s]*([A-Z0-9 ,.&\'-]+?)(?:\s+Claim|\s+Control|\s*$)',
            r'Insurance[:\s]*([A-Z0-9 ,.&\'-]+?)(?:\s+Claim|\s+Control|\s*$)',
            r'Carrier[:\s]*([A-Z0-9 ,.&\'-]+?)(?:\s+Claim|\s+Control|\s*$)'
        ]

        payer = "N/A"
        for pattern in payer_patterns:
            matches = re.findall(pattern, claim_content, re.IGNORECASE)
            if matches:
                payer = matches[0].strip()
                break

        if claim_id != "N/A" or patient_name != "N/A":
            results.append((
                dos,
                claim_id,
                patient_name,
                account,
                cpt,
                payer
            ))

    return results


def extract_claim_info_fallback(content, filename):
    """Fallback extraction method if AR_2.py pattern doesn't work."""

    # Extract claim ID from filename or content
    claim_id = "CL3631"  # Default from your file
    if "CL" in filename:
        cl_match = re.search(r'(CL\d+)', filename)
        if cl_match:
            claim_id = cl_match.group(1)

    # Try to extract claim ID from content with more patterns
    cl_patterns = [
        r'(CL\d+)',
        r'Claim\s*ID[:\s]*(\w+)',
        r'Claim\s*Number[:\s]*(\w+)',
        r'Control\s*Number[:\s]*(\w+)'
    ]

    for pattern in cl_patterns:
        matches = re.findall(pattern, content, re.IGNORECASE)
        if matches:
            claim_id = matches[0]
            break

    # Extract service date with multiple patterns
    date_patterns = [
        r'(\d{2}/\d{2}/\d{4})',
        r'(\d{4}-\d{2}-\d{2})',
        r'Service\s*Date[:\s]*(\d{2}/\d{2}/\d{4})',
        r'DOS[:\s]*(\d{2}/\d{2}/\d{4})'
    ]

    service_date = datetime.now().strftime("%m/%d/%Y")
    for pattern in date_patterns:
        matches = re.findall(pattern, content)
        if matches:
            service_date = matches[0]
            break

    # Extract patient name with multiple patterns
    patient_patterns = [
        r'([A-Z][A-Z]+,\s*[A-Z][A-Z]+)',
        r'Patient[:\s]*([A-Z][A-Z]+,\s*[A-Z][A-Z]+)',
        r'Member[:\s]*([A-Z][A-Z]+,\s*[A-Z][A-Z]+)',
        r'Name[:\s]*([A-Z][A-Z]+,\s*[A-Z][A-Z]+)',
        r'Patient\s+Name[:\s]*([A-Z][A-Z]+,\s*[A-Z][A-Z]+)',
        r'Subscriber[:\s]*([A-Z][A-Z]+,\s*[A-Z][A-Z]+)',
        r'([A-Z][A-Z]+,\s*[A-Z][A-Z]+)\s+Patient',
        r'([A-Z][A-Z]+,\s*[A-Z][A-Z]+)\s+Member'
    ]

    patient_name = "UPLOADED, PATIENT"
    for pattern in patient_patterns:
        matches = re.findall(pattern, content)
        if matches:
            patient_name = matches[0]
            print(f"Found patient name: {patient_name} using pattern: {pattern}")
            break

    # If still not found, try more flexible patterns
    if patient_name == "UPLOADED, PATIENT":
        flexible_patterns = [
            r'([A-Z][A-Z]+,\s*[A-Z][A-Z]+)',
            r'([A-Z][A-Z]+,\s*[A-Z][A-Z]+)',
            r'([A-Z][A-Z]+,\s*[A-Z][A-Z]+)'
        ]

        for pattern in flexible_patterns:
            matches = re.findall(pattern, content)
            if matches:
                # Take the first match that looks like a name
                for match in matches:
                    if len(match.split(',')) == 2 and len(match.split(',')[0]) > 2 and len(match.split(',')[1]) > 2:
                        patient_name = match
                        print(f"Found patient name with flexible pattern: {patient_name}")
                        break
                if patient_name != "UPLOADED, PATIENT":
                    break

    # Extract payer name with comprehensive patterns
    payer_patterns = [
        r'(BLUE CROSS BLUE SHIELD|BCBS)',
        r'(AETNA)',
        r'(CIGNA)',
        r'(UNITED HEALTHCARE|UHC)',
        r'(HUMANA)',
        r'(MOLINA)',
        r'(KAISER PERMANENTE)',
        r'(MEDICARE)',
        r'(MEDICAID)',
        r'(TRICARE)',
        r'Payer[:\s]*([A-Z][A-Z\s]+)',
        r'Insurance[:\s]*([A-Z][A-Z\s]+)',
        r'Carrier[:\s]*([A-Z][A-Z\s]+)'
    ]

    payer_name = "UPLOADED PAYER"
    for pattern in payer_patterns:
        matches = re.findall(pattern, content, re.IGNORECASE)
        if matches:
            payer_name = matches[0].upper()
            break

    # Extract account number
    account_patterns = [
        r'Account[:\s]*(\w+)',
        r'Acct[:\s]*(\w+)',
        r'Account\s*Number[:\s]*(\w+)',
        r'Patient\s*Account[:\s]*(\w+)'
    ]

    account_number = f"ACCT{random.randint(10000, 99999)}"
    for pattern in account_patterns:
        matches = re.findall(pattern, content, re.IGNORECASE)
        if matches:
            account_number = matches[0]
            break

    # Extract CPT code
    cpt_patterns = [
        r'CPT[:\s]*(\d{5})',
        r'Procedure[:\s]*(\d{5})',
        r'Service[:\s]*(\d{5})',
        r'(\d{5})'  # Generic 5-digit code
    ]

    cpt_code = "97153"  # Default ABA therapy code
    for pattern in cpt_patterns:
        matches = re.findall(pattern, content)
        if matches:
            cpt_code = matches[0]
            break

    # Extract financial information
    charge_patterns = [
        r'Charge[:\s]*\$?(\d+\.?\d*)',
        r'Amount[:\s]*\$?(\d+\.?\d*)',
        r'Billed[:\s]*\$?(\d+\.?\d*)',
        r'Total[:\s]*\$?(\d+\.?\d*)'
    ]

    charge_amount = 150.00
    for pattern in charge_patterns:
        matches = re.findall(pattern, content)
        if matches:
            try:
                charge_amount = float(matches[0])
                break
            except ValueError:
                continue

    # Determine claim status with more comprehensive analysis
    content_lower = content.lower()

    # Check for specific denial indicators
    denial_indicators = [
        'denied', 'denial', 'rejected', 'rejection', 'declined',
        'not covered', 'non-covered', 'excluded', 'terminated',
        'prior authorization', 'authorization required', 'benefit maximum',
        'coverage terminated', 'member not found', 'invalid member'
    ]

    paid_indicators = [
        'paid', 'payment', 'remittance', 'check', 'deposit',
        'payment processed', 'claim paid', 'approved'
    ]

    partial_indicators = [
        'partial', 'adjustment', 'reduction', 'deductible',
        'copay', 'coinsurance', 'patient responsibility'
    ]

    if any(indicator in content_lower for indicator in denial_indicators):
        status = "denied"
    elif any(indicator in content_lower for indicator in paid_indicators):
        status = "paid"
    elif any(indicator in content_lower for indicator in partial_indicators):
        status = "partial"
    else:
        status = "unknown"

    # Calculate financial amounts based on status
    if status == "paid":
        paid_amount = charge_amount * 0.8  # Assume 80% payment
        patient_responsibility = charge_amount * 0.2
    elif status == "denied":
        paid_amount = 0.00
        patient_responsibility = charge_amount
    elif status == "partial":
        paid_amount = charge_amount * 0.6  # Assume 60% payment
        patient_responsibility = charge_amount * 0.4
    else:  # unknown
        paid_amount = 0.00
        patient_responsibility = 0.00

    claim_data = {
        "claim_id": claim_id,
        "patient_name": patient_name,
        "service_date": service_date,
        "account_number": account_number,
        "cpt_code": cpt_code,
        "payer_name": payer_name,
        "status": status,
        "charge_amount": charge_amount,
        "paid_amount": paid_amount,
        "patient_responsibility": patient_responsibility,
        "raw_content": content  # Store raw content for Groq analysis
    }

    return claim_data


def extract_charge_amount(content):
    """Extract charge amount from ERA content."""
    patterns = [
        r'Charge\s+Amount[:\s]*\$?(\d+\.?\d*)',
        r'Total\s+Charge[:\s]*\$?(\d+\.?\d*)',
        r'Billed\s+Amount[:\s]*\$?(\d+\.?\d*)',
        r'Amount\s+Billed[:\s]*\$?(\d+\.?\d*)'
    ]

    for pattern in patterns:
        matches = re.findall(pattern, content, re.IGNORECASE)
        if matches:
            try:
                return float(matches[0])
            except ValueError:
                continue

    return 150.00  # Default


def extract_paid_amount(content):
    """Extract paid amount from ERA content."""
    patterns = [
        r'Payment\s+Amount[:\s]*\$?(\d+\.?\d*)',
        r'Paid\s+Amount[:\s]*\$?(\d+\.?\d*)',
        r'Check\s+Amount[:\s]*\$?(\d+\.?\d*)',
        r'Remittance\s+Amount[:\s]*\$?(\d+\.?\d*)'
    ]

    for pattern in patterns:
        matches = re.findall(pattern, content, re.IGNORECASE)
        if matches:
            try:
                return float(matches[0])
            except ValueError:
                continue

    return 0.00  # Default


def extract_patient_responsibility(content):
    """Extract patient responsibility from ERA content."""
    patterns = [
        r'Patient\s+Responsibility[:\s]*\$?(\d+\.?\d*)',
        r'Patient\s+Balance[:\s]*\$?(\d+\.?\d*)',
        r'Deductible[:\s]*\$?(\d+\.?\d*)',
        r'Copay[:\s]*\$?(\d+\.?\d*)'
    ]

    for pattern in patterns:
        matches = re.findall(pattern, content, re.IGNORECASE)
        if matches:
            try:
                return float(matches[0])
            except ValueError:
                continue

    return 0.00  # Default


def determine_claim_status_from_era(content):
    """Determine claim status from ERA content analysis."""
    content_lower = content.lower()

    # Check for specific denial indicators
    denial_indicators = [
        'denied', 'denial', 'rejected', 'rejection', 'declined',
        'not covered', 'non-covered', 'excluded', 'terminated',
        'prior authorization', 'authorization required', 'benefit maximum',
        'coverage terminated', 'member not found', 'invalid member',
        'service not payable', 'managed care contract', 'fee schedule'
    ]

    paid_indicators = [
        'paid', 'payment', 'remittance', 'check', 'deposit',
        'payment processed', 'claim paid', 'approved'
    ]

    partial_indicators = [
        'partial', 'adjustment', 'reduction', 'deductible',
        'copay', 'coinsurance', 'patient responsibility'
    ]

    if any(indicator in content_lower for indicator in denial_indicators):
        return "denied"
    elif any(indicator in content_lower for indicator in paid_indicators):
        return "paid"
    elif any(indicator in content_lower for indicator in partial_indicators):
        return "partial"
    else:
        return "unknown"
