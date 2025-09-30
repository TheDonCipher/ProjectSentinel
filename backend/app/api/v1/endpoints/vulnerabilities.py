"""
Vulnerability definitions and educational content endpoints
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List, Optional
import logging

from core.database import get_db, VulnerabilityDefinition, Finding, Scan, User
from core.auth import get_current_user
from schemas.vulnerabilities import VulnerabilityDefinitionResponse, VulnerabilityList, VulnerabilityStats
from schemas.base import PaginatedResponse, PaginationMeta

router = APIRouter()
logger = logging.getLogger(__name__)


@router.get("/", response_model=PaginatedResponse)
async def list_vulnerabilities(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(25, ge=1, le=100, description="Items per page"),
    severity: Optional[str] = Query(None, description="Filter by severity"),
    swc_id: Optional[str] = Query(None, description="Filter by SWC ID"),
    db: Session = Depends(get_db)
):
    """
    List all vulnerability definitions with pagination and filtering
    
    This endpoint provides access to the vulnerability knowledge base.
    No authentication required as this is educational content.
    """
    # Build query
    query = db.query(VulnerabilityDefinition)
    
    # Apply filters
    if severity:
        query = query.filter(VulnerabilityDefinition.severity == severity)
    
    if swc_id:
        query = query.filter(VulnerabilityDefinition.swc_id == swc_id)
    
    # Get total count
    total_items = query.count()
    
    # Apply pagination
    offset = (page - 1) * page_size
    vulnerabilities = query.order_by(VulnerabilityDefinition.name).offset(offset).limit(page_size).all()
    
    # Convert to response format
    vuln_list = []
    for vuln in vulnerabilities:
        vuln_list.append(VulnerabilityList(
            id=vuln.id,
            name=vuln.name,
            swc_id=vuln.swc_id,
            severity=vuln.severity,
            description=vuln.description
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
    
    return PaginatedResponse(items=vuln_list, meta=meta)


@router.get("/{vulnerability_id}", response_model=VulnerabilityDefinitionResponse)
async def get_vulnerability(
    vulnerability_id: str,
    db: Session = Depends(get_db)
):
    """
    Get detailed information about a specific vulnerability
    
    Returns complete educational content including exploitation and remediation guidance.
    No authentication required as this is educational content.
    """
    vulnerability = db.query(VulnerabilityDefinition).filter(
        VulnerabilityDefinition.id == vulnerability_id
    ).first()
    
    if not vulnerability:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Vulnerability definition '{vulnerability_id}' not found"
        )
    
    return VulnerabilityDefinitionResponse(
        id=vulnerability.id,
        name=vulnerability.name,
        swc_id=vulnerability.swc_id,
        severity=vulnerability.severity,
        description=vulnerability.description,
        description_md=vulnerability.description_md,
        exploitation_md=vulnerability.exploitation_md,
        remediation_md=vulnerability.remediation_md,
        references=vulnerability.references,
        created_at=vulnerability.created_at,
        updated_at=vulnerability.updated_at
    )


@router.get("/stats/summary", response_model=List[VulnerabilityStats])
async def get_vulnerability_statistics(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get statistics about vulnerability findings across all user's scans
    
    Provides insights into the most common vulnerabilities found.
    """
    # Get vulnerability statistics for the current user's scans
    stats_query = db.query(
        VulnerabilityDefinition.id,
        VulnerabilityDefinition.name,
        func.count(Finding.id).label('total_findings'),
        func.count(func.distinct(Finding.contract_id)).label('affected_contracts')
    ).outerjoin(Finding).outerjoin(Scan).filter(
        Scan.user_id == current_user.id
    ).group_by(
        VulnerabilityDefinition.id,
        VulnerabilityDefinition.name
    ).all()
    
    vulnerability_stats = []
    
    for vuln_id, vuln_name, total_findings, affected_contracts in stats_query:
        # Get severity distribution for this vulnerability
        severity_dist = db.query(
            func.coalesce(Finding.severity_override, Finding.severity).label('effective_severity'),
            func.count().label('count')
        ).join(Scan).filter(
            Finding.vulnerability_id == vuln_id,
            Scan.user_id == current_user.id
        ).group_by('effective_severity').all()
        
        severity_distribution = {}
        for severity, count in severity_dist:
            severity_distribution[severity] = count
        
        vulnerability_stats.append(VulnerabilityStats(
            vulnerability_id=vuln_id,
            name=vuln_name,
            total_findings=total_findings or 0,
            affected_contracts=affected_contracts or 0,
            severity_distribution=severity_distribution
        ))
    
    # Sort by total findings (most common first)
    vulnerability_stats.sort(key=lambda x: x.total_findings, reverse=True)
    
    return vulnerability_stats


@router.get("/swc/{swc_id}", response_model=List[VulnerabilityDefinitionResponse])
async def get_vulnerabilities_by_swc(
    swc_id: str,
    db: Session = Depends(get_db)
):
    """
    Get all vulnerability definitions for a specific SWC ID
    
    Some SWC IDs may have multiple vulnerability definitions with different patterns.
    No authentication required as this is educational content.
    """
    vulnerabilities = db.query(VulnerabilityDefinition).filter(
        VulnerabilityDefinition.swc_id == swc_id
    ).all()
    
    if not vulnerabilities:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No vulnerability definitions found for SWC ID '{swc_id}'"
        )
    
    result = []
    for vulnerability in vulnerabilities:
        result.append(VulnerabilityDefinitionResponse(
            id=vulnerability.id,
            name=vulnerability.name,
            swc_id=vulnerability.swc_id,
            severity=vulnerability.severity,
            description=vulnerability.description,
            description_md=vulnerability.description_md,
            exploitation_md=vulnerability.exploitation_md,
            remediation_md=vulnerability.remediation_md,
            references=vulnerability.references,
            created_at=vulnerability.created_at,
            updated_at=vulnerability.updated_at
        ))
    
    return result