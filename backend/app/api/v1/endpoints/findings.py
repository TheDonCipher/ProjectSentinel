"""
Findings management endpoints
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, and_
from typing import List, Optional
import uuid
import logging

from core.database import get_db, Finding, Scan, Contract, VulnerabilityDefinition, User
from core.auth import get_current_user
from schemas.findings import FindingResponse, FindingUpdate, FindingsList, FindingsSummary
from schemas.base import PaginatedResponse, PaginationMeta

router = APIRouter()
logger = logging.getLogger(__name__)


@router.get("/scan/{scan_id}", response_model=PaginatedResponse)
async def get_scan_findings(
    scan_id: str,
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(25, ge=1, le=100, description="Items per page"),
    severity: Optional[str] = Query(None, description="Filter by severity"),
    vulnerability_type: Optional[str] = Query(None, description="Filter by vulnerability type"),
    include_false_positives: bool = Query(False, description="Include findings marked as false positives"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get findings for a specific scan with filtering and pagination
    """
    try:
        scan_uuid = uuid.UUID(scan_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid scan ID format"
        )
    
    # Verify scan belongs to user
    scan = db.query(Scan).filter(
        Scan.id == scan_uuid,
        Scan.user_id == current_user.id
    ).first()
    
    if not scan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Scan not found"
        )
    
    # Build query
    query = db.query(Finding).filter(Finding.scan_id == scan_uuid)
    
    # Apply filters
    if not include_false_positives:
        query = query.filter(Finding.is_false_positive == False)
    
    if severity:
        query = query.filter(
            func.coalesce(Finding.severity_override, Finding.severity) == severity
        )
    
    if vulnerability_type:
        query = query.filter(Finding.vulnerability_id == vulnerability_type)
    
    # Get total count
    total_items = query.count()
    
    # Apply pagination
    offset = (page - 1) * page_size
    findings = query.order_by(Finding.created_at.desc()).offset(offset).limit(page_size).all()
    
    # Convert to response format
    findings_list = []
    for finding in findings:
        findings_list.append(FindingsList(
            id=str(finding.id),
            vulnerability_id=finding.vulnerability_id,
            title=finding.title,
            severity=finding.severity_override or finding.severity,
            confidence=finding.confidence,
            detector_name=finding.detector_name,
            is_false_positive=finding.is_false_positive,
            created_at=finding.created_at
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
    
    return PaginatedResponse(items=findings_list, meta=meta)


@router.get("/{finding_id}", response_model=FindingResponse)
async def get_finding(
    finding_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get detailed information about a specific finding
    """
    try:
        finding_uuid = uuid.UUID(finding_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid finding ID format"
        )
    
    # Get finding with scan ownership verification
    finding = db.query(Finding).join(Scan).filter(
        Finding.id == finding_uuid,
        Scan.user_id == current_user.id
    ).first()
    
    if not finding:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Finding not found"
        )
    
    # Get contract address
    contract = db.query(Contract).filter(Contract.id == finding.contract_id).first()
    
    # Build location object
    location = None
    if finding.location:
        from schemas.findings import FindingLocation
        location = FindingLocation(**finding.location)
    
    # Build evidence object
    evidence = None
    if finding.evidence:
        from schemas.findings import FindingEvidence
        evidence = FindingEvidence(**finding.evidence)
    
    # Get remediation from vulnerability definition
    vuln_def = db.query(VulnerabilityDefinition).filter(
        VulnerabilityDefinition.id == finding.vulnerability_id
    ).first()
    
    remediation = None
    if vuln_def:
        from schemas.findings import FindingRemediation
        remediation = FindingRemediation(
            recommendation=vuln_def.remediation_md or "Review vulnerability and apply security best practices",
            resource_url=vuln_def.references[0] if vuln_def.references else None
        )
    
    return FindingResponse(
        id=str(finding.id),
        scan_id=str(finding.scan_id),
        contract_address=contract.address if contract else "unknown",
        vulnerability_id=finding.vulnerability_id,
        detector_name=finding.detector_name,
        title=finding.title,
        description=finding.description,
        severity=finding.severity,
        confidence=finding.confidence,
        location=location,
        evidence=evidence,
        remediation=remediation,
        severity_override=finding.severity_override,
        is_false_positive=finding.is_false_positive,
        notes=finding.notes,
        created_at=finding.created_at,
        updated_at=finding.updated_at
    )


@router.patch("/{finding_id}", response_model=FindingResponse)
async def update_finding(
    finding_id: str,
    finding_update: FindingUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Update finding details (severity override, false positive flag, notes)
    """
    try:
        finding_uuid = uuid.UUID(finding_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid finding ID format"
        )
    
    # Get finding with scan ownership verification
    finding = db.query(Finding).join(Scan).filter(
        Finding.id == finding_uuid,
        Scan.user_id == current_user.id
    ).first()
    
    if not finding:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Finding not found"
        )
    
    # Update fields
    if finding_update.severity_override is not None:
        finding.severity_override = finding_update.severity_override
    
    if finding_update.is_false_positive is not None:
        finding.is_false_positive = finding_update.is_false_positive
    
    if finding_update.notes is not None:
        finding.notes = finding_update.notes
    
    finding.updated_at = func.now()
    
    db.commit()
    db.refresh(finding)
    
    logger.info(f"Updated finding {finding.id} by user {current_user.email}")
    
    return await get_finding(finding_id, current_user, db)


@router.get("/scan/{scan_id}/summary", response_model=FindingsSummary)
async def get_scan_findings_summary(
    scan_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get summary statistics for findings in a scan
    """
    try:
        scan_uuid = uuid.UUID(scan_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid scan ID format"
        )
    
    # Verify scan belongs to user
    scan = db.query(Scan).filter(
        Scan.id == scan_uuid,
        Scan.user_id == current_user.id
    ).first()
    
    if not scan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Scan not found"
        )
    
    # Get severity counts using effective severity (override or original)
    severity_counts = db.query(
        func.coalesce(Finding.severity_override, Finding.severity).label('effective_severity'),
        func.count().label('count')
    ).filter(
        Finding.scan_id == scan_uuid
    ).group_by('effective_severity').all()
    
    # Initialize counts
    counts = {
        'critical': 0,
        'high': 0,
        'medium': 0,
        'low': 0,
        'info': 0
    }
    
    total = 0
    for severity, count in severity_counts:
        if severity in counts:
            counts[severity] = count
            total += count
    
    # Get false positive count
    false_positives = db.query(func.count(Finding.id)).filter(
        Finding.scan_id == scan_uuid,
        Finding.is_false_positive == True
    ).scalar()
    
    return FindingsSummary(
        total=total,
        critical=counts['critical'],
        high=counts['high'],
        medium=counts['medium'],
        low=counts['low'],
        info=counts['info'],
        false_positives=false_positives
    )


@router.post("/submit", response_model=schemas.AnalysisSubmissionResponse)
async def submit_analysis_results(
    analysis_results: schemas.AnalysisSubmission,
    db: Session = Depends(get_db)
):
    """
    Submit analysis results from the Analysis Engine
    This endpoint is used by the message queue consumer to store findings
    """
    try:
        logger.info(f"Receiving analysis submission for contract {analysis_results.contract_address}")
        
        # Find or create the contract
        contract = await _find_or_create_contract(
            db, 
            analysis_results.contract_address, 
            analysis_results.chain_id,
            analysis_results.analysis_metadata.get("bytecode")
        )
        
        # Create a scan record
        scan = await _create_scan_from_analysis(db, contract, analysis_results)
        
        # Process and store findings
        stored_findings = []
        if analysis_results.analysis_results:
            stored_findings = await _store_analysis_findings(
                db, scan, contract, analysis_results.analysis_results
            )
        
        # Update scan summary
        await _update_scan_summary(db, scan, stored_findings, analysis_results.summary)
        
        # Update contract statistics
        await _update_contract_stats(db, contract)
        
        db.commit()
        
        response = schemas.AnalysisSubmissionResponse(
            success=True,
            scan_id=str(scan.id),
            contract_id=str(contract.id),
            findings_stored=len(stored_findings),
            message="Analysis results stored successfully"
        )
        
        logger.info(
            f"Successfully stored analysis for {analysis_results.contract_address}: "
            f"{len(stored_findings)} findings in scan {scan.id}"
        )
        
        return response
        
    except Exception as e:
        logger.error(f"Error storing analysis results: {e}")
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Failed to store analysis results: {str(e)}"
        )


# Helper functions for analysis submission

async def _find_or_create_contract(
    db: Session, 
    address: str, 
    chain_id: int, 
    bytecode: Optional[str] = None
):
    """Find existing contract or create new one"""
    import hashlib
    from sqlalchemy.sql import func
    
    # First, ensure the chain exists
    chain = db.query(Chain).filter(Chain.chain_id == chain_id).first()
    if not chain:
        # Create chain if it doesn't exist
        chain = Chain(
            name=f"Chain {chain_id}",
            chain_id=chain_id,
            is_active=True
        )
        db.add(chain)
        db.flush()
    
    # Look for existing contract
    contract = db.query(Contract).filter(
        Contract.address == address.lower(),
        Contract.chain_id == chain.id
    ).first()
    
    if contract:
        # Update last seen and bytecode if provided
        contract.last_scanned = func.now()
        if bytecode and not contract.bytecode:
            contract.bytecode = bytecode
            contract.bytecode_hash = hashlib.sha256(bytecode.encode()).hexdigest()
        return contract
    
    # Create new contract
    contract = Contract(
        address=address.lower(),
        chain_id=chain.id,
        bytecode=bytecode,
        bytecode_hash=hashlib.sha256(bytecode.encode()).hexdigest() if bytecode else None,
        first_seen=func.now(),
        last_scanned=func.now()
    )
    
    db.add(contract)
    db.flush()
    return contract


async def _create_scan_from_analysis(
    db: Session, 
    contract, 
    analysis_results: schemas.AnalysisSubmission
):
    """Create a scan record from analysis results"""
    from sqlalchemy.sql import func
    import secrets
    
    # Create a system user if none exists (for automated scans)
    system_user = db.query(User).filter(User.email == "system@sentinel.internal").first()
    if not system_user:
        system_user = User(
            email="system@sentinel.internal",
            api_key=secrets.token_urlsafe(32),
            is_active=True
        )
        db.add(system_user)
        db.flush()
    
    scan = Scan(
        user_id=system_user.id,
        chain_id=contract.chain_id,
        contract_id=contract.id,
        target_type="contract_address",
        target_identifier=contract.address,
        status="completed",
        started_at=func.now(),
        completed_at=func.now()
    )
    
    db.add(scan)
    db.flush()
    return scan


async def _store_analysis_findings(
    db: Session,
    scan,
    contract,
    findings_data: List[Dict[str, Any]]
):
    """Store individual findings from analysis results"""
    
    stored_findings = []
    
    for finding_data in findings_data:
        try:
            # Map the finding data to our schema
            vulnerability_type = finding_data.get("vulnerability_type", "unknown")
            
            # Try to map to existing vulnerability definition
            vuln_def = db.query(VulnerabilityDefinition).filter(
                VulnerabilityDefinition.name.ilike(f"%{vulnerability_type}%")
            ).first()
            
            if not vuln_def:
                # Create a generic vulnerability definition
                vuln_id = vulnerability_type.lower().replace(" ", "_").replace("/", "_")
                vuln_def = VulnerabilityDefinition(
                    id=vuln_id,
                    name=vulnerability_type,
                    swc_id=finding_data.get("swc_id", "SWC-000"),
                    severity=finding_data.get("severity", "medium"),
                    description=finding_data.get("description", f"Vulnerability of type: {vulnerability_type}")
                )
                db.add(vuln_def)
                db.flush()
            
            # Create the finding
            finding = Finding(
                scan_id=scan.id,
                contract_id=contract.id,
                vulnerability_id=vuln_def.id,
                detector_name=finding_data.get("detector_id", "unknown"),
                title=finding_data.get("title", vulnerability_type),
                description=finding_data.get("description", ""),
                severity=finding_data.get("severity", "medium"),
                confidence=finding_data.get("confidence", "medium"),
                location=finding_data.get("location", {}),
                evidence=finding_data.get("evidence", {})
            )
            
            db.add(finding)
            stored_findings.append(finding)
            
        except Exception as e:
            logger.warning(f"Failed to store finding {finding_data.get('title', 'unknown')}: {e}")
            continue
    
    db.flush()
    return stored_findings


async def _update_scan_summary(
    db: Session,
    scan,
    findings,
    summary: Optional[Dict[str, Any]]
):
    """Update scan with summary statistics"""
    
    # Count findings by severity
    severity_counts = {}
    for finding in findings:
        severity = finding.severity
        severity_counts[severity] = severity_counts.get(severity, 0) + 1
    
    scan.total_findings = len(findings)
    scan.critical_count = severity_counts.get("critical", 0)
    scan.high_count = severity_counts.get("high", 0)
    scan.medium_count = severity_counts.get("medium", 0)
    scan.low_count = severity_counts.get("low", 0)


async def _update_contract_stats(db: Session, contract):
    """Update contract statistics"""
    from sqlalchemy.sql import func
    
    # Update scan count
    contract.scan_count = db.query(Scan).filter(
        Scan.contract_id == contract.id
    ).count()
    
    # Update last scanned
    contract.last_scanned = func.now()