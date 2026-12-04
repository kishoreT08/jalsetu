"""
JalSetu - Notification & Reminder Service (Stubbed Provider)
Simulates SMS and WhatsApp delivery for Karasangal Gram Panchayat water charge collection.
Supports English (en), Tamil (ta), and Hindi (hi) reminder templates.
"""

from typing import Dict, Any, Optional
from datetime import datetime

def format_water_bill_message(
    resident_name: str,
    house_id: str,
    bill_number: str,
    amount_due: float,
    due_date: str,
    language: str = "en",
    channel: str = "sms",
    gp_name: str = "Gram Panchayat",
) -> str:
    """Formats localized water bill payment reminder."""
    if language == "ta":
        # Tamil
        if channel == "whatsapp":
            return (
                f"🚰 *{gp_name} - குடிநீர் கட்டண நினைவூட்டல்*\n\n"
                f"வணக்கம் *{resident_name}* ({house_id}),\n"
                f"உங்கள் குடிநீர் கட்டண ரசீது எண்: *{bill_number}*.\n"
                f"செலுத்த வேண்டிய தொகை: *₹{amount_due:.2f}*.\n"
                f"கடைசி தேதி: *{due_date}*.\n\n"
                f"கிராம ஊராட்சி அலுவலகத்திலோ அல்லது ஜல்சேது போர்ட்டல் / UPI மூலமாகவோ கட்டணத்தை செலுத்தவும். நன்றி!"
            )
        return (
            f"{gp_name}: குடிநீர் கட்டணம் நிலுவை ₹{amount_due:.2f} (ரசீது: {bill_number}). "
            f"கடைசி தேதி {due_date}. ஊராட்சியில் செலுத்தவும்."
        )
    elif language == "hi":
        # Hindi
        if channel == "whatsapp":
            return (
                f"🚰 *{gp_name} - जल शुल्क भुगतान सूचना*\n\n"
                f"नमस्ते *{resident_name}* ({house_id}),\n"
                f"आपका जल बिल क्रमांक: *{bill_number}*.\n"
                f"देय राशि: *₹{amount_due:.2f}*.\n"
                f"अंतिम तिथि: *{due_date}*.\n\n"
                f"कृपया पंचायत कार्यालय या जलसेतु पोर्टल / UPI से भुगतान करें। धन्यवाद!"
            )
        return (
            f"{gp_name}: जल प्रभार बकाया ₹{amount_due:.2f} (बिल: {bill_number}). "
            f"अंतिम तिथि {due_date}. पंचायत में भुगतान करें।"
        )
    else:
        # English
        if channel == "whatsapp":
            return (
                f"🚰 *{gp_name} - Water Charge Due Reminder*\n\n"
                f"Dear *{resident_name}* ({house_id}),\n"
                f"Your water charge bill *{bill_number}* has a pending balance of *₹{amount_due:.2f}*.\n"
                f"Due Date: *{due_date}*.\n\n"
                f"Please pay at the Panchayat Office or via JalSetu UPI / QR. Thank you for supporting village water supply!"
            )
        return (
            f"{gp_name}: Water charge due ₹{amount_due:.2f} for bill {bill_number}. "
            f"Due date {due_date}. Pay at Panchayat office or via UPI."
        )

def dispatch_reminder_stub(
    recipient_phone: str,
    recipient_name: str,
    house_id: str,
    bill_number: str,
    amount_due: float,
    due_date: str,
    channel: str = "sms",
    language: str = "en",
    gp_name: str = "Gram Panchayat",
) -> Dict[str, Any]:
    """
    Stubs the external SMS gateway (e.g. CDAC / NIC SMS Gateway) or WhatsApp Business Cloud API.
    Returns simulated delivery response with tracking metadata.
    """
    message = format_water_bill_message(
        resident_name=recipient_name,
        house_id=house_id,
        bill_number=bill_number,
        amount_due=amount_due,
        due_date=due_date,
        language=language,
        channel=channel,
        gp_name=gp_name,
    )

    clean_phone = recipient_phone if recipient_phone else "+91-9444012345"
    simulated_msg_id = f"MSG-{channel.upper()}-{int(datetime.utcnow().timestamp() * 1000)}"

    return {
        "status": "mock_delivered",
        "provider": "Mock-NIC-JalJeevan-Gateway" if channel == "sms" else "Mock-Meta-WhatsApp-Cloud",
        "message_id": simulated_msg_id,
        "recipient_phone": clean_phone,
        "recipient_name": recipient_name,
        "house_id": house_id,
        "bill_number": bill_number,
        "amount_due": amount_due,
        "channel": channel,
        "language": language,
        "message_text": message,
        "delivered_at": datetime.utcnow().isoformat()
    }
