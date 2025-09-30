"""
Pydantic schemas for contract-related API endpoints
"""

from pydantic import BaseModel, Field, validator
from typing import Optional, List, Dict, Any
from datetime import datetime

from schemas.base import (
    BaseSchema, 
    TimestampMixin, 
    IDMixin,
    validate_ethereum_address,
    validate_transaction_hash
)
from schemas.findings import FindingsSummary


class ContractResponse(BaseSchema, IDMixin, TimestampMixin):
    """Schema for contract information response"""
    address: str = Field(..., description="Contract address")
    chain_id: int = Field(..., description="Blockchain chain ID")
    
    # Deployment information
    deployment_block: Optional[int] = Field(None, ge=0, description="Block number where contract was deployed")
    deployment_transaction: Optional[str] = Field(None, description="Deployment transaction hash")
    first_seen: datetime = Field(..., description="When contract was first discovered")
    
    # Scan history
    last_scanned: Optional[datetime] = Field(None, description="Last scan timestamp")
    scan_count: int = Field(0, ge=0, description="Total number of scans performed")
    
    # Metadata
    name: Optional[str] = Field(None, description="Contract name if available")
    source_available: bool = Field(False, description="Whether source code is available")
    is_verified: bool = Field(False, description="Whether contract is verified")
    
    # Security summary
    total_findings: int = Field(0, ge=0, description="Total vulnerability findings")
    latest_findings_summary: Optional[FindingsSummary] = Field(None, description="Summary of latest scan findings")
    
    @validator('address')
    def validate_address(cls, v):
        return validate_ethereum_address(v)
    
    @validator('deployment_transaction', pre=True, always=True)
    def validate_deployment_tx(cls, v):
        if v and v.strip():
            return validate_transaction_hash(v)
        return None
    
    class Config:
        schema_extra = {
            "example": {
                "id": "f1e2d3c4-b5a6-9870-5432-109876fedcba",
                "address": "0xab5801a7d398351b8be11c439e05c5b3259aec9b",
                "chain_id": 1,
                "deployment_block": 18000000,
                "deployment_transaction": "0x1234567890abcdef1234567890abcdef1234567890abcdef1234567890abcdef",
                "first_seen": "2025-09-27T10:00:00Z",
                "last_scanned": "2025-09-27T18:35:10Z",
                "scan_count": 3,
                "name": "VulnerableVault",
                "source_available": True,
                "is_verified": True,
                "total_findings": 21,
                "latest_findings_summary": {
                    "total": 21,
                    "critical": 2,
                    "high": 4,
                    "medium": 8,
                    "low": 7,
                    "info": 0,
                    "false_positives": 2
                },
                "created_at": "2025-09-27T10:00:00Z",
                "updated_at": "2025-09-27T18:35:10Z"
            }
        }


class ContractList(BaseSchema):
    """Schema for listing contracts with basic information"""
    id: str = Field(..., description="Contract ID")
    address: str = Field(..., description="Contract address")
    chain_id: int = Field(..., description="Blockchain chain ID")
    name: Optional[str] = Field(None, description="Contract name if available")
    last_scanned: Optional[datetime] = Field(None, description="Last scan timestamp")
    scan_count: int = Field(0, ge=0, description="Total scans performed")
    total_findings: int = Field(0, ge=0, description="Total findings from all scans")
    is_verified: bool = Field(False, description="Whether contract is verified")
    
    @validator('address')
    def validate_address(cls, v):
        return validate_ethereum_address(v)
    
    class Config:
        schema_extra = {
            "example": {
                "id": "f1e2d3c4-b5a6-9870-5432-109876fedcba",
                "address": "0xab5801a7d398351b8be11c439e05c5b3259aec9b",
                "chain_id": 1,
                "name": "VulnerableVault",
                "last_scanned": "2025-09-27T18:35:10Z",
                "scan_count": 3,
                "total_findings": 21,
                "is_verified": True
            }
        }


class ContractReport(BaseSchema):
    """Schema for comprehensive contract security report"""
    contract_address: str = Field(..., description="Contract address")
    chain_id: int = Field(..., description="Blockchain chain ID")
    
    # Scan information
    scan_summary: Dict[str, Any] = Field(..., description="Latest scan summary")
    findings: List[Dict[str, Any]] = Field(..., description="Detailed vulnerability findings")
    
    # Analysis metadata
    last_analysis: datetime = Field(..., description="Last analysis timestamp")
    analysis_engine_version: str = Field(..., description="Version of analysis engine used")
    analyzers_used: List[str] = Field(..., description="List of analyzers that processed this contract")
    
    @validator('contract_address')
    def validate_contract_address(cls, v):
        return validate_ethereum_address(v)
    
    class Config:
        schema_extra = {
            "example": {
                "contract_address": "0xab5801a7d398351b8be11c439e05c5b3259aec9b",
                "chain_id": 1,
                "scan_summary": {
                    "status": "completed",
                    "total_findings": 21,
                    "severity_counts": {
                        "critical": 2,
                        "high": 4,
                        "medium": 8,
                        "low": 7
                    }
                },
                "findings": [
                    {
                        "vulnerability": {
                            "type": "Reentrancy",
                            "swc_id": "SWC-107",
                            "severity": "critical",
                            "description": "State-changing external call before balance update...",
                            "location": {"function": "withdraw(uint256)", "line_number": 23},
                            "evidence": {"snippet": "msg.sender.call{value: _amount}('')"}
                        },
                        "analysis_metadata": {"engine_version": "2.0.0"}
                    }
                ],
                "last_analysis": "2025-09-27T18:35:10Z",
                "analysis_engine_version": "2.0.0",
                "analyzers_used": ["SlitherAnalyzer", "MythrilAnalyzer", "PatternMatcher"]
            }
        }


class ContractUpdate(BaseSchema):
    """Schema for updating contract metadata"""
    name: Optional[str] = Field(None, description="Contract name")
    source_available: Optional[bool] = Field(None, description="Whether source code is available")
    is_verified: Optional[bool] = Field(None, description="Whether contract is verified")
    
    class Config:
        schema_extra = {
            "example": {
                "name": "SecureVault",
                "source_available": True,
                "is_verified": True
            }
        }