"""PDF booking receipt generator using ReportLab with Blissful Abodes branding."""

from __future__ import annotations

import io
from datetime import datetime, timezone
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas

from config import Config

NAVY = colors.HexColor("#0B1D3A")
GOLD = colors.HexColor("#C9A227")
BEIGE = colors.HexColor("#F8F4EC")
SLATE = colors.HexColor("#4A5568")
BORDER = colors.HexColor("#D8CFC0")
SUCCESS = colors.HexColor("#1E6B52")


def generate_booking_receipt_pdf(booking: dict[str, Any], room: dict[str, Any] | None = None) -> bytes:
    """Render an official luxury-branded PDF receipt for a reservation."""
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=LETTER)
    width, height = LETTER

    pdf.setTitle(f"Blissful Abodes Receipt - {booking['booking_id']}")

    # Top Navy Banner
    pdf.setFillColor(NAVY)
    pdf.rect(0, height - 1.55 * inch, width, 1.55 * inch, stroke=0, fill=1)

    # Gold Accent Line
    pdf.setFillColor(GOLD)
    pdf.rect(0, height - 1.61 * inch, width, 0.06 * inch, stroke=0, fill=1)

    # Brand Header
    pdf.setFillColor(GOLD)
    pdf.setFont("Times-Bold", 24)
    pdf.drawString(0.75 * inch, height - 0.72 * inch, Config.APP_NAME)

    pdf.setFillColor(colors.white)
    pdf.setFont("Helvetica", 10)
    pdf.drawString(0.75 * inch, height - 0.98 * inch, Config.TAGLINE)
    pdf.setFont("Helvetica", 8.5)
    pdf.drawString(0.75 * inch, height - 1.24 * inch, Config.HOTEL_ADDRESS)

    # Right side receipt badge
    pdf.setFont("Helvetica-Bold", 13)
    pdf.setFillColor(GOLD)
    pdf.drawRightString(width - 0.75 * inch, height - 0.72 * inch, "OFFICIAL BOOKING RECEIPT")
    pdf.setFillColor(colors.white)
    pdf.setFont("Helvetica", 9.5)
    pdf.drawRightString(width - 0.75 * inch, height - 0.96 * inch, f"Booking ID: {booking['booking_id']}")
    issued_str = datetime.now(timezone.utc).strftime("%b %d, %Y %H:%M UTC")
    pdf.drawRightString(width - 0.75 * inch, height - 1.18 * inch, f"Issued: {issued_str}")

    # Status Pill
    y = height - 2.1 * inch
    pdf.setFillColor(BEIGE)
    pdf.roundRect(0.75 * inch, y - 0.15 * inch, width - 1.5 * inch, 0.55 * inch, 6, stroke=1, fill=1)
    pdf.setStrokeColor(BORDER)
    pdf.setFillColor(NAVY)
    pdf.setFont("Helvetica-Bold", 10)
    pdf.drawString(0.95 * inch, y + 0.08 * inch, f"Reservation Status: {booking.get('status', 'Confirmed').upper()}")
    pdf.setFillColor(SUCCESS)
    pdf.drawRightString(
        width - 0.95 * inch,
        y + 0.08 * inch,
        f"Payment Status: {booking.get('payment_status', 'Paid').upper()} ({booking.get('payment_method', 'Card')})",
    )

    # Guest & Stay Two-Column Details
    y -= 0.55 * inch
    col_left = 0.75 * inch
    col_right = width / 2 + 0.15 * inch

    pdf.setFillColor(NAVY)
    pdf.setFont("Helvetica-Bold", 11)
    pdf.drawString(col_left, y, "GUEST INFORMATION")
    pdf.drawString(col_right, y, "RESERVATION DETAILS")

    pdf.setStrokeColor(GOLD)
    pdf.setLineWidth(1)
    pdf.line(col_left, y - 0.08 * inch, col_left + 2.9 * inch, y - 0.08 * inch)
    pdf.line(col_right, y - 0.08 * inch, width - 0.75 * inch, y - 0.08 * inch)

    y -= 0.32 * inch
    pdf.setFont("Helvetica", 9.5)
    pdf.setFillColor(SLATE)

    guest_lines = [
        ("Guest Name:", booking.get("guest_name", "")),
        ("Email:", booking.get("guest_email", "")),
        ("Phone:", booking.get("guest_phone") or "On File"),
        ("Guests:", f"{booking.get('guests', 1)} Guest(s)"),
        ("Special Requests:", (booking.get("special_requests") or "None")[:42]),
    ]
    stay_lines = [
        ("Room:", f"{booking.get('room_name', '')} ({booking.get('room_id', '')})"),
        ("Category:", booking.get("room_category", "")),
        ("Check-in:", f"{booking.get('check_in', '')} (3:00 PM)"),
        ("Check-out:", f"{booking.get('check_out', '')} (12:00 PM)"),
        ("Duration:", f"{booking.get('nights', 1)} Night(s)"),
    ]
    if room:
        stay_lines.append(("Bed & Wing:", f"{room.get('bed_type', 'King')} • {room.get('wing', 'Main Wing')}"))

    for idx, (label, val) in enumerate(guest_lines):
        row_y = y - idx * 0.24 * inch
        pdf.setFont("Helvetica-Bold", 9)
        pdf.setFillColor(NAVY)
        pdf.drawString(col_left, row_y, label)
        pdf.setFont("Helvetica", 9.5)
        pdf.setFillColor(SLATE)
        pdf.drawString(col_left + 1.18 * inch, row_y, str(val))

    for idx, (label, val) in enumerate(stay_lines):
        row_y = y - idx * 0.24 * inch
        pdf.setFont("Helvetica-Bold", 9)
        pdf.setFillColor(NAVY)
        pdf.drawString(col_right, row_y, label)
        pdf.setFont("Helvetica", 9.5)
        pdf.setFillColor(SLATE)
        pdf.drawString(col_right + 1.0 * inch, row_y, str(val))

    # Itemized Charges Table
    y -= 1.85 * inch
    pdf.setFillColor(NAVY)
    pdf.rect(0.75 * inch, y, width - 1.5 * inch, 0.36 * inch, stroke=0, fill=1)
    pdf.setFillColor(GOLD)
    pdf.setFont("Helvetica-Bold", 10)
    pdf.drawString(0.95 * inch, y + 0.12 * inch, "CHARGES & PAYMENT BREAKDOWN")
    pdf.drawRightString(width - 0.95 * inch, y + 0.12 * inch, f"AMOUNT ({Config.CURRENCY_CODE})")

    curr = Config.CURRENCY_SYMBOL
    nights = booking.get("nights", 1)
    nightly = float(booking.get("price_per_night", 0))
    room_subtotal = float(booking.get("room_subtotal", nightly * nights))
    taxes = float(booking.get("taxes", 0))
    service_charge = float(booking.get("service_charge", 0))
    resort_fee = float(booking.get("resort_fee", 0))
    discount = float(booking.get("discount_amount", 0))
    total_amount = float(booking.get("total_amount", 0))

    line_items = [
        (f"Accommodation ({nights} night(s) x {curr}{nightly:,.2f}/night)", f"{curr}{room_subtotal:,.2f}"),
        (f"Hospitality & Occupancy Taxes ({int(Config.TAX_RATE * 100)}%)", f"{curr}{taxes:,.2f}"),
        (f"Luxury Service Charge ({int(Config.SERVICE_CHARGE_RATE * 100)}%)", f"{curr}{service_charge:,.2f}"),
        (f"Resort & Wellness Amenity Fee ({nights} x {curr}{Config.RESORT_FEE_PER_NIGHT:,.2f})", f"{curr}{resort_fee:,.2f}"),
    ]
    if discount > 0:
        line_items.append(("Promotional / Member Savings", f"-{curr}{discount:,.2f}"))

    row_y = y - 0.32 * inch
    for idx, (desc, amt) in enumerate(line_items):
        if idx % 2 == 0:
            pdf.setFillColor(BEIGE)
            pdf.rect(0.75 * inch, row_y - 0.08 * inch, width - 1.5 * inch, 0.3 * inch, stroke=0, fill=1)
        pdf.setFillColor(SLATE)
        pdf.setFont("Helvetica", 9.5)
        pdf.drawString(0.95 * inch, row_y + 0.02 * inch, desc)
        pdf.setFillColor(NAVY)
        pdf.setFont("Helvetica-Bold", 9.5)
        pdf.drawRightString(width - 0.95 * inch, row_y + 0.02 * inch, amt)
        row_y -= 0.32 * inch

    # Total Row
    pdf.setFillColor(NAVY)
    pdf.rect(0.75 * inch, row_y - 0.14 * inch, width - 1.5 * inch, 0.44 * inch, stroke=0, fill=1)
    pdf.setFillColor(colors.white)
    pdf.setFont("Helvetica-Bold", 11)
    pdf.drawString(0.95 * inch, row_y + 0.02 * inch, "TOTAL BOOKING AMOUNT PAID")
    pdf.setFillColor(GOLD)
    pdf.setFont("Helvetica-Bold", 13)
    pdf.drawRightString(width - 0.95 * inch, row_y + 0.01 * inch, f"{curr}{total_amount:,.2f}")

    # Policies & Signature Footer
    footer_y = 1.65 * inch
    pdf.setStrokeColor(BORDER)
    pdf.line(0.75 * inch, footer_y + 0.35 * inch, width - 0.75 * inch, footer_y + 0.35 * inch)
    pdf.setFillColor(NAVY)
    pdf.setFont("Helvetica-Bold", 9)
    pdf.drawString(0.75 * inch, footer_y + 0.12 * inch, "Check-in & Cancellation Policy")
    pdf.setFillColor(SLATE)
    pdf.setFont("Helvetica", 8.2)
    pdf.drawString(
        0.75 * inch,
        footer_y - 0.06 * inch,
        "Standard check-in begins at 3:00 PM; check-out is at 12:00 PM. Photo ID and confirmation code are required on arrival.",
    )
    pdf.drawString(
        0.75 * inch,
        footer_y - 0.22 * inch,
        "Confirmed reservations may be cancelled online prior to check-in from your Blissful Abodes Guest Dashboard.",
    )

    pdf.setFillColor(NAVY)
    pdf.rect(0, 0, width, 0.65 * inch, stroke=0, fill=1)
    pdf.setFillColor(GOLD)
    pdf.setFont("Helvetica-Bold", 9)
    pdf.drawCentredString(
        width / 2,
        0.34 * inch,
        f"{Config.APP_NAME}  |  {Config.HOTEL_PHONE}  |  {Config.HOTEL_EMAIL}",
    )
    pdf.setFillColor(colors.white)
    pdf.setFont("Helvetica", 7.8)
    pdf.drawCentredString(width / 2, 0.17 * inch, "Digitally verified reservation receipt generated by Blissful Abodes Cloud Platform.")

    pdf.showPage()
    pdf.save()
    return buffer.getvalue()
