"""
Base Pydantic schemas for Project Sentinel API
Common response models and base classes
"""

from pydantic import BaseModel, Field, validator
from typing import Optional, List, Dict, Any, Union
from datetime import datetime
from enum import Enum
import uuid


class ScanStatus(str, Enum):
    """Scan status enumeration"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    TIMEOUT = "timeout"


class SeverityLevel(str, Enum):
    """Vulnerability severity levels"""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class ConfidenceLevel(str, Enum):
    """Finding confidence levels"""
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class TargetType(str, Enum):
    """Scan target types"""
    CONTRACT_ADDRESS = "contract_address"
    BLOCK_RANGE = "block_range"


# Base response models
class BaseResponse(BaseModel):
    """Base response model"""
    success: bool = True
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class ErrorResponse(BaseModel):
    """Error response model"""
    error: Dict[str, Any] = Field(
        ...,
        example={
            "code": 400,
            "message": "Invalid request parameters",
            "timestamp": "2025-09-27T18:30:00Z"
        }
    )


class PaginationMeta(BaseModel):
    """Pagination metadata"""
    page: int = Field(..., ge=1, description="Current page number")
    page_size: int = Field(..., ge=1, le=100, description="Items per page")
    total_items: int = Field(..., ge=0, description="Total number of items")
    total_pages: int = Field(..., ge=0, description="Total number of pages")
    has_next: bool = Field(..., description="Whether there are more pages")
    has_previous: bool = Field(..., description="Whether there are previous pages")


class PaginatedResponse(BaseModel):
    """Base paginated response"""
    items: List[Any] = Field(..., description="List of items")
    meta: PaginationMeta = Field(..., description="Pagination metadata")


# Common field validators
def validate_ethereum_address(address: str) -> str:
    """Validate Ethereum address format"""
    if not address.startswith('0x'):
        raise ValueError('Address must start with 0x')
    if len(address) != 42:
        raise ValueError('Address must be 42 characters long')
    try:
        int(address, 16)
    except ValueError:
        raise ValueError('Address must be valid hexadecimal')
    return address.lower()


def validate_transaction_hash(tx_hash: str) -> str:
    """Validate transaction hash format"""
    if not tx_hash.startswith('0x'):
        raise ValueError('Transaction hash must start with 0x')
    if len(tx_hash) != 66:
        raise ValueError('Transaction hash must be 66 characters long')
    try:
        int(tx_hash, 16)
    except ValueError:
        raise ValueError('Transaction hash must be valid hexadecimal')
    return tx_hash.lower()


def validate_block_range(block_range: str) -> str:
    """Validate block range format (e.g., '18000000-18001000')"""
    try:
        start, end = block_range.split('-')
        start_block = int(start)
        end_block = int(end)
        
        if start_block < 0 or end_block < 0:
            raise ValueError('Block numbers must be positive')
        if start_block >= end_block:
            raise ValueError('Start block must be less than end block')
        if end_block - start_block > 10000:
            raise ValueError('Block range cannot exceed 10,000 blocks')
            
        return f"{start_block}-{end_block}"
    except ValueError as e:
        if "invalid literal" in str(e):
            raise ValueError('Block range must be in format "start-end" with integer values')
        raise


# UUID validation
def validate_uuid(uuid_string: str) -> str:
    """Validate UUID format"""
    try:
        uuid.UUID(uuid_string)
        return uuid_string
    except ValueError:
        raise ValueError('Invalid UUID format')


class BaseSchema(BaseModel):
    """Base schema with common configuration"""
    
    class Config:
        # Allow population by field name or alias
        allow_population_by_field_name = True
        # Use enum values instead of enum objects
        use_enum_values = True
        # Validate assignments
        validate_assignment = True
        # Allow extra fields for flexibility
        extra = "ignore"


class TimestampMixin(BaseModel):
    """Mixin for models with timestamps"""
    created_at: datetime = Field(..., description="Creation timestamp")
    updated_at: Optional[datetime] = Field(None, description="Last update timestamp")


class IDMixin(BaseModel):
    """Mixin for models with UUID ID"""
    id: str = Field(..., description="Unique identifier")
    
    @validator('id')
    def validate_id(cls, v):
        return validate_uuid(v)