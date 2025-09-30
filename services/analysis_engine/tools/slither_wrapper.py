"""
Slither Static Analysis Wrapper
Integrates Slither for comprehensive static analysis of smart contracts
"""

import subprocess
import json
import tempfile
import os
from typing import List, Dict, Any, Optional
from pathlib import Path
import logging

from detectors.base import (
    BaseDetector,
    DetectorType,
    Severity,
    Confidence,
    VulnerabilityFinding,
    AnalysisContext,
    Location,
    Evidence,
    Remediation
)

logger = logging.getLogger(__name__)


class SlitherAnalyzer(BaseDetector):
    """
    Wrapper for Slither static analysis tool
    Provides integration with Slither for comprehensive vulnerability detection
    """

    def __init__(self):
        super().__init__()
        self.name = "SlitherAnalyzer"
        self.version = "0.9.0"
        self.slither_path = "slither"  # Assume slither is in PATH

        # Map Slither impact to our severity levels
        self.severity_mapping = {
            "High": Severity.HIGH,
            "Medium": Severity.MEDIUM,
            "Low": Severity.LOW,
            "Informational": Severity.INFO,
            "Optimization": Severity.INFO
        }

        # Map Slither confidence to our confidence levels
        self.confidence_mapping = {
            "High": Confidence.HIGH,
            "Medium": Confidence.MEDIUM,
            "Low": Confidence.LOW
        }

    @property
    def detector_type(self) -> DetectorType:
        return DetectorType.STATIC

    @property
    def vulnerability_types(self) -> List[str]:
        return [
            "arbitrary-send",
            "controlled-delegatecall",
            "reentrancy",
            "suicidal",
            "uninitialized-state",
            "uninitialized-storage",
            "arbitrary-send-eth",
            "incorrect-shift",
            "weak-prng",
            "divide-before-multiply",
            "shadowing-state",
            "timestamp",
            "tx-origin",
            "unchecked-lowlevel",
            "unchecked-send",
            "uninitialized-local",
            "unused-return"
        ]

    @property
    def supported_standards(self) -> List[str]:
        return ["ERC20", "ERC721", "ERC1155", "Generic"]

    def detect(self, context: AnalysisContext) -> List[VulnerabilityFinding]:
        """
        Run Slither analysis on the contract bytecode
        
        This implementation uses Slither's bytecode analysis capabilities
        since we're working with runtime bytecode rather than source code.
        """
        findings = []
        
        try:
            logger.info(f"Starting Slither analysis for contract {context.contract_address}")
            
            # Validate bytecode
            if not context.bytecode or context.bytecode == "0x":
                logger.warning(f"Empty bytecode for contract {context.contract_address}")
                return findings
            
            # Create temporary file for analysis
            temp_file = self._create_temp_bytecode_file(context.bytecode)
            if not temp_file:
                logger.error("Failed to create temporary bytecode file")
                return findings
            
            try:
                # Run Slither on bytecode
                slither_output = self._run_slither_on_bytecode(temp_file, context)
                
                if slither_output:
                    findings = self._parse_slither_output(slither_output)
                    logger.info(f"Slither found {len(findings)} potential issues")
                else:
                    logger.warning("Slither analysis returned no output")
                    
            finally:
                # Cleanup temporary file
                if os.path.exists(temp_file):
                    os.unlink(temp_file)
                    
        except Exception as e:
            logger.error(f"Slither analysis failed for {context.contract_address}: {e}")
            # Don't re-raise - return empty findings to allow pipeline to continue
            
        return findings

    def _run_slither(self, contract_path: str, **kwargs) -> Optional[Dict[str, Any]]:
        """
        Run Slither on a contract file

        Args:
            contract_path: Path to contract file
            **kwargs: Additional Slither arguments

        Returns:
            Slither JSON output or None if failed
        """
        try:
            # Build Slither command
            cmd = [
                self.slither_path,
                contract_path,
                "--json", "-",  # Output JSON to stdout
                "--json-types", "detectors"
            ]

            # Add additional arguments
            if kwargs.get('solc_version'):
                cmd.extend(["--solc", kwargs['solc_version']])

            # Run Slither
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=kwargs.get('timeout', 120)
            )

            if result.returncode == 0:
                return json.loads(result.stdout)
            else:
                logger.error(f"Slither failed: {result.stderr}")
                return None

        except subprocess.TimeoutExpired:
            logger.error("Slither analysis timed out")
            return None
        except Exception as e:
            logger.error(f"Error running Slither: {e}")
            return None

    def _parse_slither_output(self, slither_output: Dict[str, Any]) -> List[VulnerabilityFinding]:
        """
        Parse Slither JSON output and convert to VulnerabilityFinding objects

        Args:
            slither_output: Slither JSON output

        Returns:
            List of vulnerability findings
        """
        findings = []

        # Parse detectors results
        if 'detectors' in slither_output:
            for detector_result in slither_output['detectors']:
                finding = self._convert_slither_finding(detector_result)
                if finding:
                    findings.append(finding)

        return findings

    def _convert_slither_finding(self, slither_finding: Dict[str, Any]) -> Optional[VulnerabilityFinding]:
        """
        Convert a Slither finding to our VulnerabilityFinding format

        Args:
            slither_finding: Single finding from Slither

        Returns:
            VulnerabilityFinding or None
        """
        try:
            # Map Slither fields to our format
            severity = self.severity_mapping.get(
                slither_finding.get('impact', 'Informational'),
                Severity.INFO
            )

            confidence = self.confidence_mapping.get(
                slither_finding.get('confidence', 'Medium'),
                Confidence.MEDIUM
            )

            # Extract location information
            elements = slither_finding.get('elements', [])
            location = None
            if elements:
                first_element = elements[0]
                location = Location(
                    function=first_element.get('name', 'unknown'),
                    line_number=first_element.get('source_mapping', {}).get('lines', [None])[0]
                )

            # Create evidence
            evidence = Evidence(
                code_snippet=slither_finding.get('description', ''),
                affected_variables=self._extract_variables(elements)
            )

            # Create finding
            return VulnerabilityFinding(
                vulnerability_type=slither_finding.get('check', 'unknown'),
                title=slither_finding.get('check', 'Unknown Issue'),
                description=slither_finding.get('description', 'No description available'),
                severity=severity,
                confidence=confidence,
                location=location,
                evidence=evidence,
                remediation=Remediation(
                    recommendation=slither_finding.get('recommendation', 'Review and fix the issue'),
                    references=[slither_finding.get('reference', '')]
                )
            )

        except Exception as e:
            logger.error(f"Error converting Slither finding: {e}")
            return None

    def _extract_variables(self, elements: List[Dict[str, Any]]) -> List[str]:
        """Extract affected variables from Slither elements"""
        variables = []
        for element in elements:
            if element.get('type') in ['variable', 'state_variable']:
                variables.append(element.get('name', 'unknown'))
        return variables

    def _create_temp_bytecode_file(self, bytecode: str) -> Optional[str]:
        """
        Create a temporary file containing the bytecode for Slither analysis
        """
        try:
            # Create temporary file
            fd, temp_path = tempfile.mkstemp(suffix='.bytecode', prefix='slither_')
            
            # Clean bytecode (remove 0x prefix if present)
            clean_bytecode = bytecode[2:] if bytecode.startswith("0x") else bytecode
            
            # Write bytecode to file
            with os.fdopen(fd, 'w') as f:
                f.write(clean_bytecode)
            
            return temp_path
            
        except Exception as e:
            logger.error(f"Failed to create temporary bytecode file: {e}")
            return None
    
    def _run_slither_on_bytecode(self, bytecode_file: str, context: AnalysisContext) -> Optional[Dict[str, Any]]:
        """
        Run Slither analysis on bytecode file
        """
        try:
            # Build Slither command for bytecode analysis
            cmd = [
                self.slither_path,
                bytecode_file,
                "--json", "-",  # Output JSON to stdout
                "--json-types", "detectors",
                "--bytecode-only",  # Analyze bytecode directly
                "--disable-solc-warnings"
            ]
            
            # Run Slither with timeout
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=120,
                cwd=os.path.dirname(bytecode_file)
            )
            
            if result.returncode == 0 and result.stdout:
                try:
                    return json.loads(result.stdout)
                except json.JSONDecodeError as e:
                    logger.error(f"Failed to parse Slither JSON output: {e}")
                    return None
            else:
                # Slither might still produce useful output even with non-zero return code
                if result.stdout:
                    try:
                        return json.loads(result.stdout)
                    except json.JSONDecodeError:
                        pass
                        
                logger.warning(f"Slither analysis issues: {result.stderr}")
                return None
                
        except subprocess.TimeoutExpired:
            logger.error("Slither analysis timed out")
            return None
        except FileNotFoundError:
            logger.error("Slither not found in PATH. Please install: pip install slither-analyzer")
            return None
        except Exception as e:
            logger.error(f"Error running Slither: {e}")
            return None
