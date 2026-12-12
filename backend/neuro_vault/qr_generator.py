"""QR codes carry only a random Brain ID—not a URL, PII, or diagnosis."""
from io import BytesIO
import qrcode


def brain_qr_png(brain_id: str) -> bytes:
    image = qrcode.make(f"NEURO-BRAIN-ID:{brain_id}")
    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()
