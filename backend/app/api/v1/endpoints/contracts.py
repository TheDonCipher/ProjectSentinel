"""
Contract management endpoints
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, desc
from typing import List, Optional
import uuid
import logging

from core.database import get_db, Contract, Chain, Scan, Finding, User
from core.auth import get_current_user
from schemas.contracts import ContractResponse, ContractList, ContractReport, ContractUpdate
from schemas.findings import FindingsSummary
from schemas.base import PaginatedResponse, PaginationMeta

router = APIRouter()
logger = logging.getLogger(__name__)


@router.get("/", response_model=PaginatedResponse)
async def list_contracts(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(25, ge=1, le=100, description="Items per page"),
    chain_id: Optional[int] = Query(None, description="Filter by chain ID"),
    verified_only: bool = Query(False, description="Show only verified contracts"),
    has_findings: Optional[bool] = Query(None, description="Filter by presence of findings"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    List contracts with filtering and pagination
    
    Only shows contracts that the user has scanned.
    """
    # Build query - only contracts user has scanned
    query = db.query(Contract).join(Scan).filter(Scan.user_id == current_user.id)
    
    # Apply filters
    if chain_id:
        query = query.join(Chain).filter(Chain.chain_id == chain_id)
    
    if verified_only:
        query = query.filter(Contract.is_verified == True)
    
    if has_findings is not None:
        if has_findings:
            query = query.filter(Contract.scan_count > 0)
        else:
            query = query.filter(Contract.scan_count == 0)
    
    # Remove duplicates and get total count
    query = query.distinct()
    total_items = query.count()
    
    # Apply pagination
    offset = (page - 1) * page_size
    contracts = query.order_by(desc(Contract.last_scanned)).offset(offset).limit(page_size).all()
    
    # Convert to response format
    contract_list = []
    for contract in contracts:
        # Get total findings count for this contract
        total_findings = db.query(func.count(Finding.id)).join(Scan).filter(
            Scan.contract_id == contract.id,
            Scan.user_id == current_user.id
        ).scalar()
        
        contract_list.append(ContractList(
            id=str(contract.id),
            address=contract.address,
            chain_id=contract.chain_id,
            name=contract.name,
            last_scanned=contract.last_scanned,
            scan_count=contract.scan_count,
            total_findings=total_findings or 0,
            is_verified=contract.is_verified
        ))
    
    # Build pagination metadata
    total_pages = (total_items + page_size - 1) // page_size
    meta = PaginationMeta(
        page=page,
        page_size=page_size,
        total_items=total_items,
        total_pages=total_pages,
        has_next=page < total_pages,
        has_previous=page > 1
    )
    
    return PaginatedResponse(items=contract_list, meta=meta)


