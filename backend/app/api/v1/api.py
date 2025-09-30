"""
Main API router for v1 endpoints
Aggregates all endpoint routers
"""

from fastapi import APIRouter

from api.v1.endpoints import scans, findings, contracts, vulnerabilities, health

api_router = APIRouter()

# Include all endpoint routers
api_router.include_router(health.router, prefix="/health", tags=["health"])
api_router.include_router(scans.router, prefix="/scans", tags=["scans"])
api_router.include_router(findings.router, prefix="/findings", tags=["findings"])
api_router.include_router(contracts.router, prefix="/contracts", tags=["contracts"])
api_router.include_router(vulnerabilities.router, prefix="/vulnerabilities", tags=["vulnerabilities"])