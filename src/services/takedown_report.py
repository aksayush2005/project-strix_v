"""
Takedown Report Generation Service

Generates comprehensive takedown reports for pirated content in CSV, JSON, and PDF formats.
Includes DMCA notice templates and legal information for rights holders.

Used by companies/broadcasters to:
- Document all detected piracy instances
- Generate legal notices for takedown requests
- Track enforcement actions
- Provide evidence-based reports to platforms
"""

import io
import csv
import json
import logging
from datetime import datetime
from typing import Optional
from reportlab.lib.pagesizes import letter, A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.pdfgen import canvas

logger = logging.getLogger(__name__)


class TakedownReportService:
    """Generate professional takedown reports in multiple formats."""
    
    DMCA_NOTICE_TEMPLATE = """
NOTICE OF CLAIMED INFRINGEMENT UNDER 17 U.S.C. § 512(c)(3)

INTELLECTUAL PROPERTY NOTICE

I am writing to notify you of content that infringes copyrights owned or controlled by {rights_holder}.

1. IDENTIFICATION OF INFRINGING MATERIAL
The following material has been identified as infringing {protected_content}:
- URL(s): {urls}
- Platform(s): {platforms}
- Detection Date: {detection_date}
- Confidence Score: {confidence_score}

2. IDENTIFICATION OF PROPRIETARY CONTENT
The proprietary content being infringed is:
- Title: {asset_title}
- Type: {asset_type}
- Copyright Holder: {rights_holder}

3. STATEMENT UNDER PENALTY OF PERJURY
I declare under penalty of perjury that the information provided herein is accurate and that I am authorized to act on behalf of the copyright owner.

4. CONTACT INFORMATION
Contact: {contact_name}
Email: {contact_email}
Phone: {contact_phone}

Signature: {signature}
Date: {date}
"""
    
    @staticmethod
    def generate_csv_report(incidents: list[dict], filepath: Optional[str] = None) -> str | bytes:
        """
        Generate CSV report of takedown incidents.
        
        Args:
            incidents: List of incident dicts with detection info
            filepath: Optional file path to save report
            
        Returns:
            CSV content as string or bytes
        """
        try:
            output = io.StringIO()
            
            if not incidents:
                logger.warning("No incidents to include in CSV report")
                return ""
            
            # Extract headers from first incident
            incident_keys = set()
            for inc in incidents:
                incident_keys.update(inc.keys())
            
            headers = sorted(list(incident_keys))
            
            writer = csv.DictWriter(output, fieldnames=headers)
            writer.writeheader()
            
            for incident in incidents:
                # Ensure all incidents have all fields
                row = {header: incident.get(header, "") for header in headers}
                writer.writerow(row)
            
            csv_content = output.getvalue()
            
            if filepath:
                with open(filepath, 'w', newline='') as f:
                    f.write(csv_content)
                logger.info(f"CSV report saved to {filepath}")
            
            return csv_content
        except Exception as e:
            logger.error(f"Failed to generate CSV report: {e}")
            raise
    
    @staticmethod
    def generate_json_report(incidents: list[dict], filepath: Optional[str] = None) -> str:
        """
        Generate JSON report of takedown incidents.
        
        Args:
            incidents: List of incident dicts with detection info
            filepath: Optional file path to save report
            
        Returns:
            JSON content as string
        """
        try:
            report = {
                "generated_at": datetime.utcnow().isoformat(),
                "total_incidents": len(incidents),
                "incidents": incidents,
            }
            
            json_content = json.dumps(report, indent=2, default=str)
            
            if filepath:
                with open(filepath, 'w') as f:
                    json.dump(report, f, indent=2, default=str)
                logger.info(f"JSON report saved to {filepath}")
            
            return json_content
        except Exception as e:
            logger.error(f"Failed to generate JSON report: {e}")
            raise
    
    @staticmethod
    def generate_pdf_report(
        incidents: list[dict],
        company_name: str,
        contact_info: dict,
        filepath: Optional[str] = None
    ) -> bytes:
        """
        Generate professional PDF takedown report.
        
        Args:
            incidents: List of incident dicts with detection info
            company_name: Name of the company filing the takedown
            contact_info: Dict with 'name', 'email', 'phone' keys
            filepath: Optional file path to save report
            
        Returns:
            PDF content as bytes
        """
        try:
            # Create in-memory PDF
            pdf_buffer = io.BytesIO()
            doc = SimpleDocTemplate(
                pdf_buffer,
                pagesize=letter,
                rightMargin=0.75*inch,
                leftMargin=0.75*inch,
                topMargin=0.75*inch,
                bottomMargin=0.75*inch,
            )
            
            elements = []
            styles = getSampleStyleSheet()
            
            # Add title
            title_style = ParagraphStyle(
                'CustomTitle',
                parent=styles['Heading1'],
                fontSize=16,
                textColor=colors.HexColor('#1f4788'),
                spaceAfter=12,
                alignment=1,  # Center
            )
            elements.append(Paragraph("PIRACY TAKEDOWN REPORT", title_style))
            elements.append(Spacer(1, 0.2*inch))
            
            # Add report metadata
            metadata_style = styles['Normal']
            elements.append(Paragraph(f"<b>Generated:</b> {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}", metadata_style))
            elements.append(Paragraph(f"<b>Company:</b> {company_name}", metadata_style))
            elements.append(Paragraph(f"<b>Total Incidents:</b> {len(incidents)}", metadata_style))
            elements.append(Spacer(1, 0.3*inch))
            
            # Add contact information
            elements.append(Paragraph("<b>Contact Information:</b>", styles['Heading2']))
            contact_text = f"""
            <b>Name:</b> {contact_info.get('name', 'N/A')}<br/>
            <b>Email:</b> {contact_info.get('email', 'N/A')}<br/>
            <b>Phone:</b> {contact_info.get('phone', 'N/A')}
            """
            elements.append(Paragraph(contact_text, metadata_style))
            elements.append(Spacer(1, 0.3*inch))
            
            # Add incidents table
            if incidents:
                elements.append(Paragraph("<b>Detected Incidents:</b>", styles['Heading2']))
                
                # Prepare table data
                table_headers = ["Platform", "URL", "Detection Time", "Confidence", "Asset", "Status"]
                table_data = [table_headers]
                
                for inc in incidents[:20]:  # Limit to first 20 incidents per page
                    row = [
                        inc.get('platform', ''),
                        inc.get('source_reference', '')[:40],  # Truncate long URLs
                        inc.get('detection_time', '')[:10],  # Just date
                        f"{float(inc.get('confidence', 0)):.2%}",
                        inc.get('asset_title', '')[:20],
                        inc.get('status', 'detected'),
                    ]
                    table_data.append(row)
                
                table = Table(table_data, colWidths=[1*inch, 2*inch, 1*inch, 1*inch, 1*inch, 0.8*inch])
                table.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1f4788')),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                    ('FONTSIZE', (0, 0), (-1, 0), 10),
                    ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                    ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
                    ('GRID', (0, 0), (-1, -1), 1, colors.black),
                    ('FONTSIZE', (0, 1), (-1, -1), 8),
                ]))
                
                elements.append(table)
                elements.append(Spacer(1, 0.3*inch))
                
                # Add DMCA notice template
                if len(incidents) > 20:
                    elements.append(PageBreak())
                
                elements.append(Paragraph("<b>DMCA Notice Template:</b>", styles['Heading2']))
                dmca_text = TakedownReportService._format_dmca_notice(
                    company_name=company_name,
                    contact_info=contact_info,
                    incidents=incidents[:5],  # Show first 5 as examples
                )
                elements.append(Paragraph(dmca_text, metadata_style))
            
            # Build PDF
            doc.build(elements)
            pdf_content = pdf_buffer.getvalue()
            
            if filepath:
                with open(filepath, 'wb') as f:
                    f.write(pdf_content)
                logger.info(f"PDF report saved to {filepath}")
            
            return pdf_content
        except Exception as e:
            logger.error(f"Failed to generate PDF report: {e}")
            raise
    
    @staticmethod
    def _format_dmca_notice(
        company_name: str,
        contact_info: dict,
        incidents: list[dict],
    ) -> str:
        """Format DMCA notice text."""
        urls = ", ".join(set(inc.get('source_reference', 'unknown') for inc in incidents))[:200]
        platforms = ", ".join(set(inc.get('platform', 'unknown') for inc in incidents))
        confidence = sum(float(inc.get('confidence', 0)) for inc in incidents) / max(1, len(incidents))
        
        notice = f"""
NOTICE OF CLAIMED INFRINGEMENT<br/>
<br/>
1. <b>Identification of Infringing Material:</b><br/>
The following content has been identified as infringing copyrights:<br/>
URLs: {urls}<br/>
Platforms: {platforms}<br/>
Detection Confidence: {confidence:.1%}<br/>
<br/>
2. <b>Protected Content:</b><br/>
Copyright Owner: {company_name}<br/>
<br/>
3. <b>Requester Information:</b><br/>
Name: {contact_info.get('name', 'N/A')}<br/>
Email: {contact_info.get('email', 'N/A')}<br/>
Phone: {contact_info.get('phone', 'N/A')}<br/>
<br/>
4. <b>Statement:</b><br/>
I declare under penalty of perjury that I am authorized to act on behalf of the copyright owner 
and that the information provided is accurate.
        """
        return notice.strip()


