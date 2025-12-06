# Factur-X Engine API

[![Python 3.12+](https://img.shields.io/badge/python-3.12+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.100+-00a393.svg)](https://fastapi.tiangolo.com)
[![Docker](https://img.shields.io/badge/Docker-Ready-2496ED.svg)](https://www.docker.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![EN 16931](https://img.shields.io/badge/EN_16931-Compliant-green.svg)](https://ec.europa.eu/cefdigital/wiki/display/CEFDIGITAL/eInvoicing)

> **The Open Source API to generate EN 16931 compliant invoices (Factur-X) in under 100ms.**

---

## ✨ Features

- **PDF/A-3 Compliant** — Visual PDF with embedded XML (`factur-x.xml`) using Pikepdf
- **Strict Validation** — Pydantic V2 models with SIREN Luhn check, 2-decimal rounding
- **Multi-VAT Support** — Dynamic tax breakdown (20%, 10%, 5.5%, 0%) with automatic aggregation
- **Global Discount** — Apply percentage discounts with proportional tax recalculation
- **API Key Security** — Header-based authentication via FastAPI Dependency Injection
- **Stateless & Async** — No disk I/O, memory-only PDF generation, production-ready

---

## 🚀 Quickstart

### Generate your first invoice in 30 seconds:

```bash
curl -X POST "http://localhost:8001/generate-facturx" \
  -H "Content-Type: application/json" \
  -H "X-API-KEY: your-secret-key" \
  -d '{
    "id": "INV-2024-001",
    "date_emission": "20241206",
    "vendeur": {
      "nom": "My Company SAS",
      "siren": "814904751",
      "adresse": {"rue": "10 Rue de la Paix", "code_postal": "75001", "ville": "Paris"},
      "tva_intra": "FR12814904751",
      "capital": "10000.00",
      "rcs_ville": "PARIS"
    },
    "acheteur": {
      "nom": "Client Corp",
      "siren": "814904751",
      "adresse": {"rue": "Zone Industrielle", "code_postal": "69000", "ville": "Lyon"}
    },
    "items": [
      {"description": "Consulting", "quantite": 10, "prix_unitaire": 150.00, "tva": 20.0}
    ],
    "global_discount_percent": 5.0
  }' \
  --output invoice.pdf
```

Open `invoice.pdf` — you'll find a professional invoice with the XML embedded. ✅

---

## 🏗️ Architecture

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│   FastAPI       │────▶│   XML Engine    │────▶│   PDF Engine    │
│   (Validation)  │     │   (Jinja2)      │     │   (ReportLab)   │
└─────────────────┘     └─────────────────┘     └────────┬────────┘
                                                         │
                                                         ▼
                                                ┌─────────────────┐
                                                │    Pikepdf      │
                                                │ (PDF/A-3 Embed) │
                                                └─────────────────┘
```

**The Magic**: Pikepdf opens the ReportLab-generated PDF and attaches the XML as `factur-x.xml` with `AFRelationship=/Alternative`. This hybrid format is machine-readable (XML for ERP systems) and human-readable (visual PDF).

---

## 📦 Installation

### Docker (Recommended)

```bash
# Build the image
docker build -t facturx-engine .

# Run with API key
docker run -d \
  -p 8001:8001 \
  -e FACTURX_API_KEY="your-secret-key" \
  --name facturx \
  facturx-engine

# Verify
curl http://localhost:8001/health
```

### Local Development

```bash
# Install dependencies
pip install -r requirements.txt

# Run (dev mode, no API key required)
uvicorn main:app --reload --port 8001

# Access docs
open http://localhost:8001/docs
```

---

## 🔐 Security

Set the `FACTURX_API_KEY` environment variable to enable authentication:

```bash
export FACTURX_API_KEY="your-production-key"
```

All requests to `/generate-facturx` must include the header:
```
X-API-KEY: your-production-key
```

> **Dev Mode**: If `FACTURX_API_KEY` is not set, authentication is bypassed.

---

## 📄 API Reference

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/generate-facturx` | POST | Generate Factur-X PDF |
| `/health` | GET | Health check |
| `/docs` | GET | OpenAPI documentation |

---

## 🛠️ Tech Stack

| Component | Technology |
|-----------|------------|
| Framework | FastAPI |
| Validation | Pydantic V2 |
| PDF Visual | ReportLab |
| PDF/A-3 Embed | Pikepdf |
| Templating | Jinja2 |

---

## 📜 License

MIT © 2024

---

<p align="center">
  <strong>Built for the French 2026 e-invoicing mandate.</strong><br>
  <sub>Contributions welcome. Star ⭐ if this helped you.</sub>
</p>
