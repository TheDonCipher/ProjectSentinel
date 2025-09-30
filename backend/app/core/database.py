"""
Database configuration and models for Project Sentinel
SQLAlchemy setup with PostgreSQL
"""

from sqlalchemy import create_engine, Column, Integer, String, DateTime, Text, Boolean, ForeignKey, DECIMAL, JSON
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session, relationship
from sqlalchemy.dialects.postgresql import UUID, JSONB, ENUM
from sqlalchemy.sql import func
import uuid
from datetime import datetime
from typing import Generator, Optional, List, Dict, Any
import logging

from core.config import settings

logger = logging.getLogger(__name__)

# Create SQLAlchemy engine
engine = create_engine(
    settings.database_url_sync,
    echo=settings.DATABASE_ECHO,
    pool_size=10,
    max_overflow=20,
    pool_pre_ping=True,  # Verify connections before use
    pool_recycle=3600    # Recycle connections every hour
)

# Create session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Create declarative base
Base = declarative_base()


# Enums for database
ScanStatus = ENUM('pending', 'running', 'completed', 'failed', 'timeout', name='scan_status')
SeverityLevel = ENUM('critical', 'high', 'medium', 'low', 'info', name='severity_level')
ConfidenceLevel = ENUM('high', 'medium', 'low', name='confidence_level')


class User(Base):
    """User model for authentication and API access"""
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    api_key = Column(String(64), unique=True, index=True, nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    scans = relationship("Scan", back_populates="user")


class Chain(Base):
    """Blockchain network reference table"""
    __tablename__ = "chains"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)  # e.g., "Ethereum Mainnet"
    chain_id = Column(Integer, unique=True, index=True, nullable=False)  # e.g., 1
    rpc_url = Column(String(500))
    explorer_url = Column(String(500))  # e.g., "https://etherscan.io"
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    contracts = relationship("Contract", back_populates="chain")
    scans = relationship("Scan", back_populates="chain")


class Contract(Base):
    """Smart contract information"""
    __tablename__ = "contracts"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    address = Column(String(42), nullable=False, index=True)  # 0x prefixed address
    chain_id = Column(Integer, ForeignKey("chains.id"), nullable=False)
    bytecode = Column(Text)  # Runtime bytecode
    bytecode_hash = Column(String(64), index=True)  # SHA256 of bytecode for deduplication
    deployment_block = Column(Integer)
    deployment_transaction = Column(String(66))  # Transaction hash
    first_seen = Column(DateTime(timezone=True), server_default=func.now())
    last_scanned = Column(DateTime(timezone=True))
    scan_count = Column(Integer, default=0)
    
    # Metadata
    name = Column(String(255))  # Contract name if available
    source_available = Column(Boolean, default=False)
    is_verified = Column(Boolean, default=False)
    
    # Relationships
    chain = relationship("Chain", back_populates="contracts")
    findings = relationship("Finding", back_populates="contract")
    scans = relationship("Scan", back_populates="contract")
    
    def __repr__(self):
        return f"<Contract {self.address} on chain {self.chain_id}>"


class VulnerabilityDefinition(Base):
    """Educational content and definitions for vulnerability types"""
    __tablename__ = "vulnerability_definitions"
    
    id = Column(String(50), primary_key=True)  # e.g., "reentrancy_checks_effects"
    name = Column(String(255), nullable=False)  # e.g., "Reentrancy"
    swc_id = Column(String(10), index=True)  # e.g., "SWC-107"
    severity = Column(SeverityLevel, nullable=False)
    description = Column(Text, nullable=False)
    description_md = Column(Text)  # Markdown version
    exploitation_md = Column(Text)  # How to exploit
    remediation_md = Column(Text)   # How to fix
    references = Column(JSONB)      # External links and resources
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    findings = relationship("Finding", back_populates="vulnerability_definition")


