"""Generate the test invoice PDFs used by Invoice Desk.

Each vendor gets its own layout on purpose: AP teams never see two vendors
format an invoice the same way. One invoice is a scanned image with no text
layer, so the pipeline has to fall back to vision extraction.

Run:  py tools/make_invoices.py   (writes into ./samples)
"""
import io
import os
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "samples")
W, H = A4


def money(x):
    return f"{x:,.2f}"


# --------------------------------------------------------------- Acme: classic table layout
def acme(path, inv_no, inv_date, due, po, lines, tax_rate, note=None):
    c = canvas.Canvas(path, pagesize=A4)
    c.setTitle(f"Invoice {inv_no}")
    c.setFillColor(colors.HexColor("#0B3D91"))
    c.rect(0, H - 32 * mm, W, 32 * mm, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 20)
    c.drawString(18 * mm, H - 17 * mm, "ACME INDUSTRIAL SUPPLIES INC.")
    c.setFont("Helvetica", 9)
    c.drawString(18 * mm, H - 24 * mm,
                 "2200 Foundry Road, Pittsburgh, PA 15222  |  EIN 84-2917365  |  ar@acme-industrial.com")
    c.setFillColor(colors.black)
    c.setFont("Helvetica-Bold", 16)
    c.drawRightString(W - 18 * mm, H - 45 * mm, "INVOICE")
    c.setFont("Helvetica", 10)
    y = H - 53 * mm
    for k, v in [("Invoice No:", inv_no), ("Invoice Date:", inv_date), ("Due Date:", due),
                 ("PO Number:", po), ("Terms:", "Net 30")]:
        c.drawRightString(W - 50 * mm, y, k)
        c.drawRightString(W - 18 * mm, y, v)
        y -= 5.5 * mm
    c.setFont("Helvetica-Bold", 10)
    c.drawString(18 * mm, H - 45 * mm, "Bill To")
    c.setFont("Helvetica", 10)
    for i, t in enumerate(["Northfield Manufacturing Corp.", "Accounts Payable",
                           "41 Harbor Point Blvd", "Cleveland, OH 44114"]):
        c.drawString(18 * mm, H - (51 + i * 5) * mm, t)
    y = H - 95 * mm
    c.setFillColor(colors.HexColor("#E8EEF9"))
    c.rect(18 * mm, y - 2 * mm, W - 36 * mm, 8 * mm, fill=1, stroke=0)
    c.setFillColor(colors.black)
    c.setFont("Helvetica-Bold", 9)
    c.drawString(20 * mm, y, "SKU")
    c.drawString(48 * mm, y, "Description")
    c.drawRightString(135 * mm, y, "Qty")
    c.drawRightString(160 * mm, y, "Unit Price")
    c.drawRightString(192 * mm, y, "Amount")
    c.setFont("Helvetica", 9)
    y -= 9 * mm
    sub = 0
    for sku, desc, q, p in lines:
        amt = round(q * p, 2)
        sub += amt
        c.drawString(20 * mm, y, sku)
        c.drawString(48 * mm, y, desc)
        c.drawRightString(135 * mm, y, str(q))
        c.drawRightString(160 * mm, y, money(p))
        c.drawRightString(192 * mm, y, money(amt))
        y -= 7 * mm
    c.line(18 * mm, y + 3 * mm, W - 18 * mm, y + 3 * mm)
    tax = round(sub * tax_rate, 2)
    y -= 4 * mm
    for k, v, b in [("Subtotal", sub, False), (f"Sales Tax ({tax_rate * 100:.0f}%)", tax, False),
                    ("TOTAL DUE (USD)", sub + tax, True)]:
        c.setFont("Helvetica-Bold" if b else "Helvetica", 11 if b else 10)
        c.drawRightString(160 * mm, y, k)
        c.drawRightString(192 * mm, y, money(v))
        y -= 7 * mm
    y -= 10 * mm
    c.setFont("Helvetica-Bold", 9)
    c.drawString(18 * mm, y, "Remit payment by ACH to:")
    c.setFont("Helvetica", 9)
    c.drawString(18 * mm, y - 5 * mm,
                 "Keystone National Bank  |  Account no. ending 4821  |  Acct name: Acme Industrial Supplies Inc.")
    if note:
        c.setFont("Helvetica-Oblique", 9)
        c.drawString(18 * mm, y - 14 * mm, note)
    c.setFont("Helvetica", 8)
    c.setFillColor(colors.grey)
    c.drawCentredString(W / 2, 12 * mm,
                        "Thank you for your business. Late payments subject to 1.5% monthly finance charge.")
    c.save()


