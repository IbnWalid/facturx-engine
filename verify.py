"""
Factur-X Engine - Verification Script
Tests the complete pipeline with the new nested Address model.
"""

from models import InvoiceRequest, InvoiceItem, Company, Address
from xml_engine import XmlEngine
from pdf_engine import generate_pdf_invoice
import pikepdf
import io
import sys

def test_pipeline():
    print("--- STARTING VERIFICATION ---")
    
    # 1. Create Data with nested Address and mixed VAT
    invoice = InvoiceRequest(
        id="TEST-2023-001",
        date_emission="20231201",
        vendeur=Company(
            nom="My Company SAS", 
            siren="732829320",
            adresse=Address(
                rue="1 Rue de la Tech",
                code_postal="75001",
                ville="Paris"
            ),
            tva_intra="FR12732829320",
            capital="10000.00",
            rcs_ville="PARIS"
        ), 
        acheteur=Company(
            nom="Client Corp", 
            siren="732829320",
            adresse=Address(
                rue="20 Av du Client",
                code_postal="69002",
                ville="Lyon"
            )
        ),
        items=[
            InvoiceItem(description="Service A", quantite=1, prix_unitaire=100.0, tva=20.0),
            InvoiceItem(description="Product B", quantite=2, prix_unitaire=50.0, tva=5.5),
            InvoiceItem(description="Exempt C", quantite=1, prix_unitaire=200.0, tva=0.0, exemption_reason="Art 293B CGI")
        ],
        global_discount_percent=10.0  # Test 10% discount
    )

    # Expected without discount: HT=400, TVA=25.5, TTC=425.5
    # With 10% discount: HT_after=360, TVA recalculated
    
    print(f"Total HT (before discount): {invoice.total_ht}")
    print(f"Discount Amount: {invoice.discount_amount}")
    print(f"Total HT (after discount): {invoice.total_ht_after_discount}")
    print(f"Total TVA: {invoice.total_tva}")
    print(f"Total TTC: {invoice.total_ttc}")
    
    assert invoice.total_ht == 400.0, f"Expected 400.0, got {invoice.total_ht}"
    assert invoice.discount_amount == 40.0, f"Expected 40.0, got {invoice.discount_amount}"
    assert invoice.total_ht_after_discount == 360.0, f"Expected 360.0, got {invoice.total_ht_after_discount}"
    print("✅ Discount Calculations OK")
    
    # Check Tax Breakdown
    assert len(invoice.tax_breakdown) == 3
    print("✅ Tax Breakdown OK")
    
    # 2. Generate XML
    xml = XmlEngine().generate_xml(invoice)
    assert "urn:cen.eu:en16931:2017#compliant#urn:factur-x.eu:1p0:basic" in xml
    assert "AllowanceTotalAmount" in xml  # Discount should appear
    print("✅ XML Generation OK")
    
    # 3. Generate PDF
    pdf_bytes = generate_pdf_invoice(invoice, xml)
    print(f"Generated PDF size: {len(pdf_bytes)} bytes")
    
    # 4. Verify PDF/A-3 attachment
    pdf_file = io.BytesIO(pdf_bytes)
    pdf = pikepdf.Pdf.open(pdf_file)
    
    if 'factur-x.xml' in pdf.attachments:
        print("✅ factur-x.xml is embedded!")
    else:
        print("❌ CRITICAL: factur-x.xml NOT found")
        sys.exit(1)
        
    print("--- VERIFICATION SUCCESSFUL ---")

if __name__ == "__main__":
    test_pipeline()
