"""
Pydantic schemas for findings-related API endpoints
"""

from pydantic import BaseModel, Field, validator
from typing import Optional, Dict, Any, List
from datetime import datetime

from schemas.base import (
    BaseSchema, 
    TimestampMixin, 
    IDMixin,
    SeverityLevel,
    ConfidenceLevel,
    validate_ethereum_address
)


class FindingLocation(BaseSchema):
    """Schema for vulnerability location information"""
    function: Optional[str] = Field(None, description="Function name where vulnerability was found")
    line_number: Optional[int] = Field(None, ge=1, description="Line number in source code")
    pc: Optional[int] = Field(None, ge=0, description="Program counter in bytecode")
    source_map: Optional[str] = Field(None, description="Source mapping information")
    
    class Config:
        schema_extra = {
            "example": {
                "function": "withdraw(uint256)",
                "line_number": 23,
                "pc": 1234,
                "source_map": "23:50:1"
            }
        }


class FindingEvidence(BaseSchema):
    """Schema for vulnerability evidence"""
    snippet: Optional[str] = Field(None, description="Code snippet showing vulnerability")
    call_trace: Optional[List[str]] = Field(None, description="Function call trace")
    transaction_sequence: Optional[List[str]] = Field(None, description="Transaction sequence for exploitation")
    symbolic_execution_trace: Optional[Dict[str, Any]] = Field(None, description="Symbolic execution details")
    
    class Config:
        schema_extra = {
            "example": {
                "snippet": "msg.sender.call{value: _amount}('')",
                "call_trace": [
                    "VulnerableVault.withdraw()",
                    "--> external_call",
                    "--> VulnerableVault.withdraw()"
                ],
                "transaction_sequence": ["0x1234...abcd", "0x5678...efgh"]
            }
        }


class FindingRemediation(BaseSchema):
    """Schema for vulnerability remediation information"""
    recommendation: str = Field(..., description="Recommended fix for the vulnerability")
    resource_url: Optional[str] = Field(None, description="Link to additional resources")
    
    class Config:
        schema_extra = {
            "example": {
                "recommendation": "Apply the 'Checks-Effects-Interactions' pattern. Update state before external calls.",
                "resource_url": "https://consensys.github.io/smart-contract-best-practices/attacks/reentrancy/"
            }
        }


class FindingResponse(BaseSchema, IDMixin, TimestampMixin):
    """Schema for vulnerability finding response"""
    scan_id: str = Field(..., description="ID of the scan that found this vulnerability")
    contract_address: str = Field(..., description="Contract address where vulnerability was found")
    vulnerability_id: str = Field(..., description="Vulnerability definition ID")
    
    # Finding details
    detector_name: str = Field(..., description="Name of the analyzer that found this vulnerability")
    title: str = Field(..., description="Vulnerability title")
    description: str = Field(..., description="Detailed description of the vulnerability")
    severity: SeverityLevel = Field(..., description="Vulnerability severity level")
    confidence: ConfidenceLevel = Field(..., description="Confidence level of the finding")
    
    # Location and evidence
    location: Optional[FindingLocation] = Field(None, description="Location information")
    evidence: Optional[FindingEvidence] = Field(None, description="Evidence and proof details")
    remediation: Optional[FindingRemediation] = Field(None, description="Remediation guidance")
    
    # User overrides
    severity_override: Optional[SeverityLevel] = Field(None, description="User-overridden severity")
    is_false_positive: bool = Field(False, description="Whether marked as false positive")
    notes: Optional[str] = Field(None, description="User notes")
    
    @validator('contract_address')
    def validate_contract_address(cls, v):
        return validate_ethereum_address(v)
    
    @property
    def effective_severity(self) -> SeverityLevel:
        """Get the effective severity (override or original)"""
        return self.severity_override or self.severity
    
    class Config:
        schema_extra = {
            "example": {
                "id": "f1e2d3c4-b5a6-9870-5432-109876fedcba",
                "scan_id": "a1b2c3d4-e5f6-7890-1234-567890abcdef",
                "contract_address": "0xab5801a7d398351b8be11c439e05c5b3259aec9b",
                "vulnerability_id": "reentrancy_checks_effects",
                "detector_name": "SlitherAnalyzer",
                "title": "Reentrancy Vulnerability",
                "description": "State-changing external call before balance update allows reentrancy attacks",
                "severity": "critical",
                "confidence": "high",
                "location": {
                    "function": "withdraw(uint256)",
                    "line_number": 23,
                    "pc": 1234
                },
                "evidence": {
                    "snippet": "msg.sender.call{value: _amount}('')",
                    "call_trace": ["VulnerableVault.withdraw()"]
                },
                "remediation": {
                    "recommendation": "Apply the 'Checks-Effects-Interactions' pattern",
                    "resource_url": "https://consensys.github.io/smart-contract-best-practices/attacks/reentrancy/"
                },
                "severity_override": None,
                "is_false_positive": False,
                "notes": None,
                "created_at": "2025-09-27T18:35:10Z",
                "updated_at": "2025-09-27T18:35:10Z"
            }
        }