class TakedownReportBuilder:
    """Helper class to build incident data for reports."""
    
    @staticmethod
    def build_incident_row(
        enforcement_action: dict,
        incident: dict,
        asset: dict,
    ) -> dict:
        """
        Build a single incident row for report generation.
        
        Args:
            enforcement_action: EnforcementAction from database
            incident: Incident from database
            asset: Asset from database
            
        Returns:
            Dict with flattened incident data
        """
        return {
            "incident_id": incident.get('id'),
            "action_id": enforcement_action.get('id'),
            "platform": incident.get('evidence_items', [{}])[0].get('source_platform', 'unknown'),
            "source_reference": incident.get('evidence_items', [{}])[0].get('location', 'unknown'),
            "asset_title": asset.get('title', 'unknown'),
            "asset_type": asset.get('asset_type', 'unknown'),
            "confidence": incident.get('infringement_confidence', 0.0),
            "status": enforcement_action.get('status', 'queued'),
            "action_type": enforcement_action.get('action_type', 'takedown'),
            "detection_time": incident.get('created_at', ''),
            "updated_time": enforcement_action.get('updated_at', ''),
            "infringement_type": incident.get('attack_type', 'unauthorized_reuse'),
            "evidence_count": len(incident.get('evidence_items', [])),
            "visual_similarity": incident.get('visual_similarity', 0.0),
            "ocr_overlap": incident.get('ocr_overlap', 0.0),
            "watermark_score": incident.get('watermark_score', 0.0),
            "notes": enforcement_action.get('notes', ''),
        }
