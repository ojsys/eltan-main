"""Event certificates: the PDF, and the link that adds one to LinkedIn.

Two ways to make the PDF, the same split conference certificates use:

* **Uploaded artwork.** A designer's single-page PDF with the name left blank;
  the name and certificate id are printed onto it. The result is exactly what
  the committee approved.
* **No artwork.** Most webinars will never get a bespoke design, so there is a
  house certificate drawn here: ELTAN's mark, the title, the name, the event,
  the CPD hours, and the officers' signatures from CertificateSignatory — the
  same people and images the membership certificate prints.

Names are set in Charis SIL, the journal's typeface. The PDF base fonts stop at
Latin-1, and a certificate that prints "Ng■z■" for Ngọzị is worse than none.
"""

import io
import logging
import os
from dataclasses import dataclass
from urllib.parse import urlencode

import qrcode

from django.conf import settings
from django.contrib.staticfiles import finders
from django.utils import dateformat
from pypdf import PdfReader, PdfWriter
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

from membership.models import CertificateSignatory

logger = logging.getLogger(__name__)

ORGANISATION = 'English Language Teachers Association of Nigeria'
LOGO_STATIC_PATH = 'images/logo-eltan.jpeg'
FONT_DIRECTORY = os.path.join(settings.BASE_DIR, 'journal', 'static', 'journal', 'fonts')
FONTS = {
    'EvtSerif': 'Charis-Regular.ttf',
    'EvtSerifBold': 'Charis-Bold.ttf',
    'EvtSerifItalic': 'Charis-Italic.ttf',
    'EvtSerifBoldItalic': 'Charis-BoldItalic.ttf',
    'EvtSans': 'NotoSans-Regular.ttf',
    'EvtSansBold': 'NotoSans-Bold.ttf',
}

NAVY = (0x10 / 255, 0x20 / 255, 0x2f / 255)
ORANGE = (0xE6 / 255, 0x79 / 255, 0x18 / 255)
INK = (0x35 / 255, 0x48 / 255, 0x5c / 255)
GREY = (0x8c / 255, 0x9c / 255, 0xab / 255)
MIN_NAME_SIZE = 14


def _fonts():
    registered = pdfmetrics.getRegisteredFontNames()
    for name, filename in FONTS.items():
        if name not in registered:
            pdfmetrics.registerFont(TTFont(name, os.path.join(FONT_DIRECTORY, filename)))


def _fit(text, font, size, width):
    while size > MIN_NAME_SIZE and pdfmetrics.stringWidth(text, font, size) > width:
        size -= 0.5
    return size


def _logo():
    path = finders.find(LOGO_STATIC_PATH) or os.path.join(settings.STATIC_ROOT, LOGO_STATIC_PATH)
    return ImageReader(path) if path and os.path.exists(path) else None


def _file_path_or_reader(field):
    try:
        return field.path
    except (NotImplementedError, ValueError):
        field.open('rb')
        try:
            return io.BytesIO(field.read())
        finally:
            field.close()


DEFAULT_STATEMENT = 'attended and took part in'


@dataclass
class Artwork:
    """A designer's PDF and where on it the name goes."""

    file: object
    name_x: float
    name_baseline: float
    name_max_width: float
    name_font_size: float


def _artwork(setup):
    """The artwork an event's certificates are printed on, or None for the house design."""
    if setup is None:
        return None
    if setup.certificate_template:
        return Artwork(setup.certificate_template, setup.certificate_name_x, setup.certificate_name_baseline,
                       setup.certificate_name_max_width, setup.certificate_name_font_size)
    template = setup.template
    if template and template.artwork:
        return Artwork(template.artwork, template.name_x, template.name_baseline,
                       template.name_max_width, template.name_font_size)
    return None


def render(certificate, verify_url=''):
    """The finished certificate as PDF bytes.

    `verify_url` is the full address of the public verification page; it is
    printed under the id and encoded in the QR code.
    """
    _fonts()
    setup = getattr(certificate.event, 'setup', None)
    artwork = _artwork(setup)
    if artwork:
        try:
            return _onto_artwork(certificate, artwork, verify_url)
        except Exception:                                # noqa: BLE001
            # Broken artwork should not stop someone receiving what they earned.
            logger.exception('Uploaded certificate artwork failed for event %s', certificate.event.pk)
    template = setup.template if setup else None
    return _house_certificate(certificate, verify_url, template)


