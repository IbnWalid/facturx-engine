from jinja2 import Environment, FileSystemLoader
import os
from models import InvoiceRequest

class XmlEngine:
    def __init__(self, template_dir="templates"):
        # Setup Jinja2 environment
        # We assume the script runs from the root, so defaults to ./templates
        self.env = Environment(loader=FileSystemLoader(template_dir))
        self.template = self.env.get_template("facturx_basic_template.xml")

    def generate_xml(self, invoice: InvoiceRequest) -> str:
        """
        Renders the Factur-X XML from the InvoiceRequest model.
        """
        # We simply pass the model dict to the template
        # The model validation (breakdown etc) is already done in InvoiceRequest
        
        # Pydantic's model_dump() (V2) is preferred, but for Jinja access 
        # passing the object directly often works or dict.
        # Let's pass a dict to be safe and compatible with standard Jinja patterns
        
        context = invoice.model_dump()
        
        return self.template.render(context)