class Scan(Base):
    """Analysis job tracking"""
    __tablename__ = "scans"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    chain_id = Column(Integer, ForeignKey("chains.id"), nullable=False)
    contract_id = Column(UUID(as_uuid=True), ForeignKey("contracts.id"), nullable=True)
    
    # Scan configuration
    target_type = Column(String(50), nullable=False)  # "contract_address" or "block_range"
    target_identifier = Column(String(255), nullable=False)  # Address or block range
    
    # Status tracking
    status = Column(ScanStatus, default='pending', index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    started_at = Column(DateTime(timezone=True))
    completed_at = Column(DateTime(timezone=True))
    
    # Results summary
    total_findings = Column(Integer, default=0)
    critical_count = Column(Integer, default=0)
    high_count = Column(Integer, default=0)
    medium_count = Column(Integer, default=0)
    low_count = Column(Integer, default=0)
    
    # Error tracking
    error_message = Column(Text)
    retry_count = Column(Integer, default=0)
    
    # Relationships
    user = relationship("User", back_populates="scans")
    chain = relationship("Chain", back_populates="scans")
    contract = relationship("Contract", back_populates="scans")
    findings = relationship("Finding", back_populates="scan")
    
    def __repr__(self):
        return f"<Scan {self.id} - {self.status}>"


class Finding(Base):
    """Vulnerability findings from analysis"""
    __tablename__ = "findings"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    scan_id = Column(UUID(as_uuid=True), ForeignKey("scans.id"), nullable=False, index=True)
    contract_id = Column(UUID(as_uuid=True), ForeignKey("contracts.id"), nullable=False, index=True)
    vulnerability_id = Column(String(50), ForeignKey("vulnerability_definitions.id"), nullable=False, index=True)
    
    # Finding details
    detector_name = Column(String(100), nullable=False)  # Which analyzer found this
    title = Column(String(500), nullable=False)
    description = Column(Text, nullable=False)
    severity = Column(SeverityLevel, nullable=False, index=True)
    confidence = Column(ConfidenceLevel, nullable=False)
    
    # Location information
    location = Column(JSONB)  # {"function": "withdraw()", "line": 23, "pc": 1234}
    
    # Evidence and context
    evidence = Column(JSONB)  # Code snippets, call traces, etc.
    
    # Override capabilities
    severity_override = Column(SeverityLevel)  # User can override severity
    is_false_positive = Column(Boolean, default=False)
    notes = Column(Text)  # User notes
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    scan = relationship("Scan", back_populates="findings")
    contract = relationship("Contract", back_populates="findings")
    vulnerability_definition = relationship("VulnerabilityDefinition", back_populates="findings")
    
    @property
    def effective_severity(self) -> str:
        """Get the effective severity (override or original)"""
        return self.severity_override or self.severity
    
    def __repr__(self):
        return f"<Finding {self.id} - {self.vulnerability_id} - {self.severity}>"


# Database session dependency
def get_db() -> Generator[Session, None, None]:
    """Dependency to get database session"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# Utility functions
async def init_vulnerability_definitions():
    """Initialize default vulnerability definitions"""
    db = SessionLocal()
    try:
        # Check if definitions already exist
        existing = db.query(VulnerabilityDefinition).first()
        if existing:
            logger.info("Vulnerability definitions already exist")
            return
        
        # Default vulnerability definitions
        default_vulns = [
            {
                "id": "reentrancy_checks_effects",
                "name": "Reentrancy",
                "swc_id": "SWC-107",
                "severity": "critical",
                "description": "A function makes an external call to an untrusted contract before updating its state, allowing the called contract to re-enter and manipulate state.",
                "description_md": "# Reentrancy Vulnerability\n\nReentrancy occurs when a function makes an external call before updating its internal state...",
                "exploitation_md": "## Exploitation\n\n1. Deploy malicious contract\n2. Call vulnerable function\n3. Re-enter in fallback function",
                "remediation_md": "## Remediation\n\n1. Apply Checks-Effects-Interactions pattern\n2. Use ReentrancyGuard modifier\n3. Update state before external calls",
                "references": ["https://consensys.github.io/smart-contract-best-practices/attacks/reentrancy/"]
            },
            {
                "id": "integer_overflow_underflow",
                "name": "Integer Overflow/Underflow",
                "swc_id": "SWC-101",
                "severity": "high",
                "description": "Arithmetic operations result in values outside the valid range for the data type, causing unexpected behavior.",
                "description_md": "# Integer Overflow/Underflow\n\nOccurs when arithmetic operations exceed the maximum or minimum value...",
                "exploitation_md": "## Exploitation\n\n1. Find unchecked arithmetic\n2. Provide values that cause overflow\n3. Exploit resulting state",
                "remediation_md": "## Remediation\n\n1. Use SafeMath library\n2. Upgrade to Solidity >=0.8.0\n3. Add explicit overflow checks",
                "references": ["https://docs.openzeppelin.com/contracts/4.x/utilities#math"]
            },
            {
                "id": "unchecked_external_calls",
                "name": "Unchecked External Call",
                "swc_id": "SWC-104",
                "severity": "medium",
                "description": "The return value of an external call is not checked, potentially leading to silent failures.",
                "description_md": "# Unchecked External Calls\n\nExternal calls can fail silently if return values are not checked...",
                "exploitation_md": "## Exploitation\n\n1. Cause external call to fail\n2. Contract continues as if call succeeded\n3. Exploit inconsistent state",
                "remediation_md": "## Remediation\n\n1. Always check return values\n2. Use require() for critical calls\n3. Handle failures appropriately",
                "references": ["https://consensys.github.io/smart-contract-best-practices/recommendations/#handle-errors-in-external-calls"]
            }
        ]
        
        for vuln_data in default_vulns:
            vuln = VulnerabilityDefinition(**vuln_data)
            db.add(vuln)
        
        # Add default chains
        default_chains = [
            {"name": "Ethereum Mainnet", "chain_id": 1, "rpc_url": "https://eth-mainnet.g.alchemy.com/v2/", "explorer_url": "https://etherscan.io"},
            {"name": "Ethereum Sepolia", "chain_id": 11155111, "rpc_url": "https://eth-sepolia.g.alchemy.com/v2/", "explorer_url": "https://sepolia.etherscan.io"},
            {"name": "Polygon Mainnet", "chain_id": 137, "rpc_url": "https://polygon-mainnet.g.alchemy.com/v2/", "explorer_url": "https://polygonscan.com"},
        ]
        
        for chain_data in default_chains:
            existing_chain = db.query(Chain).filter(Chain.chain_id == chain_data["chain_id"]).first()
            if not existing_chain:
                chain = Chain(**chain_data)
                db.add(chain)
        
        db.commit()
        logger.info("Initialized vulnerability definitions and chains")
        
    except Exception as e:
        logger.error(f"Failed to initialize vulnerability definitions: {e}")
        db.rollback()
        raise
    finally:
        db.close()


def create_tables():
    """Create all database tables"""
    Base.metadata.create_all(bind=engine)