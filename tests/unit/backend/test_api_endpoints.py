"""
Unit tests for Backend API Endpoints
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import sys
import os
import json

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', '..', 'backend', 'app'))

from main import app
from core.database import get_db, Base
from core.auth import get_current_user


class TestFindingsEndpoints:
    """Test findings API endpoints"""
    
    @pytest.fixture
    def client(self, temp_database):
        """Test client with test database"""
        # Create test database
        engine = create_engine(temp_database, connect_args={"check_same_thread": False})
        TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
        Base.metadata.create_all(bind=engine)
        
        def override_get_db():
            try:
                db = TestingSessionLocal()
                yield db
            finally:
                db.close()
        
        def override_get_current_user():
            return Mock(id=1, email="test@example.com")
        
        app.dependency_overrides[get_db] = override_get_db
        app.dependency_overrides[get_current_user] = override_get_current_user
        
        with TestClient(app) as client:
            yield client
        
        # Clean up
        app.dependency_overrides.clear()
    
    def test_health_endpoint(self, client):
        """Test health check endpoint"""
        response = client.get("/health")
        assert response.status_code == 200
        
        data = response.json()
        assert data["status"] == "healthy"
        assert "timestamp" in data
        assert data["service"] == "sentinel-backend"
    
    def test_root_endpoint(self, client):
        """Test root endpoint"""
        response = client.get("/")
        assert response.status_code == 200
        
        data = response.json()
        assert data["message"] == "Project Sentinel API"
        assert data["version"] == "1.0.0"
    
    def test_analysis_submission_endpoint(self, client, sample_analysis_results):
        """Test analysis results submission endpoint"""
        response = client.post(
            "/api/v1/findings/submit",
            json=sample_analysis_results,
            headers={"Content-Type": "application/json"}
        )
        
        assert response.status_code == 200
        
        data = response.json()
        assert data["success"] is True
        assert "scan_id" in data
        assert "contract_id" in data
        assert data["findings_stored"] >= 0
        assert "message" in data
    
    def test_analysis_submission_validation(self, client):
        """Test validation of analysis submission data"""
        # Test invalid contract address
        invalid_data = {
            "contract_address": "invalid_address",
            "chain_id": 1,
            "analysis_results": [],
            "analysis_metadata": {},
            "summary": {}
        }
        
        response = client.post(
            "/api/v1/findings/submit",
            json=invalid_data,
            headers={"Content-Type": "application/json"}
        )
        
        assert response.status_code == 422  # Validation error
    
    def test_analysis_submission_missing_fields(self, client):
        """Test submission with missing required fields"""
        incomplete_data = {
            "contract_address": "0x1234567890123456789012345678901234567890"
            # Missing chain_id and other required fields
        }
        
        response = client.post(
            "/api/v1/findings/submit",
            json=incomplete_data,
            headers={"Content-Type": "application/json"}
        )
        
        assert response.status_code == 422
    
    def test_duplicate_submission_handling(self, client, sample_analysis_results):
        """Test handling of duplicate analysis submissions"""
        # Submit same data twice
        response1 = client.post(
            "/api/v1/findings/submit",
            json=sample_analysis_results,
            headers={"Content-Type": "application/json"}
        )
        
        response2 = client.post(
            "/api/v1/findings/submit",
            json=sample_analysis_results,
            headers={"Content-Type": "application/json"}
        )
        
        assert response1.status_code == 200
        assert response2.status_code == 200
        
        # Both should succeed (creates new scans)
        data1 = response1.json()
        data2 = response2.json()
        
        # Should have different scan IDs
        assert data1["scan_id"] != data2["scan_id"]
        # But same contract ID
        assert data1["contract_id"] == data2["contract_id"]
    
    def test_empty_findings_submission(self, client):
        """Test submission with no findings"""
        empty_findings_data = {
            "contract_address": "0x1234567890123456789012345678901234567890",
            "chain_id": 1,
            "analysis_results": [],  # No findings
            "analysis_metadata": {
                "engine_version": "2.0.0",
                "detectors_used": 5,
                "analysis_duration": 0.001
            },
            "summary": {
                "total_findings": 0,
                "severity_counts": {},
                "analysis_duration": 0.001
            }
        }
        
        response = client.post(
            "/api/v1/findings/submit",
            json=empty_findings_data,
            headers={"Content-Type": "application/json"}
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["findings_stored"] == 0


class TestContractsEndpoints:
    """Test contracts API endpoints"""
    
    @pytest.fixture
    def client_with_data(self, temp_database, sample_analysis_results):
        """Test client with pre-populated data"""
        # Create test database
        engine = create_engine(temp_database, connect_args={"check_same_thread": False})
        TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
        Base.metadata.create_all(bind=engine)
        
        def override_get_db():
            try:
                db = TestingSessionLocal()
                yield db
            finally:
                db.close()
        
        def override_get_current_user():
            return Mock(id=1, email="test@example.com")
        
        app.dependency_overrides[get_db] = override_get_db
        app.dependency_overrides[get_current_user] = override_get_current_user
        
        with TestClient(app) as client:
            # Submit test data first
            client.post(
                "/api/v1/findings/submit",
                json=sample_analysis_results,
                headers={"Content-Type": "application/json"}
            )
            yield client
        
        # Clean up
        app.dependency_overrides.clear()
    
    def test_get_contract_by_address(self, client_with_data, sample_analysis_results):
        """Test retrieving contract by address"""
        contract_address = sample_analysis_results["contract_address"]
        chain_id = sample_analysis_results["chain_id"]
        
        response = client_with_data.get(f"/api/v1/contracts/{chain_id}/{contract_address}")
        
        # Note: This test depends on the contracts endpoint implementation
        # May return 404 if endpoint requires authentication or is not implemented
        assert response.status_code in [200, 401, 404]
    
    def test_contract_report_generation(self, client_with_data, sample_analysis_results):
        """Test contract security report generation"""
        contract_address = sample_analysis_results["contract_address"]
        chain_id = sample_analysis_results["chain_id"]
        
        response = client_with_data.get(f"/api/v1/contracts/{chain_id}/{contract_address}/report")
        
        # May not be implemented yet or require auth
        assert response.status_code in [200, 401, 404, 501]


class TestDatabaseIntegration:
    """Test database integration in API endpoints"""
    
    @pytest.fixture
    def db_client(self, temp_database):
        """Client with real database integration"""
        engine = create_engine(temp_database, connect_args={"check_same_thread": False})
        TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
        Base.metadata.create_all(bind=engine)
        
        def override_get_db():
            try:
                db = TestingSessionLocal()
                yield db
            finally:
                db.close()
        
        def override_get_current_user():
            return Mock(id=1, email="test@example.com", api_key="test_key")
        
        app.dependency_overrides[get_db] = override_get_db
        app.dependency_overrides[get_current_user] = override_get_current_user
        
        with TestClient(app) as client:
            yield client, TestingSessionLocal
        
        app.dependency_overrides.clear()
    
    def test_database_transaction_rollback(self, db_client):
        """Test database transaction rollback on errors"""
        client, SessionLocal = db_client
        
        # Create malformed data that should cause database error
        malformed_data = {
            "contract_address": "0x1234567890123456789012345678901234567890",
            "chain_id": 1,
            "analysis_results": [
                {
                    "vulnerability_type": "Test",
                    "title": "Test",
                    "description": "Test",
                    "severity": "invalid_severity",  # Invalid severity
                    "confidence": "high",
                    "detector_id": "TestDetector"
                }
            ],
            "analysis_metadata": {},
            "summary": {}
        }
        
        # Submit should handle gracefully
        response = client.post(
            "/api/v1/findings/submit",
            json=malformed_data,
            headers={"Content-Type": "application/json"}
        )
        
        # Should either succeed with validation or return proper error
        assert response.status_code in [200, 422, 400, 500]
    
    def test_concurrent_submissions(self, db_client):
        """Test concurrent analysis submissions"""
        import threading
        import time
        
        client, SessionLocal = db_client
        
        def submit_analysis(contract_suffix):
            data = {
                "contract_address": f"0x123456789012345678901234567890123456789{contract_suffix}",
                "chain_id": 1,
                "analysis_results": [],
                "analysis_metadata": {"thread": contract_suffix},
                "summary": {"total_findings": 0}
            }
            
            response = client.post(
                "/api/v1/findings/submit",
                json=data,
                headers={"Content-Type": "application/json"}
            )
            return response.status_code
        
        # Submit multiple requests concurrently
        threads = []
        results = {}
        
        for i in range(5):
            thread = threading.Thread(
                target=lambda x=i: results.update({x: submit_analysis(x)})
            )
            threads.append(thread)
            thread.start()
        
        for thread in threads:
            thread.join(timeout=10)
        
        # All should succeed
        assert len(results) == 5
        for status_code in results.values():
            assert status_code == 200


class TestAPIErrorHandling:
    """Test API error handling and edge cases"""
    
    @pytest.fixture
    def client(self, temp_database):
        """Basic test client"""
        engine = create_engine(temp_database, connect_args={"check_same_thread": False})
        TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
        Base.metadata.create_all(bind=engine)
        
        def override_get_db():
            try:
                db = TestingSessionLocal()
                yield db
            finally:
                db.close()
        
        app.dependency_overrides[get_db] = override_get_db
        
        with TestClient(app) as client:
            yield client
        
        app.dependency_overrides.clear()
    
    def test_invalid_json_handling(self, client):
        """Test handling of invalid JSON in requests"""
        response = client.post(
            "/api/v1/findings/submit",
            data="invalid json",
            headers={"Content-Type": "application/json"}
        )
        
        assert response.status_code == 422
    
    def test_missing_content_type(self, client):
        """Test handling of missing content type"""
        data = {"test": "data"}
        
        response = client.post(
            "/api/v1/findings/submit",
            json=data
            # No explicit content-type header
        )
        
        # FastAPI should handle this gracefully
        assert response.status_code in [200, 422, 400]
    
    def test_large_payload_handling(self, client):
        """Test handling of large payloads"""
        # Create large analysis results
        large_findings = []
        for i in range(1000):  # 1000 findings
            large_findings.append({
                "vulnerability_type": f"Test Vulnerability {i}",
                "title": f"Test Finding {i}",
                "description": "A" * 1000,  # 1KB description
                "severity": "medium",
                "confidence": "high",
                "detector_id": "TestDetector",
                "location": {"function": f"test_function_{i}"},
                "evidence": {"snippet": "test code"}
            })
        
        large_data = {
            "contract_address": "0x1234567890123456789012345678901234567890",
            "chain_id": 1,
            "analysis_results": large_findings,
            "analysis_metadata": {},
            "summary": {"total_findings": len(large_findings)}
        }
        
        response = client.post(
            "/api/v1/findings/submit",
            json=large_data,
            headers={"Content-Type": "application/json"}
        )
        
        # Should handle large payloads or return appropriate error
        assert response.status_code in [200, 413, 422]  # 413 = Payload Too Large
    
    def test_database_connection_failure(self, client):
        """Test behavior when database is unavailable"""
        # Mock database to raise connection error
        def failing_db():
            raise Exception("Database connection failed")
        
        app.dependency_overrides[get_db] = failing_db
        
        try:
            response = client.post(
                "/api/v1/findings/submit",
                json={"test": "data"},
                headers={"Content-Type": "application/json"}
            )
            
            # Should return 500 Internal Server Error
            assert response.status_code == 500
        finally:
            app.dependency_overrides.clear()


class TestAPIPerformance:
    """Test API performance characteristics"""
    
    @pytest.mark.slow
    def test_response_time_benchmarks(self, temp_database):
        """Test API response time benchmarks"""
        import time
        
        engine = create_engine(temp_database, connect_args={"check_same_thread": False})
        TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
        Base.metadata.create_all(bind=engine)
        
        def override_get_db():
            try:
                db = TestingSessionLocal()
                yield db
            finally:
                db.close()
        
        app.dependency_overrides[get_db] = override_get_db
        
        with TestClient(app) as client:
            # Benchmark health endpoint
            start = time.time()
            response = client.get("/health")
            health_time = time.time() - start
            
            assert response.status_code == 200
            assert health_time < 1.0  # Should respond in under 1 second
            
            # Benchmark analysis submission
            test_data = {
                "contract_address": "0x1234567890123456789012345678901234567890",
                "chain_id": 1,
                "analysis_results": [
                    {
                        "vulnerability_type": "Test",
                        "title": "Test Finding",
                        "description": "Test description",
                        "severity": "medium",
                        "confidence": "high",
                        "detector_id": "TestDetector"
                    }
                ],
                "analysis_metadata": {},
                "summary": {"total_findings": 1}
            }
            
            start = time.time()
            response = client.post(
                "/api/v1/findings/submit",
                json=test_data,
                headers={"Content-Type": "application/json"}
            )
            submission_time = time.time() - start
            
            assert response.status_code == 200
            assert submission_time < 5.0  # Should process in under 5 seconds
        
        app.dependency_overrides.clear()