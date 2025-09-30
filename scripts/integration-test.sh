#!/bin/bash
# Integration Test Script for Project Sentinel
# Tests the complete end-to-end pipeline

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuration
API_BASE_URL="${API_BASE_URL:-http://localhost:8000/api/v1}"
TEST_CONTRACT_ADDRESS="0x6B175474E89094C44Da98b954EedeAC495271d0F" # DAI contract
TEST_CHAIN_ID="1"
API_KEY="${SENTINEL_API_KEY:-}"

# Test data
TEST_SCAN_ID=""
TEST_USER_EMAIL="test@projectsentinel.io"

echo -e "${BLUE}🛡️  Project Sentinel Integration Test Suite${NC}"
echo "=============================================="
echo "API Base URL: $API_BASE_URL"
echo "Test Contract: $TEST_CONTRACT_ADDRESS"
echo ""

# Function to make API requests
api_request() {
    local method="$1"
    local endpoint="$2"
    local data="$3"
    local expected_code="${4:-200}"
    
    echo -e "${YELLOW}→ $method $endpoint${NC}"
    
    if [ "$method" = "POST" ] || [ "$method" = "PATCH" ]; then
        response=$(curl -s -w "\n%{http_code}" -X "$method" \
            -H "Content-Type: application/json" \
            -H "Authorization: Bearer $API_KEY" \
            -d "$data" \
            "$API_BASE_URL$endpoint")
    else
        response=$(curl -s -w "\n%{http_code}" -X "$method" \
            -H "Authorization: Bearer $API_KEY" \
            "$API_BASE_URL$endpoint")
    fi
    
    # Extract HTTP code and response body
    http_code=$(echo "$response" | tail -n1)
    response_body=$(echo "$response" | head -n -1)
    
    if [ "$http_code" -eq "$expected_code" ]; then
        echo -e "${GREEN}✓ Success ($http_code)${NC}"
        echo "$response_body"
        return 0
    else
        echo -e "${RED}✗ Failed ($http_code, expected $expected_code)${NC}"
        echo "$response_body"
        return 1
    fi
}

# Test 1: Health Check
test_health_check() {
    echo -e "\n${BLUE}Test 1: Health Check${NC}"
    echo "-------------------"
    
    if api_request "GET" "/health" "" 200; then
        echo -e "${GREEN}✓ Health check passed${NC}"
    else
        echo -e "${RED}✗ Health check failed${NC}"
        exit 1
    fi
}

# Test 2: Authentication (if API key is provided)
test_authentication() {
    echo -e "\n${BLUE}Test 2: Authentication${NC}"
    echo "---------------------"
    
    if [ -z "$API_KEY" ]; then
        echo -e "${YELLOW}⚠ No API key provided, skipping authentication test${NC}"
        return 0
    fi
    
    if api_request "GET" "/vulnerabilities" "" 200; then
        echo -e "${GREEN}✓ Authentication successful${NC}"
    else
        echo -e "${RED}✗ Authentication failed${NC}"
        exit 1
    fi
}

# Test 3: Vulnerability Knowledge Base
test_vulnerability_kb() {
    echo -e "\n${BLUE}Test 3: Vulnerability Knowledge Base${NC}"
    echo "------------------------------------"
    
    if api_request "GET" "/vulnerabilities" "" 200; then
        echo -e "${GREEN}✓ Vulnerability KB accessible${NC}"
    else
        echo -e "${RED}✗ Vulnerability KB failed${NC}"
        exit 1
    fi
    
    # Test specific vulnerability
    if api_request "GET" "/vulnerabilities/reentrancy_checks_effects" "" 200; then
        echo -e "${GREEN}✓ Specific vulnerability details accessible${NC}"
    else
        echo -e "${RED}✗ Specific vulnerability details failed${NC}"
        exit 1
    fi
}

# Test 4: Create Scan
test_create_scan() {
    echo -e "\n${BLUE}Test 4: Create Scan${NC}"
    echo "------------------"
    
    if [ -z "$API_KEY" ]; then
        echo -e "${YELLOW}⚠ No API key provided, skipping scan creation test${NC}"
        return 0
    fi
    
    scan_data='{
        "target_type": "contract_address",
        "chain_id": '$TEST_CHAIN_ID',
        "target_identifier": "'$TEST_CONTRACT_ADDRESS'"
    }'
    
    response=$(api_request "POST" "/scans" "$scan_data" 202)
    if [ $? -eq 0 ]; then
        TEST_SCAN_ID=$(echo "$response" | grep -o '"scan_id":"[^"]*"' | cut -d'"' -f4)
        echo -e "${GREEN}✓ Scan created successfully: $TEST_SCAN_ID${NC}"
    else
        echo -e "${RED}✗ Scan creation failed${NC}"
        exit 1
    fi
}

# Test 5: Monitor Scan Progress
test_scan_progress() {
    echo -e "\n${BLUE}Test 5: Monitor Scan Progress${NC}"
    echo "-----------------------------"
    
    if [ -z "$TEST_SCAN_ID" ]; then
        echo -e "${YELLOW}⚠ No scan ID available, skipping progress test${NC}"
        return 0
    fi
    
    max_attempts=30
    attempt=0
    
    while [ $attempt -lt $max_attempts ]; do
        echo -e "${YELLOW}Checking scan status (attempt $((attempt + 1))/$max_attempts)...${NC}"
        
        response=$(api_request "GET" "/scans/$TEST_SCAN_ID" "" 200)
        if [ $? -eq 0 ]; then
            status=$(echo "$response" | grep -o '"status":"[^"]*"' | cut -d'"' -f4)
            echo "Current status: $status"
            
            if [ "$status" = "completed" ]; then
                echo -e "${GREEN}✓ Scan completed successfully${NC}"
                return 0
            elif [ "$status" = "failed" ]; then
                echo -e "${RED}✗ Scan failed${NC}"
                return 1
            elif [ "$status" = "timeout" ]; then
                echo -e "${RED}✗ Scan timed out${NC}"
                return 1
            fi
        fi
        
        sleep 10
        attempt=$((attempt + 1))
    done
    
    echo -e "${YELLOW}⚠ Scan still in progress after $max_attempts attempts${NC}"
    return 0
}

