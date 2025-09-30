"""
Pydantic schemas for scan-related API endpoints
"""

from pydantic import BaseModel, Field, validator
from typing import Optional, Dict, Any
from datetime import datetime

from schemas.base import (
    BaseSchema, 
    TimestampMixin, 
    IDMixin,
    ScanStatus, 
    TargetType,
    validate_ethereum_address,
    validate_block_range
)


class ScanCreate(BaseSchema):
    """Schema for creating a new scan"""
    target_type: TargetType = Field(..., description="Type of scan target")
    chain_id: int = Field(..., ge=1, description="Blockchain chain ID")
    target_identifier: str = Field(..., description="Contract address or block range")
    
    @validator('target_identifier')
    def validate_target_identifier(cls, v, values):
        """Validate target identifier based on target type"""
        target_type = values.get('target_type')
        
        if target_type == TargetType.CONTRACT_ADDRESS:
            return validate_ethereum_address(v)
        elif target_type == TargetType.BLOCK_RANGE:
            return validate_block_range(v)
        
        return v
    
    class Config:
        schema_extra = {
            "example": {
                "target_type": "contract_address",
                "chain_id": 1,
                "target_identifier": "0xAb5801a7D398351b8bE11C439e05C5B3259aeC9B"
            }
        }


class ScanSummary(BaseSchema):
    """Schema for scan result summary"""
    total_findings: int = Field(..., ge=0, description="Total number of findings")
    by_severity: Dict[str, int] = Field(..., description="Findings count by severity")
    
    class Config:
        schema_extra = {
            "example": {
                "total_findings": 21,
                "by_severity": {
                    "critical": 2,
                    "high": 4,
                    "medium": 8,
                    "low": 7
                }
            }
        }


class ScanResponse(BaseSchema, IDMixin, TimestampMixin):
    """Schema for scan response"""
    user_id: int = Field(..., description="User ID who initiated the scan")
    chain_id: int = Field(..., description="Blockchain chain ID")
    contract_id: Optional[str] = Field(None, description="Associated contract ID")
    
    # Scan configuration
    target_type: TargetType = Field(..., description="Type of scan target")
    target_identifier: str = Field(..., description="Contract address or block range")
    
    # Status tracking
    status: ScanStatus = Field(..., description="Current scan status")
    started_at: Optional[datetime] = Field(None, description="Scan start timestamp")
    completed_at: Optional[datetime] = Field(None, description="Scan completion timestamp")
    
    # Results summary
    summary: Optional[ScanSummary] = Field(None, description="Scan results summary")
    
    # Error information
    error_message: Optional[str] = Field(None, description="Error message if scan failed")
    retry_count: int = Field(0, ge=0, description="Number of retry attempts")
    
    class Config:
        schema_extra = {
            "example": {
                "id": "a1b2c3d4-e5f6-7890-1234-567890abcdef",
                "user_id": 1,
                "chain_id": 1,
                "contract_id": "f1e2d3c4-b5a6-9870-5432-109876fedcba",
                "target_type": "contract_address",
                "target_identifier": "0xab5801a7d398351b8be11c439e05c5b3259aec9b",
                "status": "completed",
                "created_at": "2025-09-27T18:30:00Z",
                "started_at": "2025-09-27T18:30:05Z",
                "completed_at": "2025-09-27T18:35:10Z",
                "summary": {
                    "total_findings": 21,
                    "by_severity": {
                        "critical": 2,
                        "high": 4,
                        "medium": 8,
                        "low": 7
                    }
                },
                "error_message": None,
                "retry_count": 0
            }
        }


class ScanCreateResponse(BaseSchema):
    """Schema for scan creation response"""
    scan_id: str = Field(..., description="Unique scan identifier")
    status: ScanStatus = Field(..., description="Initial scan status")
    message: str = Field(..., description="Status message")
    
    class Config:
        schema_extra = {
            "example": {
                "scan_id": "a1b2c3d4-e5f6-7890-1234-567890abcdef",
                "status": "pending",
                "message": "Scan job has been queued."
            }
        }


class ScanList(BaseSchema):
    """Schema for listing scans with basic information"""
    id: str = Field(..., description="Scan ID")
    target_type: TargetType = Field(..., description="Type of scan target")
    target_identifier: str = Field(..., description="Contract address or block range")
    status: ScanStatus = Field(..., description="Current scan status")
    created_at: datetime = Field(..., description="Creation timestamp")
    completed_at: Optional[datetime] = Field(None, description="Completion timestamp")
    total_findings: int = Field(0, ge=0, description="Total findings count")
    
    class Config:
        schema_extra = {
            "example": {
                "id": "a1b2c3d4-e5f6-7890-1234-567890abcdef",
                "target_type": "contract_address",
                "target_identifier": "0xab5801a7d398351b8be11c439e05c5b3259aec9b",
                "status": "completed",
                "created_at": "2025-09-27T18:30:00Z",
                "completed_at": "2025-09-27T18:35:10Z",
                "total_findings": 21
            }
        }


class ScanStatusUpdate(BaseSchema):
    """Schema for updating scan status"""
    status: ScanStatus = Field(..., description="New scan status")
    error_message: Optional[str] = Field(None, description="Error message if applicable")
    
    class Config:
        schema_extra = {
            "example": {
                "status": "failed",
                "error_message": "Contract bytecode could not be retrieved"
            }
        }