# --------------------------------------------------------------- Brightline: freight bill, split PO
def brightline(path):
    c = canvas.Canvas(path, pagesize=A4)
    c.setTitle("Brightline Logistics bill BL-2214")
    c.setFont("Helvetica-Bold", 22)
    c.setFillColor(colors.HexColor("#E2571E"))
    c.drawString(18 * mm, H - 25 * mm, "brightline")
    c.setFillColor(colors.black)
    c.setFont("Helvetica", 9)
    c.drawString(18 * mm, H - 31 * mm,
                 "Brightline Logistics LLC - 900 W Industrial Pkwy, Joliet IL 60436 - billing@brightline-freight.com")
    c.setFont("Helvetica-Bold", 13)
    c.drawString(18 * mm, H - 48 * mm, "FREIGHT BILL")
    c.setFont("Helvetica", 10)
    rows = [("Bill No.", "BL-2214"), ("Bill date", "Nov 26, 2026"), ("Customer ref / PO", "PO-2026-0415"),
            ("Payment due", "Dec 26, 2026"), ("Customer", "Northfield Manufacturing Corp.")]
    y = H - 56 * mm
    for k, v in rows:
        c.drawString(18 * mm, y, k)
        c.drawString(65 * mm, y, v)
        y -= 6 * mm
    y -= 6 * mm
    c.setFont("Helvetica-Bold", 10)
    c.drawString(18 * mm, y, "Services rendered")
    c.drawRightString(120 * mm, y, "Loads")
    c.drawRightString(150 * mm, y, "Rate")
    c.drawRightString(192 * mm, y, "Line total")
    c.line(18 * mm, y - 2 * mm, W - 18 * mm, y - 2 * mm)
    c.setFont("Helvetica", 10)
    y -= 9 * mm
    items = [("FTL freight Chicago to Dallas - shipments 6-8 of 8", 3, 1000.00),
             ("Fuel surcharge (Nov diesel index)", 1, 450.00)]
    sub = 0
    for d, q, r in items:
        sub += q * r
        c.drawString(18 * mm, y, d)
        c.drawRightString(120 * mm, y, str(q))
        c.drawRightString(150 * mm, y, money(r))
        c.drawRightString(192 * mm, y, money(q * r))
        y -= 7 * mm
    y -= 4 * mm
    c.line(110 * mm, y + 3 * mm, W - 18 * mm, y + 3 * mm)
    c.drawRightString(150 * mm, y - 2 * mm, "Tax")
    c.drawRightString(192 * mm, y - 2 * mm, "0.00  (freight exempt)")
    c.setFont("Helvetica-Bold", 12)
    c.drawRightString(150 * mm, y - 10 * mm, "Amount due USD")
    c.drawRightString(192 * mm, y - 10 * mm, money(sub))
    c.setFont("Helvetica", 9)
    c.drawString(18 * mm, y - 28 * mm,
                 "Shipments 1-5 billed on BL-2201. Wire/ACH: Lakeshore Trust, acct ****7730.")
    c.save()


