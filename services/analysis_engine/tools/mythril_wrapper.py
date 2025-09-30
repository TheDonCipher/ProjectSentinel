"""
Mythril Wrapper - Dynamic Application Security Testing (DAST)
Integrates Mythril symbolic execution engine for deep vulnerability analysis
"""

import os
import json
import tempfile
import subprocess
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass
from pathlib import Path
import logging
from datetime import datetime

from mythril.mythril import MythrilDisassembler, MythrilAnalyzer
from mythril.analysis.report import Report, Issue
from mythril.ethereum import util
from mythril.laser.ethereum.svm import LaserEVM
from mythril.analysis.security import fire_lasers
from mythril.support.support_args import args

from detectors.base import (
    BaseDetector,
    DetectorType,
    VulnerabilityFinding, 
    Severity, 
    Confidence, 
    AnalysisContext,
    Location,
    Evidence,
    Remediation
)
import logging

def setup_logger(name):
    return logging.getLogger(name)

def log_execution_time(func):
    """Simple decorator for timing execution"""
    def wrapper(*args, **kwargs):
        import time
        start = time.time()
        result = func(*args, **kwargs)
        end = time.time()
        logger.debug(f"{func.__name__} took {end - start:.2f}s")
        return result
    return wrapper

logger = setup_logger(__name__)


@dataclass
class MythrilConfig:
    """Configuration for Mythril analysis"""
    execution_timeout: int = 600  # 10 minutes
    max_depth: int = 22
    loop_bound: int = 3
    call_depth_limit: int = 3
    create_timeout: int = 10
    enable_iprof: bool = False
    solver_timeout: int = 10000
    parallel_solving: bool = True
    pruning_factor: float = 1.0


