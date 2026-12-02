# Generates src/upi_qr.png and docs/upi_qr.png from src/donate.txt.
# Needs: pip install qrcode pillow
import os, urllib.parse, qrcode

here = os.path.dirname(os.path.abspath(__file__))
cfg = {}
for line in open(os.path.join(here, "donate.txt"), encoding="utf-8"):
    line = line.strip()
    if line and not line.startswith("#") and "=" in line:
        k, v = line.split("=", 1)
        cfg[k.strip()] = v.strip()

uri = "upi://pay?" + urllib.parse.urlencode(
    {"pa": cfg["upi_id"], "pn": cfg.get("upi_name", ""), "cu": "INR", "tn": "Support NetUnblock"},
    safe="@", quote_via=urllib.parse.quote)  # UPI apps expect a literal @

qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=10, border=2)
qr.add_data(uri)
qr.make(fit=True)
img = qr.make_image(fill_color="black", back_color="white")

for out in (os.path.join(here, "upi_qr.png"), os.path.join(here, "..", "docs", "upi_qr.png")):
    img.save(out)
    print("wrote", os.path.normpath(out))
print(uri)