# --------------------------------------------------------------- Cobalt: perfect match, new bank details
def cobalt(path):
    c = canvas.Canvas(path, pagesize=A4)
    c.setTitle("Cobalt Cloud Services invoice CCS-2026-1147")
    c.setStrokeColor(colors.HexColor("#1B6CA8"))
    c.setLineWidth(3)
    c.line(18 * mm, H - 14 * mm, W - 18 * mm, H - 14 * mm)
    c.setFont("Helvetica-Bold", 18)
    c.drawString(18 * mm, H - 26 * mm, "Cobalt Cloud Services Ltd")
    c.setFont("Helvetica", 9)
    c.drawString(18 * mm, H - 32 * mm,
                 "55 Mission Street, Suite 1200, San Francisco, CA 94105   Tax ID 47-5512093")
    c.setFont("Helvetica-Bold", 12)
    c.drawRightString(W - 18 * mm, H - 26 * mm, "TAX INVOICE")
    c.setFont("Helvetica", 10)
    meta = [("Invoice #", "CCS-2026-1147"), ("Date", "2026-11-22"), ("Purchase Order", "PO-2026-0420"),
            ("Billing period", "Nov 1 - Nov 30, 2026")]
    y = H - 46 * mm
    for k, v in meta:
        c.drawString(18 * mm, y, k)
        c.drawString(60 * mm, y, v)
        y -= 6 * mm
    y -= 6 * mm
    c.setFont("Helvetica-Bold", 10)
    c.drawString(18 * mm, y, "Item")
    c.drawRightString(130 * mm, y, "Qty")
    c.drawRightString(160 * mm, y, "Price")
    c.drawRightString(192 * mm, y, "Total")
    c.setFont("Helvetica", 10)
    y -= 8 * mm
    items = [("CCS-RI-NOV", "Reserved compute instances - Nov 2026", 1, 2400.00),
             ("CCS-BKP-5T", "Managed backup, 5 TB tier", 1, 1200.00)]
    sub = 0
    for sku, d, q, p in items:
        sub += q * p
        c.drawString(18 * mm, y, f"{d}  [{sku}]")
        c.drawRightString(130 * mm, y, str(q))
        c.drawRightString(160 * mm, y, money(p))
        c.drawRightString(192 * mm, y, money(q * p))
        y -= 7 * mm
    tax = round(sub * 0.08, 2)
    y -= 5 * mm
    for k, v in [("Net amount", sub), ("Sales tax 8%", tax), ("Invoice total USD", sub + tax)]:
        c.drawRightString(160 * mm, y, k)
        c.drawRightString(192 * mm, y, money(v))
        y -= 6 * mm
    y -= 10 * mm
    c.setFillColor(colors.HexColor("#FFF4E0"))
    c.rect(18 * mm, y - 26 * mm, W - 36 * mm, 30 * mm, fill=1, stroke=0)
    c.setFillColor(colors.black)
    c.setFont("Helvetica-Bold", 10)
    c.drawString(22 * mm, y - 3 * mm, "IMPORTANT: UPDATED BANKING DETAILS")
    c.setFont("Helvetica", 9)
    for i, t in enumerate([
        "We have moved our banking relationship. Please update your records and remit this and all",
        "future payments to: Meridian Commerce Bank, Account no. ending 9902, Routing on request.",
        "Payments sent to our previous account will be returned. Questions: accounts@cobalt-cloud-billing.co",
    ]):
        c.drawString(22 * mm, y - (9 + i * 5) * mm, t)
    c.save()


# --------------------------------------------------------------- Delta: scanned image, no PO number
def _font(sz, bold=False):
    for n in (["arialbd.ttf", "DejaVuSans-Bold.ttf"] if bold else ["arial.ttf", "DejaVuSans.ttf"]):
        try:
            return ImageFont.truetype(n, sz)
        except OSError:
            pass
    return ImageFont.load_default()