def _onto_artwork(certificate, artwork, verify_url):
    artwork.file.open('rb')
    try:
        reader = PdfReader(io.BytesIO(artwork.file.read()))
    finally:
        artwork.file.close()
    page = reader.pages[0]
    width, height = float(page.mediabox.width), float(page.mediabox.height)

    overlay = io.BytesIO()
    sheet = canvas.Canvas(overlay, pagesize=(width, height))
    size = _fit(
        certificate.participant_name, 'EvtSerifBoldItalic',
        artwork.name_font_size * (height / 595.3), width * artwork.name_max_width,
    )
    sheet.setFont('EvtSerifBoldItalic', size)
    sheet.setFillColorRGB(*NAVY)
    sheet.drawCentredString(
        width * artwork.name_x, height * (1 - artwork.name_baseline),
        certificate.participant_name,
    )
    _print_reference(sheet, certificate, verify_url, width * 0.057, height * 0.078)
    _qr(sheet, verify_url, width - width * 0.057 - 62, height * 0.078 - 14, 62)
    sheet.save()

    page.merge_page(PdfReader(io.BytesIO(overlay.getvalue())).pages[0])
    writer = PdfWriter()
    writer.add_page(page)
    _metadata(writer, certificate)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def _print_reference(sheet, certificate, verify_url, x, y):
    sheet.setFont('EvtSans', 7)
    sheet.setFillColorRGB(*GREY)
    sheet.drawString(x, y, f'Certificate ID: {certificate.certificate_id}')
    if verify_url:
        sheet.drawString(x, y - 9, f"Verify at {verify_url.split('://', 1)[-1]}")


def _qr(sheet, verify_url, x, y, size):
    """A QR code of the verification page, so a phone can check the paper copy."""
    if not verify_url:
        return
    code = qrcode.QRCode(border=1, error_correction=qrcode.constants.ERROR_CORRECT_M)
    code.add_data(verify_url)
    code.make(fit=True)
    image = code.make_image(fill_color='black', back_color='white')
    buffer = io.BytesIO()
    image.save(buffer, format='PNG')
    buffer.seek(0)
    sheet.drawImage(ImageReader(buffer), x, y, size, size)


def _metadata(writer, certificate):
    writer.add_metadata({
        '/Title': f'{certificate.certificate_title} — {certificate.participant_name}',
        '/Author': f'{ORGANISATION} (ELTAN)',
        '/Subject': certificate.event_title,
    })


def _house_certificate(certificate, verify_url, template=None):
    event = certificate.event
    details = [dateformat.format(event.event_date, 'j F Y')]
    if event.event_end_date and event.event_end_date != event.event_date:
        details[0] = (
            f"{dateformat.format(event.event_date, 'j F')} – "
            f"{dateformat.format(event.event_end_date, 'j F Y')}"
        )
    if event.event_location:
        details.append(event.event_location)
    if certificate.cpd_hours:
        details.append(_hours(certificate.cpd_hours))
    return _draw(certificate, verify_url, template,
                 statement=(template.statement if template else '') or DEFAULT_STATEMENT,
                 subject=certificate.event_title, details=details)


def _hours(value):
    hours = format(value.normalize(), 'f')
    return f'{hours} CPD hour{"" if hours == "1" else "s"}'


def _draw(certificate, verify_url, template, *, statement, subject, details, accent=ORANGE):
    """The house design: frame, mark, title, name, what it is for, details, signatures, id and QR."""
    width, height = landscape(A4)
    out = io.BytesIO()
    sheet = canvas.Canvas(out, pagesize=(width, height))
    sheet.setTitle(f'{certificate.certificate_title} — {certificate.participant_name}')
    sheet.setAuthor(f'{ORGANISATION} (ELTAN)')
    sheet.setSubject(subject or certificate.certificate_title)
    centre = width / 2

    # Frame: a coloured band, a fine navy rule inside it.
    sheet.setStrokeColorRGB(*accent)
    sheet.setLineWidth(9)
    sheet.rect(18, 18, width - 36, height - 36)
    sheet.setStrokeColorRGB(*NAVY)
    sheet.setLineWidth(0.6)
    sheet.rect(32, 32, width - 64, height - 64)

    y = height - 70
    logo = _logo()
    if logo:
        sheet.drawImage(logo, centre - 28, y - 56, 56, 56, preserveAspectRatio=True, mask='auto')
        y -= 72
    sheet.setFillColorRGB(*INK)
    sheet.setFont('EvtSansBold', 9.5)
    sheet.drawCentredString(centre, y, ORGANISATION.upper())

    y -= 52
    sheet.setFillColorRGB(*NAVY)
    title_size = _fit(certificate.certificate_title, 'EvtSerifBold', 32, width - 160)
    sheet.setFont('EvtSerifBold', title_size)
    sheet.drawCentredString(centre, y, certificate.certificate_title)
    sheet.setFillColorRGB(*accent)
    sheet.rect(centre - 40, y - 16, 80, 2.5, stroke=0, fill=1)

    y -= 46
    sheet.setFillColorRGB(*INK)
    sheet.setFont('EvtSerifItalic', 13)
    sheet.drawCentredString(centre, y, 'This is to certify that')

    y -= 46
    size = _fit(certificate.participant_name, 'EvtSerifBoldItalic', 34, width - 220)
    sheet.setFillColorRGB(*NAVY)
    sheet.setFont('EvtSerifBoldItalic', size)
    sheet.drawCentredString(centre, y, certificate.participant_name)

    y -= 34
    sheet.setFillColorRGB(*INK)
    sheet.setFont('EvtSerif', 12.5)
    sheet.drawCentredString(centre, y, statement)
    y -= 24
    if subject:
        sheet.setFillColorRGB(*NAVY)
        sheet.setFont('EvtSerifBold', 15)
        for line in simpleSplit(subject, 'EvtSerifBold', 15, width - 240)[:2]:
            sheet.drawCentredString(centre, y, line)
            y -= 20

    if details:
        sheet.setFillColorRGB(*INK)
        sheet.setFont('EvtSans', 10)
        sheet.drawCentredString(centre, y - 2, '   ·   '.join(details))

    _signatures(sheet, width, template)
    _print_reference(sheet, certificate, verify_url, 48, 50)
    _qr(sheet, verify_url, width - 48 - 58, 40, 58)

    sheet.showPage()
    sheet.save()
    return out.getvalue()


