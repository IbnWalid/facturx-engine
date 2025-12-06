"""
Factur-X Engine API
FastAPI application with API Key security.
"""

import os
from fastapi import FastAPI, HTTPException, Depends, Security
from fastapi.security import APIKeyHeader
from fastapi.responses import Response
from models import InvoiceRequest
from xml_engine import XmlEngine
from pdf_engine import generate_pdf_invoice

# --- API KEY SECURITY ---
API_KEY_NAME = "X-API-KEY"
api_key_header = APIKeyHeader(name=API_KEY_NAME, auto_error=False)

def get_api_key(api_key: str = Security(api_key_header)) -> str:
    """
    Dependency that validates the API key.
    Reads expected key from environment variable FACTURX_API_KEY.
    """
    expected_key = os.environ.get("FACTURX_API_KEY", "")
    
    # If no key is configured, disable security (dev mode)
    if not expected_key:
        return "dev-mode"
    
    if not api_key:
        raise HTTPException(
            status_code=401,
            detail="API Key manquante. Utilisez le header 'X-API-KEY'."
        )
    
    if api_key != expected_key:
        raise HTTPException(
            status_code=403,
            detail="API Key invalide."
        )
    
    return api_key


# --- APPLICATION ---
app = FastAPI(
    title="Factur-X Engine API",
    description="API de génération de factures conformes norme EN 16931 (Profil BASIC)",
    version="1.0.0-rc"
)

# Initialize engines
xml_engine = XmlEngine()


@app.post(
    "/generate-facturx", 
    summary="Générer une facture Factur-X (PDF/A-3)", 
    tags=["Core"],
    responses={
        200: {"description": "PDF généré avec succès"},
        401: {"description": "API Key manquante"},
        403: {"description": "API Key invalide"},
        422: {"description": "Données de facture invalides"}
    }
)
async def generate_facturx(
    invoice: InvoiceRequest,
    api_key: str = Depends(get_api_key)
):
    """
    Génère une facture PDF/A-3 conforme Factur-X Basic.
    
    **Sécurité**: Requiert le header `X-API-KEY` (sauf en mode dev).
    
    Le processus :
    1. **Validation & Calculs** : Pydantic valide et calcule totaux/remise.
    2. **XML Generation** : Génère le fichier `factur-x.xml` conforme EN 16931.
    3. **PDF Generation** : Crée le visuel et injecte le XML.
    """
    try:
        # 1. XML Generation
        xml_content = xml_engine.generate_xml(invoice)
        
        # 2. PDF Generation (Visual + Embedding)
        pdf_bytes = generate_pdf_invoice(invoice, xml_content)
        
        # 3. Return Response (Stateless - no disk storage)
        return Response(
            content=pdf_bytes, 
            media_type="application/pdf",
            headers={"Content-Disposition": f"attachment; filename=facture_{invoice.id}.pdf"}
        )
            
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Erreur de génération: {str(e)}")


@app.get("/health", summary="Health Check", tags=["System"])
async def health_check():
    """Simple health check endpoint."""
    return {"status": "healthy", "version": "1.0.0-rc"}


# --- POINT D'ENTRÉE LOCAL ---
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)