def delta_scanned(path):
    img = Image.new("L", (1240, 1754), 250)  # A4 at 150 dpi
    d = ImageDraw.Draw(img)
    f_big, f_b, f = _font(40, True), _font(22, True), _font(21)
    x0 = 80
    d.text((x0, 70), "DELTA OFFICE FURNITURE CO.", font=f_big, fill=20)
    d.text((x0, 125), "118 Commerce Way, Grand Rapids, MI 49503   ph (616) 555-0142", font=f, fill=40)
    d.text((x0, 220), "INVOICE", font=f_big, fill=20)
    meta = [("Invoice", "DOF-55190"), ("Date", "11/21/2026"), ("Ship to", "Northfield Mfg - 4th floor"),
            ("Ref", "Q3 office refit (4th floor)")]
    y = 290
    for k, v in meta:
        d.text((x0, y), k, font=f_b, fill=30)
        d.text((x0 + 170, y), v, font=f, fill=30)
        y += 36
    y += 30
    d.line((x0, y, 1160, y), fill=60, width=2)
    d.text((x0, y + 10), "Item", font=f_b, fill=30)
    d.text((700, y + 10), "Qty", font=f_b, fill=30)
    d.text((820, y + 10), "Each", font=f_b, fill=30)
    d.text((1000, y + 10), "Amount", font=f_b, fill=30)
    y += 60
    rows = [("Ergonomic task chair, mesh back", 40, 285.00), ("Height-adjustable desk 1600mm", 20, 375.00)]
    sub = 0
    for desc, q, p in rows:
        sub += q * p
        d.text((x0, y), desc, font=f, fill=30)
        d.text((700, y), str(q), font=f, fill=30)
        d.text((820, y), money(p), font=f, fill=30)
        d.text((1000, y), money(q * p), font=f, fill=30)
        y += 42
    d.line((x0, y + 10, 1160, y + 10), fill=60, width=2)
    y += 30
    tax = round(sub * 0.08, 2)
    for k, v in [("Subtotal", sub), ("Tax 8%", tax), ("TOTAL", sub + tax)]:
        ff = f_b if k == "TOTAL" else f
        d.text((780, y), k, font=ff, fill=20)
        d.text((1000, y), money(v), font=ff, fill=20)
        y += 40
    y += 50
    d.text((x0, y), "Pay to: Great Lakes Bank, acct ending 3054. Net 30. Thank you!", font=f, fill=40)
    d.text((x0, y + 40), "Received in good condition: __________________", font=f, fill=60)
    # scanner artefacts: skew, speckle, blur, heavy JPEG
    img = img.rotate(-1.3, resample=Image.BICUBIC, fillcolor=235)
    rnd = random.Random(7)
    px = img.load()
    for _ in range(26000):
        x, yy = rnd.randrange(img.width), rnd.randrange(img.height)
        px[x, yy] = max(0, px[x, yy] - rnd.randrange(40, 120))
    img = img.filter(ImageFilter.GaussianBlur(0.7))
    buf = io.BytesIO()
    img.convert("RGB").save(buf, "JPEG", quality=55)
    buf.seek(0)
    c = canvas.Canvas(path, pagesize=A4)
    c.setTitle("scan_0047")
    c.drawImage(ImageReader(buf), 0, 0, W, H)
    c.save()


# --------------------------------------------------------------- Pinnacle: unknown vendor, incomplete
def pinnacle(path):
    c = canvas.Canvas(path, pagesize=A4)
    c.setTitle("Pinnacle Print & Signage")
    c.setFont("Helvetica-Bold", 16)
    c.drawString(18 * mm, H - 25 * mm, "Pinnacle Print & Signage")
    c.setFont("Helvetica", 10)
    c.drawString(18 * mm, H - 32 * mm, "pinnacleprint.sales@gmail.com")
    c.drawString(18 * mm, H - 50 * mm, "Bill for: trade show banners + lobby signage")
    c.drawString(18 * mm, H - 62 * mm, "Vinyl banners 3x8 ft (x12) ............................ 2,160.00")
    c.drawString(18 * mm, H - 69 * mm, "Lobby acrylic sign, installed ......................... 1,890.00")
    c.setFont("Helvetica-Bold", 11)
    c.drawString(18 * mm, H - 82 * mm, "Please pay 4,050.00 at your earliest convenience.")
    c.setFont("Helvetica", 10)
    c.drawString(18 * mm, H - 92 * mm, "Zelle / bank transfer: First Coastal, acct ending 6610")
    c.save()


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    acme(os.path.join(OUT, "01_acme_INV-AC-8830.pdf"), "INV-AC-8830", "2026-11-24", "2026-12-24",
         "PO-2026-0412",
         [("AC-GLV-100", "Nitrile gloves, box of 100", 200, 18.50),
          ("AC-GOG-22", "Safety goggles, anti-fog", 150, 24.00),
          ("AC-VST-02", "Hi-vis vest, class 2", 100, 31.50)], 0.08)
    brightline(os.path.join(OUT, "02_brightline_BL-2214.pdf"))
    acme(os.path.join(OUT, "03_acme_INV-AC-07781.pdf"), "INV-AC-07781", "2026-11-18", "2026-12-18",
         "PO-2026-0398", [("AC-FAK-50", "First aid kit, 50-person, OSHA", 30, 130.00)], 0.08,
         note="Second copy - please process at your earliest convenience.")
    delta_scanned(os.path.join(OUT, "04_scan_0047.pdf"))
    cobalt(os.path.join(OUT, "05_cobalt_CCS-2026-1147.pdf"))
    pinnacle(os.path.join(OUT, "06_pinnacle_print.pdf"))
    for name in sorted(os.listdir(OUT)):
        print(name, os.path.getsize(os.path.join(OUT, name)))