GOLD = (0xB8 / 255, 0x86 / 255, 0x0B / 255)


def render_award(certificate, verify_url=''):
    """A Yearly Professional Certificate or special award as PDF bytes."""
    _fonts()
    template = certificate.award.certificate_design
    if template and template.artwork:
        artwork = Artwork(template.artwork, template.name_x, template.name_baseline,
                          template.name_max_width, template.name_font_size)
        try:
            return _onto_artwork(certificate, artwork, verify_url)
        except Exception:                                # noqa: BLE001
            logger.exception('Uploaded artwork failed for award %s', certificate.award_id)
    details = [dateformat.format(certificate.issued_at, 'j F Y')]
    if certificate.cpd_hours:
        details.append(_hours(certificate.cpd_hours))
    return _draw(certificate, verify_url, template, statement=certificate.statement,
                 subject=certificate.subject, details=details, accent=GOLD)


def _signatures(sheet, width, template=None):
    """The officers' signatures, spread evenly across the foot of the page."""
    chosen = list(template.signatories.order_by('order', 'pk')) if template else []
    signatories = (chosen or list(CertificateSignatory.for_certificate()))[:3]
    if not signatories:
        return
    slot = (width - 160) / len(signatories)
    for index, person in enumerate(signatories):
        centre = 80 + slot * index + slot / 2
        source = person.signature_source
        if source:
            try:
                sheet.drawImage(
                    ImageReader(source), centre - 70, 100, 140, 40,
                    preserveAspectRatio=True, mask='auto',
                )
            except Exception:                            # noqa: BLE001
                logger.warning('Could not draw the signature of %s', person.name)
        sheet.setStrokeColorRGB(*INK)
        sheet.setLineWidth(0.5)
        sheet.line(centre - 80, 96, centre + 80, 96)
        sheet.setFillColorRGB(*NAVY)
        sheet.setFont('EvtSansBold', 9)
        sheet.drawCentredString(centre, 84, person.name)
        sheet.setFillColorRGB(*INK)
        sheet.setFont('EvtSans', 8)
        sheet.drawCentredString(centre, 73, person.title)


def filename(certificate):
    safe = ''.join(ch if ch.isalnum() else '_' for ch in certificate.participant_name)
    safe = '_'.join(part for part in safe.split('_') if part) or 'Participant'
    return f'ELTAN_Certificate_{certificate.certificate_id}_{safe}.pdf'


def linkedin_url(certificate, verify_url):
    """LinkedIn's 'Add licence or certification' form, filled in.

    No API or app review is needed: this is the public add-to-profile link, and
    the member confirms it on LinkedIn. With ELTAN's LinkedIn page id set, the
    certification shows the association's logo instead of plain text.
    """
    issued = certificate.issued_at
    params = {
        'startTask': 'CERTIFICATION_NAME',
        'name': f'{certificate.certificate_title}: {certificate.event_title}',
        'issueYear': issued.year,
        'issueMonth': issued.month,
        'certUrl': verify_url,
        'certId': certificate.certificate_id,
    }
    organisation_id = getattr(settings, 'ELTAN_LINKEDIN_ORGANIZATION_ID', '')
    if organisation_id:
        params['organizationId'] = organisation_id
    else:
        params['organizationName'] = f'{ORGANISATION} (ELTAN)'
    return 'https://www.linkedin.com/profile/add?' + urlencode(params)
