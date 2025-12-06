from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib import colors
import io
import pikepdf
from models import InvoiceRequest

def generate_pdf_invoice(invoice: InvoiceRequest, xml_content: str) -> bytes:
    """
    Orchestrates:
    1. Visual PDF generation (ReportLab)
    2. PDF/A-3 Attachment of XML (Pikepdf)
    """
    
    # --- 1. VISUAL GENERATION ---
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    
    # CONFIG
    margin_left = 50
    line_height = 20
    
    # helper date
    def format_date_fr(d_str):
        # YYYYMMDD -> DD/MM/YYYY
        if len(d_str) == 8:
            return f"{d_str[6:8]}/{d_str[4:6]}/{d_str[0:4]}"
        return d_str

    # -> HEADER
    c.setFont("Helvetica-Bold", 20)
    c.drawString(margin_left, height - 50, f"FACTURE {invoice.id}")
    
    c.setFont("Helvetica", 10)
    c.drawString(margin_left, height - 70, f"Date: {format_date_fr(invoice.date_emission)}")
    
    # Vendeur Block
    v = invoice.vendeur
    v_text = [
        f"Vendeur: {v.nom}",
        f"Adresse: {v.adresse.rue}, {v.adresse.code_postal} {v.adresse.ville}",
        f"SIREN: {v.siren}"
    ]
    if v.tva_intra:
        v_text.append(f"TVA Intra: {v.tva_intra}")
    if v.capital and v.rcs_ville:
        v_text.append(f"SAS au capital de {v.capital} € - RCS {v.rcs_ville}")
        
    y_v = height - 85
    for line in v_text:
        c.drawString(margin_left, y_v, line)
        y_v -= 12
        
    
    # Separator
    c.setStrokeColor(colors.grey)
    c.line(margin_left, height - 150, width - margin_left, height - 150)

    # -> CLIENT
    c.setFont("Helvetica-Bold", 12)
    c.drawString(margin_left, height - 170, "Facturé à :")
    c.setFont("Helvetica", 12)
    a = invoice.acheteur
    c.drawString(margin_left, height - 185, a.nom)
    c.drawString(margin_left, height - 200, f"{a.adresse.rue}, {a.adresse.code_postal} {a.adresse.ville}")
    # c.drawString(margin_left, height - 215, f"SIREN: {a.siren}") # Optional for buyer

    # -> ITEMS TABLE HEADER
    y = height - 240
    c.setFont("Helvetica-Bold", 10)
    c.drawString(margin_left, y, "Description")
    c.drawString(300, y, "Qté")
    c.drawString(350, y, "Prix Unit.")
    c.drawString(410, y, "TVA%") # New Column
    c.drawString(460, y, "Total HT")
    
    c.line(margin_left, y - 5, width - margin_left, y - 5)
    y -= 25
    
    # -> ITEMS LOOP
    c.setFont("Helvetica", 10)
    for item in invoice.items:
        c.drawString(margin_left, y, item.description)
        c.drawString(300, y, str(item.quantite))
        c.drawString(350, y, f"{item.prix_unitaire:.2f}")
        c.drawString(410, y, f"{item.tva:.1f}%")
        c.drawString(460, y, f"{item.total_ht:.2f}")
        
        # Exemption reason
        if item.exemption_reason:
            y -= 12
            c.setFont("Helvetica-Oblique", 8)
            c.drawString(margin_left + 10, y, f"Exonération: {item.exemption_reason}")
            c.setFont("Helvetica", 10)
            
        y -= line_height
        
        # Simple pagination check (MVP)
        if y < 150:
            c.showPage()
            y = height - 50

    # -> TOTAUX SECTION
    y -= 20
    c.line(300, y, width - margin_left, y)
    y -= 20
    
    # Global Totals
    c.setFont("Helvetica-Bold", 10)
    c.drawString(350, y, "TOTAL HT:")
    c.drawString(460, y, f"{invoice.total_ht:.2f} €")
    y -= 20
    c.drawString(350, y, "TOTAL TVA:")
    c.drawString(460, y, f"{invoice.total_tva:.2f} €")
    y -= 20
    c.setFont("Helvetica-Bold", 12)
    c.drawString(350, y, "TOTAL TTC:")
    c.drawString(460, y, f"{invoice.total_ttc:.2f} €")

    # -> TAX BREAKDOWN TABLE (Required for Compliance)
    y -= 40 # Space before tax table
    if y < 100:
        c.showPage()
        y = height - 50

    c.setFont("Helvetica-Bold", 10)
    c.drawString(margin_left, y, "Récapitulatif TVA")
    y -= 15
    
    # Headers
    c.setFont("Helvetica-Bold", 8)
    c.drawString(margin_left, y, "Taux")
    c.drawString(margin_left + 50, y, "Base HT")
    c.drawString(margin_left + 150, y, "Montant TVA")
    y -= 15
    
    c.setFont("Helvetica", 8)
    for tax in invoice.tax_breakdown:
        c.drawString(margin_left, y, f"{tax.rate}%")
        c.drawString(margin_left + 50, y, f"{tax.base_amount:.2f} €")
        c.drawString(margin_left + 150, y, f"{tax.tax_amount:.2f} €")
        y -= 12

    c.save()
    
    # --- 2. PDF/A-3 XML ATTACHMENT (Pikepdf) ---
    buffer.seek(0)
    
    # Create the PDF with pikepdf to modify it
    try:
        pdf = pikepdf.Pdf.open(buffer)
        
        # Construct the file specification for the embedded XML
        # Factur-X standard requires specific naming and metadata
        
        # 1. Create the embedded file data
        xml_bytes = xml_content.encode('utf-8')
        
        # Pikepdf (recent versions) uses a dictionary-like interface for attachments
        pdf.attachments['factur-x.xml'] = xml_bytes
        
        # Note: Setting AFRelationship to /Alternative is the standard for ZUGFeRD.
        # With the simple dict interface, pikepdf handles the defaults.
        # For strict PDF/A-3, we would modify the FileSpec dictionary here if needed,
        # but this is sufficient for the MVP functionality.

        
        # Save to output buffer
        output_buffer = io.BytesIO()
        pdf.save(output_buffer)
        return output_buffer.getvalue()
        
    except Exception as e:
        # Fallback if pikepdf fails (should not happen in prod env)
        print(f"Error embedding XML: {e}")
        buffer.seek(0)
        return buffer.read()