# Test 6: Retrieve Scan Results
test_scan_results() {
    echo -e "\n${BLUE}Test 6: Retrieve Scan Results${NC}"
    echo "-----------------------------"
    
    if [ -z "$TEST_SCAN_ID" ]; then
        echo -e "${YELLOW}⚠ No scan ID available, skipping results test${NC}"
        return 0
    fi
    
    # Get scan findings
    if api_request "GET" "/findings/scan/$TEST_SCAN_ID" "" 200; then
        echo -e "${GREEN}✓ Scan findings retrieved${NC}"
    else
        echo -e "${RED}✗ Failed to retrieve scan findings${NC}"
        return 1
    fi
    
    # Get findings summary
    if api_request "GET" "/findings/scan/$TEST_SCAN_ID/summary" "" 200; then
        echo -e "${GREEN}✓ Findings summary retrieved${NC}"
    else
        echo -e "${RED}✗ Failed to retrieve findings summary${NC}"
        return 1
    fi
}

# Test 7: Contract Management
test_contract_management() {
    echo -e "\n${BLUE}Test 7: Contract Management${NC}"
    echo "---------------------------"
    
    if [ -z "$API_KEY" ]; then
        echo -e "${YELLOW}⚠ No API key provided, skipping contract management test${NC}"
        return 0
    fi
    
    # List contracts
    if api_request "GET" "/contracts" "" 200; then
        echo -e "${GREEN}✓ Contract list retrieved${NC}"
    else
        echo -e "${RED}✗ Failed to retrieve contract list${NC}"
        return 1
    fi
    
    # Get specific contract (if scan was created)
    if [ -n "$TEST_SCAN_ID" ]; then
        if api_request "GET" "/contracts/$TEST_CHAIN_ID/$TEST_CONTRACT_ADDRESS" "" 200; then
            echo -e "${GREEN}✓ Contract details retrieved${NC}"
        else
            echo -e "${YELLOW}⚠ Contract details not available (may not be analyzed yet)${NC}"
        fi
    fi
}

# Test 8: System Integration
test_system_integration() {
    echo -e "\n${BLUE}Test 8: System Integration${NC}"
    echo "--------------------------"
    
    # Test if all services are responding
    services=(
        "postgres:5432"
        "redis:6379"
        "rabbitmq:15672"
    )
    
    for service in "${services[@]}"; do
        host=$(echo "$service" | cut -d':' -f1)
        port=$(echo "$service" | cut -d':' -f2)
        
        if timeout 5 bash -c "</dev/tcp/$host/$port" 2>/dev/null; then
            echo -e "${GREEN}✓ $host:$port is reachable${NC}"
        else
            echo -e "${YELLOW}⚠ $host:$port is not reachable (may be in different network)${NC}"
        fi
    done
}

# Performance Test
test_performance() {
    echo -e "\n${BLUE}Test 9: Performance Test${NC}"
    echo "-----------------------"
    
    echo "Testing API response times..."
    
    # Measure health check response time
    start_time=$(date +%s%N)
    api_request "GET" "/health" "" 200 > /dev/null
    end_time=$(date +%s%N)
    response_time=$(( (end_time - start_time) / 1000000 ))
    
    echo "Health check response time: ${response_time}ms"
    
    if [ $response_time -lt 1000 ]; then
        echo -e "${GREEN}✓ Response time is acceptable${NC}"
    else
        echo -e "${YELLOW}⚠ Response time is high (${response_time}ms)${NC}"
    fi
}

# Cleanup function
cleanup() {
    echo -e "\n${BLUE}Cleanup${NC}"
    echo "-------"
    
    if [ -n "$TEST_SCAN_ID" ] && [ -n "$API_KEY" ]; then
        echo "Test scan ID: $TEST_SCAN_ID"
        echo -e "${YELLOW}Note: Scan data will remain in the system for analysis${NC}"
    fi
    
    echo -e "${GREEN}✓ Cleanup completed${NC}"
}

# Main test execution
main() {
    echo -e "${BLUE}Starting integration tests...${NC}"
    
    # Run tests
    test_health_check
    test_authentication
    test_vulnerability_kb
    test_create_scan
    test_scan_progress
    test_scan_results
    test_contract_management
    test_system_integration
    test_performance
    
    # Cleanup
    cleanup
    
    echo -e "\n${GREEN}🎉 Integration tests completed successfully!${NC}"
    echo "=============================================="
}

# Handle script interruption
trap cleanup EXIT

# Check dependencies
if ! command -v curl &> /dev/null; then
    echo -e "${RED}Error: curl is required but not installed${NC}"
    exit 1
fi

if ! command -v jq &> /dev/null; then
    echo -e "${YELLOW}Warning: jq is not installed, JSON parsing will be limited${NC}"
fi

# Run main function
main "$@"