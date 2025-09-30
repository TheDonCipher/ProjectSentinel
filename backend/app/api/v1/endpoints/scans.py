"""
Scan management endpoints
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from typing import List, Optional
import uuid
import logging
from datetime import datetime

from core.database import get_db, Scan, Contract, Chain, User
from core.auth import get_current_user
from schemas.scans import ScanCreate, ScanResponse, ScanCreateResponse, ScanList, ScanStatusUpdate
from schemas.base import PaginatedResponse, PaginationMeta

router = APIRouter()
logger = logging.getLogger(__name__)


@router.post("/", response_model=ScanCreateResponse, status_code=status.HTTP_202_ACCEPTED)
async def create_scan(
    scan_data: ScanCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Initiate a new vulnerability scan
    
    Creates a new scan job and queues it for processing by the analysis engine.
    """
    try:
        # Validate chain exists
        chain = db.query(Chain).filter(Chain.chain_id == scan_data.chain_id).first()
        if not chain:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported chain ID: {scan_data.chain_id}"
            )
        
        # For contract address scans, find or create contract record
        contract_id = None
        if scan_data.target_type == "contract_address":
            contract = db.query(Contract).filter(
                Contract.address == scan_data.target_identifier.lower(),
                Contract.chain_id == chain.id
            ).first()
            
            if not contract:
                # Create new contract record
                contract = Contract(
                    address=scan_data.target_identifier.lower(),
                    chain_id=chain.id,
                    first_seen=datetime.utcnow()
                )
                db.add(contract)
                db.commit()
                db.refresh(contract)
            
            contract_id = contract.id
        
        # Create scan record
        scan = Scan(
            user_id=current_user.id,
            chain_id=chain.id,
            contract_id=contract_id,
            target_type=scan_data.target_type,
            target_identifier=scan_data.target_identifier.lower(),
            status="pending"
        )
        
        db.add(scan)
        db.commit()
        db.refresh(scan)
        
        # TODO: Queue scan job for analysis engine
        # This would typically publish a message to RabbitMQ
        logger.info(f"Created scan {scan.id} for user {current_user.email}")
        
        return ScanCreateResponse(
            scan_id=str(scan.id),
            status=scan.status,
            message="Scan job has been queued."
        )
        
    except Exception as e:
        logger.error(f"Failed to create scan: {e}")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create scan job"
        )


@router.get("/{scan_id}", response_model=ScanResponse)
async def get_scan(
    scan_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get detailed information about a specific scan
    
    Returns scan status, configuration, and results summary.
    """
    try:
        scan_uuid = uuid.UUID(scan_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid scan ID format"
        )
    
    scan = db.query(Scan).filter(
        Scan.id == scan_uuid,
        Scan.user_id == current_user.id
    ).first()
    
    if not scan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Scan not found"
        )
    
    # Build summary if scan is completed
    summary = None
    if scan.status == "completed":
        summary = {
            "total_findings": scan.total_findings,
            "by_severity": {
                "critical": scan.critical_count,
                "high": scan.high_count,
                "medium": scan.medium_count,
                "low": scan.low_count
            }
        }
    
    return ScanResponse(
        id=str(scan.id),
        user_id=scan.user_id,
        chain_id=scan.chain_id,
        contract_id=str(scan.contract_id) if scan.contract_id else None,
        target_type=scan.target_type,
        target_identifier=scan.target_identifier,
        status=scan.status,
        created_at=scan.created_at,
        updated_at=scan.updated_at,
        started_at=scan.started_at,
        completed_at=scan.completed_at,
        summary=summary,
        error_message=scan.error_message,
        retry_count=scan.retry_count
    )


@router.get("/", response_model=PaginatedResponse)
async def list_scans(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(25, ge=1, le=100, description="Items per page"),
    status: Optional[str] = Query(None, description="Filter by scan status"),
    target_type: Optional[str] = Query(None, description="Filter by target type"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    List scans for the current user with pagination and filtering
    """
    # Build query
    query = db.query(Scan).filter(Scan.user_id == current_user.id)
    
    # Apply filters
    if status:
        query = query.filter(Scan.status == status)
    if target_type:
        query = query.filter(Scan.target_type == target_type)
    
    # Get total count
    total_items = query.count()
    
    # Apply pagination
    offset = (page - 1) * page_size
    scans = query.order_by(Scan.created_at.desc()).offset(offset).limit(page_size).all()
    
    # Convert to response format
    scan_list = []
    for scan in scans:
        scan_list.append(ScanList(
            id=str(scan.id),
            target_type=scan.target_type,
            target_identifier=scan.target_identifier,
            status=scan.status,
            created_at=scan.created_at,
            completed_at=scan.completed_at,
            total_findings=scan.total_findings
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
    
    return PaginatedResponse(items=scan_list, meta=meta)


@router.patch("/{scan_id}/status", response_model=ScanResponse)
async def update_scan_status(
    scan_id: str,
    status_update: ScanStatusUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Update scan status (typically called by analysis engine)
    
    This endpoint is used by the analysis engine to update scan progress.
    """
    try:
        scan_uuid = uuid.UUID(scan_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid scan ID format"
        )
    
    scan = db.query(Scan).filter(
        Scan.id == scan_uuid,
        Scan.user_id == current_user.id
    ).first()
    
    if not scan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Scan not found"
        )
    
    # Update scan status
    scan.status = status_update.status
    if status_update.error_message:
        scan.error_message = status_update.error_message
    
    # Set timestamps based on status
    if status_update.status == "running" and not scan.started_at:
        scan.started_at = datetime.utcnow()
    elif status_update.status in ["completed", "failed", "timeout"]:
        scan.completed_at = datetime.utcnow()
    
    db.commit()
    db.refresh(scan)
    
    logger.info(f"Updated scan {scan.id} status to {status_update.status}")
    
    return await get_scan(scan_id, current_user, db)