@router.get("/{chain_id}/{address}", response_model=ContractResponse)
async def get_contract(
    chain_id: int,
    address: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get detailed information about a specific contract
    """
    # Validate and normalize address
    try:
        from schemas.base import validate_ethereum_address
        normalized_address = validate_ethereum_address(address)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    
    # Get chain
    chain = db.query(Chain).filter(Chain.chain_id == chain_id).first()
    if not chain:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Chain {chain_id} not found"
        )
    
    # Get contract
    contract = db.query(Contract).filter(
        Contract.address == normalized_address,
        Contract.chain_id == chain.id
    ).first()
    
    if not contract:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Contract {address} not found on chain {chain_id}"
        )
    
    # Verify user has scanned this contract
    user_scan = db.query(Scan).filter(
        Scan.contract_id == contract.id,
        Scan.user_id == current_user.id
    ).first()
    
    if not user_scan:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. You have not scanned this contract."
        )
    
    # Get total findings for this contract (user's scans only)
    total_findings = db.query(func.count(Finding.id)).join(Scan).filter(
        Scan.contract_id == contract.id,
        Scan.user_id == current_user.id
    ).scalar()
    
    # Get latest findings summary
    latest_findings_summary = None
    latest_scan = db.query(Scan).filter(
        Scan.contract_id == contract.id,
        Scan.user_id == current_user.id,
        Scan.status == "completed"
    ).order_by(desc(Scan.completed_at)).first()
    
    if latest_scan:
        # Get severity counts for latest scan
        severity_counts = db.query(
            func.coalesce(Finding.severity_override, Finding.severity).label('effective_severity'),
            func.count().label('count')
        ).filter(
            Finding.scan_id == latest_scan.id
        ).group_by('effective_severity').all()
        
        counts = {'critical': 0, 'high': 0, 'medium': 0, 'low': 0, 'info': 0}
        total = 0
        for severity, count in severity_counts:
            if severity in counts:
                counts[severity] = count
                total += count
        
        false_positives = db.query(func.count(Finding.id)).filter(
            Finding.scan_id == latest_scan.id,
            Finding.is_false_positive == True
        ).scalar()
        
        latest_findings_summary = FindingsSummary(
            total=total,
            critical=counts['critical'],
            high=counts['high'],
            medium=counts['medium'],
            low=counts['low'],
            info=counts['info'],
            false_positives=false_positives
        )
    
    return ContractResponse(
        id=str(contract.id),
        address=contract.address,
        chain_id=chain_id,
        deployment_block=contract.deployment_block,
        deployment_transaction=contract.deployment_transaction,
        first_seen=contract.first_seen,
        last_scanned=contract.last_scanned,
        scan_count=contract.scan_count,
        name=contract.name,
        source_available=contract.source_available,
        is_verified=contract.is_verified,
        total_findings=total_findings or 0,
        latest_findings_summary=latest_findings_summary,
        created_at=contract.first_seen,
        updated_at=contract.last_scanned
    )


@router.get("/{chain_id}/{address}/report", response_model=ContractReport)
async def get_contract_report(
    chain_id: int,
    address: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get comprehensive security report for a contract
    
    Provides detailed analysis results including all findings from the latest scan.
    """
    # Get contract first (this validates access)
    contract_response = await get_contract(chain_id, address, current_user, db)
    
    # Get latest completed scan
    contract = db.query(Contract).filter(
        Contract.address == address.lower(),
        Contract.chain_id == db.query(Chain).filter(Chain.chain_id == chain_id).first().id
    ).first()
    
    latest_scan = db.query(Scan).filter(
        Scan.contract_id == contract.id,
        Scan.user_id == current_user.id,
        Scan.status == "completed"
    ).order_by(desc(Scan.completed_at)).first()
    
    if not latest_scan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No completed scans found for this contract"
        )
    
    # Build scan summary
    scan_summary = {
        "status": latest_scan.status,
        "total_findings": latest_scan.total_findings,
        "severity_counts": {
            "critical": latest_scan.critical_count,
            "high": latest_scan.high_count,
            "medium": latest_scan.medium_count,
            "low": latest_scan.low_count
        }
    }
    
    # Get detailed findings
    findings = db.query(Finding).filter(Finding.scan_id == latest_scan.id).all()
    
    findings_data = []
    for finding in findings:
        finding_data = {
            "vulnerability": {
                "type": finding.vulnerability_id,
                "swc_id": "SWC-" + finding.vulnerability_id.split("_")[0].upper(),  # Simplified mapping
                "severity": finding.severity_override or finding.severity,
                "description": finding.description,
                "location": finding.location,
                "evidence": finding.evidence
            },
            "analysis_metadata": {
                "engine_version": "2.0.0",
                "detector_id": finding.detector_name,
                "analysis_timestamp": finding.created_at.isoformat()
            }
        }
        findings_data.append(finding_data)
    
    # Get unique analyzers used
    analyzers_used = list(set(finding.detector_name for finding in findings))
    
    return ContractReport(
        contract_address=contract.address,
        chain_id=chain_id,
        scan_summary=scan_summary,
        findings=findings_data,
        last_analysis=latest_scan.completed_at,
        analysis_engine_version="2.0.0",
        analyzers_used=analyzers_used
    )


@router.patch("/{chain_id}/{address}", response_model=ContractResponse)
async def update_contract(
    chain_id: int,
    address: str,
    contract_update: ContractUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Update contract metadata
    
    Allows updating contract name, verification status, and other metadata.
    """
    # Get contract first (this validates access)
    contract_response = await get_contract(chain_id, address, current_user, db)
    
    # Get contract entity
    contract = db.query(Contract).filter(
        Contract.address == address.lower(),
        Contract.chain_id == db.query(Chain).filter(Chain.chain_id == chain_id).first().id
    ).first()
    
    # Update fields
    if contract_update.name is not None:
        contract.name = contract_update.name
    
    if contract_update.source_available is not None:
        contract.source_available = contract_update.source_available
    
    if contract_update.is_verified is not None:
        contract.is_verified = contract_update.is_verified
    
    db.commit()
    db.refresh(contract)
    
    logger.info(f"Updated contract {contract.address} metadata by user {current_user.email}")
    
    return await get_contract(chain_id, address, current_user, db)