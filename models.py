"""
Factur-X Engine - Pydantic V2 Models
Strict B2B Invoice Validation with nested Address and computed properties.
"""

import re
from decimal import Decimal, ROUND_HALF_UP
from typing import List, Optional, Literal
from enum import Enum
from pydantic import BaseModel, Field, field_validator, model_validator, computed_field

# --- UTILS ---

def luhn_checksum(number: str) -> bool:
    """
    Validates a number string using the Luhn algorithm.
    Used for SIREN and SIRET validation.
    """
    if not number.isdigit():
        return False
        
    digits = [int(d) for d in number]
    checksum = 0
    double = False
    
    for digit in reversed(digits):
        if double:
            digit *= 2
            if digit > 9:
                digit -= 9
        checksum += digit
        double = not double
        
    return (checksum % 10) == 0

def round_2digits(value: float) -> float:
    """Strict rounding to 2 decimal places using Decimal for precision."""
    d = Decimal(str(value))
    return float(d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


# --- ENUMS ---

class VatRate(float, Enum):
    """Supported VAT rates for automatic category grouping."""
    NORMAL = 20.0
    INTERMEDIATE = 10.0
    REDUCED = 5.5
    ZERO = 0.0

    @classmethod
    def from_float(cls, value: float) -> 'VatRate':
        for rate in cls:
            if abs(value - rate.value) < 0.01:
                return rate
        raise ValueError(f"Taux de TVA {value} non supporté. Valeurs acceptées: {[r.value for r in cls]}")


# --- MODELS ---

class Address(BaseModel):
    """
    Postal address model (nested in Company).
    """
    rue: str = Field(..., min_length=1, description="Numéro et nom de rue")
    code_postal: str = Field(..., pattern=r"^\d{5}$", description="Code postal français (5 chiffres)")
    ville: str = Field(..., min_length=1, description="Ville")
    pays: str = Field(default="FR", min_length=2, max_length=2, description="Code pays ISO 3166-1 alpha-2")


class TaxBreakdown(BaseModel):
    """
    Represents a line in the tax summary table.
    """
    category_code: str = "S"
    rate: float
    base_amount: float
    tax_amount: float
    
    @model_validator(mode='after')
    def check_rounding(self) -> 'TaxBreakdown':
        self.base_amount = round_2digits(self.base_amount)
        self.tax_amount = round_2digits(self.tax_amount)
        return self


class InvoiceItem(BaseModel):
    """
    Represents an invoice line item with computed totals.
    """
    description: str = Field(..., min_length=1)
    quantite: float = Field(..., gt=0)
    prix_unitaire: float = Field(..., ge=0)
    tva: Literal[20.0, 10.0, 5.5, 0.0] = Field(default=20.0, description="Taux de TVA (%)")
    exemption_reason: Optional[str] = Field(default=None, description="Référence légale si TVA 0%")

    @field_validator('quantite', 'prix_unitaire')
    @classmethod
    def round_inputs(cls, v: float) -> float:
        return round_2digits(v)

    @model_validator(mode='after')
    def check_exemption_reason(self) -> 'InvoiceItem':
        if self.tva == 0.0 and not self.exemption_reason:
            raise ValueError(f"Pour l'item '{self.description}', exemption_reason est OBLIGATOIRE si TVA=0%.")
        return self

    @computed_field
    @property
    def total_ht(self) -> float:
        """Line total excluding tax."""
        return round_2digits(self.quantite * self.prix_unitaire)
    
    @computed_field
    @property
    def total_tva(self) -> float:
        """Line VAT amount."""
        return round_2digits(self.total_ht * (self.tva / 100))
    
    @computed_field
    @property
    def total_ttc(self) -> float:
        """Line total including tax."""
        return round_2digits(self.total_ht + self.total_tva)


class Company(BaseModel):
    """
    Seller or Buyer information with nested Address.
    """
    nom: str = Field(..., min_length=1)
    siren: str = Field(..., description="9 digits SIREN", pattern=r"^\d{9}$")
    adresse: Address = Field(..., description="Adresse postale")
    tva_intra: Optional[str] = Field(default=None, description="N° TVA Intracommunautaire (ex: FR12345678901)")
    capital: Optional[str] = Field(default=None, description="Capital social (ex: 10000.00)")
    rcs_ville: Optional[str] = Field(default=None, description="Ville du RCS (ex: PARIS)")

    @field_validator('siren')
    @classmethod
    def validate_siren_luhn(cls, v: str) -> str:
        if not luhn_checksum(v):
            raise ValueError("Numéro SIREN invalide (Check Luhn échoué)")
        return v


class InvoiceRequest(BaseModel):
    """
    Root model for the API Request.
    Includes global discount and computed totals.
    """
    id: str = Field(..., min_length=1)
    date_emission: str = Field(..., description="Format YYYYMMDD", pattern=r"^\d{8}$")
    vendeur: Company
    acheteur: Company
    items: List[InvoiceItem]
    devise: str = Field(default="EUR", min_length=3, max_length=3)
    
    # Global Discount (Architect directive)
    global_discount_percent: float = Field(default=0.0, ge=0.0, le=100.0, description="Remise globale (%)")

    # Computed Totals (populated by validator)
    total_ht: float = 0.0
    total_ht_after_discount: float = 0.0
    discount_amount: float = 0.0
    total_tva: float = 0.0
    total_ttc: float = 0.0
    tax_breakdown: List[TaxBreakdown] = []

    @model_validator(mode='after')
    def compute_global_totals(self) -> 'InvoiceRequest':
        """
        Aggregates items, applies global discount, computes tax breakdown.
        """
        # 1. Sum line totals
        vat_groups: dict[float, Decimal] = {}
        running_total_ht = Decimal("0.00")
        
        for item in self.items:
            rate_key = item.tva
            if rate_key not in vat_groups:
                vat_groups[rate_key] = Decimal("0.00")
            vat_groups[rate_key] += Decimal(str(item.total_ht))
            running_total_ht += Decimal(str(item.total_ht))

        self.total_ht = float(running_total_ht.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
        
        # 2. Apply Global Discount
        discount_rate = Decimal(str(self.global_discount_percent)) / Decimal("100")
        discount_amount = running_total_ht * discount_rate
        self.discount_amount = round_2digits(float(discount_amount))
        
        discounted_ht = running_total_ht - discount_amount
        self.total_ht_after_discount = round_2digits(float(discounted_ht))
        
        # 3. Recalculate Tax on discounted base (proportional per category)
        computed_breakdown = []
        running_total_tva = Decimal("0.00")

        for rate, base_amount in vat_groups.items():
            # Apply discount proportionally to each VAT category base
            proportion = base_amount / running_total_ht if running_total_ht > 0 else Decimal("0")
            discounted_base = base_amount - (discount_amount * proportion)
            discounted_base = discounted_base.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            
            rate_dec = Decimal(str(rate))
            tax_amount = discounted_base * (rate_dec / Decimal("100"))
            tax_amount_rounded = tax_amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            
            cat_code = "S" if rate > 0 else "Z"
                
            computed_breakdown.append(TaxBreakdown(
                category_code=cat_code,
                rate=rate,
                base_amount=float(discounted_base),
                tax_amount=float(tax_amount_rounded)
            ))
            
            running_total_tva += tax_amount_rounded

        self.tax_breakdown = sorted(computed_breakdown, key=lambda x: x.rate, reverse=True)
        self.total_tva = float(running_total_tva)
        self.total_ttc = round_2digits(self.total_ht_after_discount + self.total_tva)
        
        return self