class MythrilAnalyzer(BaseDetector):
    """
    Wrapper for Mythril symbolic execution engine
    Performs Dynamic Application Security Testing (DAST) on smart contract bytecode
    """

    def __init__(self, config: Optional[MythrilConfig] = None):
        super().__init__()
        self.config = config or MythrilConfig()
        self.name = "MythrilAnalyzer"
        self.version = "0.23.25"  # Mythril version
        
        # Initialize Mythril components
        self._setup_mythril_args()
        
    def _setup_mythril_args(self):
        """Configure Mythril analysis parameters"""
        args.execution_timeout = self.config.execution_timeout
        args.max_depth = self.config.max_depth
        args.loop_bound = self.config.loop_bound
        args.call_depth_limit = self.config.call_depth_limit
        args.create_timeout = self.config.create_timeout
        args.enable_iprof = self.config.enable_iprof
        args.solver_timeout = self.config.solver_timeout
        args.parallel_solving = self.config.parallel_solving
        args.pruning_factor = self.config.pruning_factor

    @property
    def detector_type(self) -> DetectorType:
        return DetectorType.DYNAMIC

    @property
    def vulnerability_types(self) -> List[str]:
        return self.get_supported_vulnerability_types()

    @property
    def supported_standards(self) -> List[str]:
        return ["ERC20", "ERC721", "ERC1155", "Generic"]

    def detect(self, context: AnalysisContext) -> List[VulnerabilityFinding]:
        """
        Main detection method required by BaseDetector interface
        """
        return self.analyze_contract(
            context.bytecode, 
            context.contract_address, 
            context
        )

    @log_execution_time
    def analyze_contract(
        self, 
        bytecode: str, 
        contract_address: str,
        context: AnalysisContext
    ) -> List[VulnerabilityFinding]:
        """
        Perform symbolic execution analysis on contract bytecode
        
        Args:
            bytecode: Contract runtime bytecode (hex string)
            contract_address: Contract address for context
            context: Analysis context with metadata
            
        Returns:
            List of vulnerability findings from symbolic execution
        """
        findings = []
        
        try:
            logger.info(f"Starting Mythril analysis for contract {contract_address}")
            
            # Validate bytecode
            if not self._validate_bytecode(bytecode):
                logger.warning(f"Invalid bytecode for contract {contract_address}")
                return findings
            
            # Create Mythril disassembler
            disassembler = MythrilDisassembler(eth_code=bytecode)
            
            # Create analyzer instance
            analyzer = MythrilAnalyzer(
                disassembler=disassembler,
                address=contract_address,
                execution_timeout=self.config.execution_timeout
            )
            
            # Execute symbolic analysis
            logger.debug(f"Executing symbolic analysis with timeout {self.config.execution_timeout}s")
            report = analyzer.fire_lasers()
            
            # Process findings
            findings = self._process_mythril_report(report, contract_address, context)
            
            logger.info(f"Mythril analysis completed. Found {len(findings)} vulnerabilities")
            
        except Exception as e:
            logger.error(f"Mythril analysis failed for {contract_address}: {str(e)}")
            # Don't re-raise - return empty findings to allow pipeline to continue
            
        return findings

    def _validate_bytecode(self, bytecode: str) -> bool:
        """Validate that bytecode is properly formatted"""
        if not bytecode or bytecode == "0x":
            return False
            
        # Remove 0x prefix if present
        clean_bytecode = bytecode[2:] if bytecode.startswith("0x") else bytecode
        
        # Check if valid hex
        try:
            bytes.fromhex(clean_bytecode)
            return len(clean_bytecode) > 0
        except ValueError:
            return False

    def _process_mythril_report(
        self, 
        report: Report, 
        contract_address: str,
        context: AnalysisContext
    ) -> List[VulnerabilityFinding]:
        """Convert Mythril report to standardized vulnerability findings"""
        findings = []
        
        for issue in report.issues:
            try:
                finding = self._convert_mythril_issue(issue, contract_address, context)
                if finding:
                    findings.append(finding)
            except Exception as e:
                logger.warning(f"Failed to convert Mythril issue: {str(e)}")
                continue
                
        return findings

    def _convert_mythril_issue(
        self, 
        issue: Issue, 
        contract_address: str,
        context: AnalysisContext
    ) -> Optional[VulnerabilityFinding]:
        """Convert individual Mythril issue to VulnerabilityFinding"""
        
        # Map Mythril issue types to our vulnerability types
        vuln_mapping = {
            "Integer Overflow": {
                "type": "Integer Overflow/Underflow",
                "swc_id": "SWC-101",
                "severity": Severity.HIGH
            },
            "Integer Underflow": {
                "type": "Integer Overflow/Underflow", 
                "swc_id": "SWC-101",
                "severity": Severity.HIGH
            },
            "Reentrancy": {
                "type": "Reentrancy",
                "swc_id": "SWC-107", 
                "severity": Severity.CRITICAL
            },
            "External Call To User-Supplied Address": {
                "type": "Unchecked External Call",
                "swc_id": "SWC-104",
                "severity": Severity.MEDIUM
            },
            "State change after external call": {
                "type": "Reentrancy",
                "swc_id": "SWC-107",
                "severity": Severity.HIGH
            },
            "Unprotected Ether Withdrawal": {
                "type": "Access Control",
                "swc_id": "SWC-105",
                "severity": Severity.CRITICAL
            },
            "Exception State": {
                "type": "Exception Handling",
                "swc_id": "SWC-110", 
                "severity": Severity.MEDIUM
            }
        }
        
        # Get vulnerability info
        vuln_info = vuln_mapping.get(issue.title)
        if not vuln_info:
            logger.debug(f"Unmapped Mythril issue type: {issue.title}")
            # Create generic mapping for unknown types
            vuln_info = {
                "type": issue.title,
                "swc_id": "SWC-000",
                "severity": Severity.MEDIUM
            }
        
        # Extract location information
        location_info = self._extract_location_info(issue)
        location = Location(
            function=location_info.get("function", "unknown"),
            line_number=location_info.get("line_number"),
            instruction_offset=location_info.get("pc", 0)
        )
        
        # Build evidence
        evidence = Evidence(
            code_snippet=issue.code if hasattr(issue, 'code') else issue.description[:200],
            affected_variables=self._extract_affected_variables(issue),
            transaction_sequence=self._extract_transaction_sequence(issue),
            additional_info={
                "symbolic_execution_trace": self._extract_execution_trace(issue),
                "issue_address": str(issue.address) if issue.address else "unknown"
            }
        )
        
        # Get remediation advice
        remediation_info = self._get_remediation_advice(vuln_info["type"])
        remediation = Remediation(
            recommendation=remediation_info["recommendation"],
            references=[remediation_info["resource_url"]]
        )
        
        # Create finding
        finding = VulnerabilityFinding(
            vulnerability_type=vuln_info["type"],
            title=issue.title,
            description=issue.description,
            severity=vuln_info["severity"],
            confidence=Confidence.HIGH,  # Mythril provides mathematical proofs
            detector_id=self.name,
            detector_type=self.detector_type,
            location=location,
            evidence=evidence,
            remediation=remediation
        )
        
        return finding

    def _extract_location_info(self, issue: Issue) -> Dict[str, Any]:
        """Extract location information from Mythril issue"""
        location = {
            "contract_address": str(issue.address) if issue.address else "unknown",
            "pc": issue.address if issue.address else 0,
        }
        
        # Add function name if available
        if hasattr(issue, 'function') and issue.function:
            location["function"] = issue.function
            
        # Add source mapping if available
        if hasattr(issue, 'lineno') and issue.lineno:
            location["line_number"] = issue.lineno
            
        return location

    def _extract_transaction_sequence(self, issue: Issue) -> List[str]:
        """Extract transaction sequence from Mythril issue"""
        sequence = []
        
        if hasattr(issue, 'transaction_sequence'):
            for tx in issue.transaction_sequence:
                sequence.append(str(tx))
        
        return sequence

    def _extract_execution_trace(self, issue: Issue) -> Dict[str, Any]:
        """Extract symbolic execution trace from Mythril issue"""
        trace = {}
        
        if hasattr(issue, 'debug') and issue.debug:
            trace["debug_info"] = issue.debug
            
        if hasattr(issue, 'source_map') and issue.source_map:
            trace["source_map"] = issue.source_map
            
        return trace

    def _extract_affected_variables(self, issue: Issue) -> List[str]:
        """Extract affected variables from Mythril issue"""
        variables = []
        
        # Try to extract from description or debug info
        if hasattr(issue, 'debug') and issue.debug:
            # This would need more sophisticated parsing based on Mythril's output format
            pass
            
        return variables

    def _get_remediation_advice(self, vulnerability_type: str) -> Dict[str, str]:
        """Get remediation advice for vulnerability type"""
        remediation_map = {
            "Integer Overflow/Underflow": {
                "recommendation": "Use SafeMath library or upgrade to Solidity >=0.8.0 which has built-in overflow protection.",
                "resource_url": "https://docs.soliditylang.org/en/v0.8.0/080-breaking-changes.html#silent-changes-of-the-semantics"
            },
            "Reentrancy": {
                "recommendation": "Apply the Checks-Effects-Interactions pattern. Update state before external calls and consider using ReentrancyGuard.",
                "resource_url": "https://consensys.github.io/smart-contract-best-practices/attacks/reentrancy/"
            },
            "Unchecked External Call": {
                "recommendation": "Always check the return value of external calls and handle failures appropriately.",
                "resource_url": "https://consensys.github.io/smart-contract-best-practices/recommendations/#handle-errors-in-external-calls"
            },
            "Access Control": {
                "recommendation": "Implement proper access control mechanisms using modifiers like onlyOwner or role-based access control.",
                "resource_url": "https://docs.openzeppelin.com/contracts/4.x/access-control"
            }
        }
        
        return remediation_map.get(
            vulnerability_type,
            {
                "recommendation": "Review the code carefully and follow smart contract security best practices.",
                "resource_url": "https://consensys.github.io/smart-contract-best-practices/"
            }
        )

    @staticmethod
    def get_supported_vulnerability_types() -> List[str]:
        """Get list of vulnerability types that Mythril can detect"""
        return [
            "Integer Overflow/Underflow",
            "Reentrancy", 
            "Unchecked External Call",
            "Access Control",
            "Exception Handling",
            "Denial of Service",
            "Bad Randomness",
            "Time Manipulation"
        ]

    def get_analysis_info(self) -> Dict[str, Any]:
        """Get information about this analyzer"""
        return {
            "name": self.name,
            "version": self.version,
            "type": "DAST",
            "technique": "Symbolic Execution",
            "supported_vulnerabilities": self.get_supported_vulnerability_types(),
            "config": {
                "execution_timeout": self.config.execution_timeout,
                "max_depth": self.config.max_depth,
                "loop_bound": self.config.loop_bound
            }
        }