class FindingUpdate(BaseSchema):
    """Schema for updating finding details"""
    severity_override: Optional[SeverityLevel] = Field(None, description="Override severity level")
    is_false_positive: Optional[bool] = Field(None, description="Mark as false positive")
    notes: Optional[str] = Field(None, description="User notes")
    
    class Config:
        schema_extra = {
            "example": {
                "severity_override": "medium",
                "is_false_positive": False,
                "notes": "Confirmed vulnerability, high priority for fix"
            }
        }


class FindingsList(BaseSchema):
    """Schema for listing findings with basic information"""
    id: str = Field(..., description="Finding ID")
    vulnerability_id: str = Field(..., description="Vulnerability type ID")
    title: str = Field(..., description="Vulnerability title")
    severity: SeverityLevel = Field(..., description="Severity level")
    confidence: ConfidenceLevel = Field(..., description="Confidence level")
    detector_name: str = Field(..., description="Detector that found this vulnerability")
    is_false_positive: bool = Field(False, description="Whether marked as false positive")
    created_at: datetime = Field(..., description="Creation timestamp")
    
    class Config:
        schema_extra = {
            "example": {
                "id": "f1e2d3c4-b5a6-9870-5432-109876fedcba",
                "vulnerability_id": "reentrancy_checks_effects",
                "title": "Reentrancy Vulnerability",
                "severity": "critical",
                "confidence": "high",
                "detector_name": "SlitherAnalyzer",
                "is_false_positive": False,
                "created_at": "2025-09-27T18:35:10Z"
            }
        }


class FindingsSummary(BaseSchema):
    """Schema for findings summary by severity"""
    total: int = Field(..., ge=0, description="Total number of findings")
    critical: int = Field(0, ge=0, description="Critical severity findings")
    high: int = Field(0, ge=0, description="High severity findings")
    medium: int = Field(0, ge=0, description="Medium severity findings")
    low: int = Field(0, ge=0, description="Low severity findings")
    info: int = Field(0, ge=0, description="Info level findings")
    false_positives: int = Field(0, ge=0, description="Findings marked as false positives")
    
    class Config:
        schema_extra = {
            "example": {
                "total": 21,
                "critical": 2,
                "high": 4,
                "medium": 8,
                "low": 7,
                "info": 0,
                "false_positives": 2
            }
        }


class AnalysisSubmission(BaseSchema):
    """Schema for analysis results submission from Analysis Engine"""
    contract_address: str = Field(..., description="Contract address that was analyzed")
    chain_id: int = Field(..., description="Blockchain chain ID")
    analysis_results: List[Dict[str, Any]] = Field(..., description="List of vulnerability findings")
    analysis_metadata: Dict[str, Any] = Field(default_factory=dict, description="Analysis engine metadata")
    summary: Optional[Dict[str, Any]] = Field(None, description="Analysis summary statistics")
    
    @validator('contract_address')
    def validate_contract_address(cls, v):
        return validate_ethereum_address(v)


class AnalysisSubmissionResponse(BaseSchema):
    """Response schema for analysis submission"""
    success: bool = Field(..., description="Whether the submission was successful")
    scan_id: str = Field(..., description="ID of the created scan")
    contract_id: str = Field(..., description="ID of the contract record")
    findings_stored: int = Field(..., description="Number of findings stored")
    message: str = Field(..., description="Status message")