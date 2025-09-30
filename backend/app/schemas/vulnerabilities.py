"""
Pydantic schemas for vulnerability definitions and educational content
"""

from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime

from schemas.base import BaseSchema, TimestampMixin, SeverityLevel


class VulnerabilityDefinitionResponse(BaseSchema, TimestampMixin):
    """Schema for vulnerability definition response"""
    id: str = Field(..., description="Vulnerability definition ID")
    name: str = Field(..., description="Vulnerability name")
    swc_id: str = Field(..., description="Smart Contract Weakness Classification ID")
    severity: SeverityLevel = Field(..., description="Default severity level")
    
    # Content
    description: str = Field(..., description="Brief description")
    description_md: Optional[str] = Field(None, description="Detailed description in Markdown")
    exploitation_md: Optional[str] = Field(None, description="Exploitation techniques in Markdown")
    remediation_md: Optional[str] = Field(None, description="Remediation guidance in Markdown")
    
    # References
    references: Optional[List[str]] = Field(None, description="External references and resources")
    
    class Config:
        schema_extra = {
            "example": {
                "id": "reentrancy_checks_effects",
                "name": "Reentrancy",
                "swc_id": "SWC-107",
                "severity": "critical",
                "description": "A function makes an external call to an untrusted contract before updating its state",
                "description_md": "# Reentrancy Vulnerability\n\nReentrancy occurs when...",
                "exploitation_md": "## Exploitation Steps\n\n1. Deploy malicious contract...",
                "remediation_md": "## How to Fix\n\n1. Apply Checks-Effects-Interactions pattern...",
                "references": [
                    "https://consensys.github.io/smart-contract-best-practices/attacks/reentrancy/"
                ],
                "created_at": "2025-09-27T10:00:00Z",
                "updated_at": "2025-09-27T10:00:00Z"
            }
        }


class VulnerabilityList(BaseSchema):
    """Schema for listing vulnerability definitions"""
    id: str = Field(..., description="Vulnerability definition ID")
    name: str = Field(..., description="Vulnerability name")
    swc_id: str = Field(..., description="SWC ID")
    severity: SeverityLevel = Field(..., description="Default severity level")
    description: str = Field(..., description="Brief description")
    
    class Config:
        schema_extra = {
            "example": {
                "id": "reentrancy_checks_effects",
                "name": "Reentrancy",
                "swc_id": "SWC-107",
                "severity": "critical",
                "description": "A function makes an external call to an untrusted contract before updating its state"
            }
        }


class VulnerabilityStats(BaseSchema):
    """Schema for vulnerability statistics"""
    vulnerability_id: str = Field(..., description="Vulnerability definition ID")
    name: str = Field(..., description="Vulnerability name")
    total_findings: int = Field(..., ge=0, description="Total findings across all contracts")
    affected_contracts: int = Field(..., ge=0, description="Number of contracts affected")
    severity_distribution: Dict[str, int] = Field(..., description="Distribution by severity")
    
    class Config:
        schema_extra = {
            "example": {
                "vulnerability_id": "reentrancy_checks_effects",
                "name": "Reentrancy",
                "total_findings": 150,
                "affected_contracts": 89,
                "severity_distribution": {
                    "critical": 120,
                    "high": 25,
                    "medium": 5,
                    "low": 0
                }
            }
        }