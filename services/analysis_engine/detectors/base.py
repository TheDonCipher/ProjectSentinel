"""
Base classes and interfaces for vulnerability detectors
Provides abstract base classes and data structures for all detector implementations
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Set, Tuple
from enum import Enum
from datetime import datetime
import hashlib
import json


class DetectorType(Enum):
    """Types of vulnerability detectors"""
    STATIC = "static"          # Static analysis (SAST)
    DYNAMIC = "dynamic"        # Dynamic analysis (DAST)
    PATTERN = "pattern"        # Pattern matching
    HYBRID = "hybrid"          # Combined approach
    HEURISTIC = "heuristic"    # Heuristic-based
    ML = "machine_learning"    # Machine learning based


class Severity(Enum):
    """Vulnerability severity levels following CVSS-like scoring"""
    CRITICAL = "critical"  # Score 9.0-10.0
    HIGH = "high"         # Score 7.0-8.9
    MEDIUM = "medium"     # Score 4.0-6.9
    LOW = "low"           # Score 1.0-3.9
    INFO = "info"         # Score 0.0-0.9

    @classmethod
    def from_score(cls, score: float) -> 'Severity':
        """Get severity from numeric score"""
        if score >= 9.0:
            return cls.CRITICAL
        elif score >= 7.0:
            return cls.HIGH
        elif score >= 4.0:
            return cls.MEDIUM
        elif score >= 1.0:
            return cls.LOW
        else:
            return cls.INFO

    def to_score(self) -> float:
        """Convert severity to base score"""
        scores = {
            self.CRITICAL: 9.5,
            self.HIGH: 7.5,
            self.MEDIUM: 5.5,
            self.LOW: 2.5,
            self.INFO: 0.5
        }
        return scores.get(self, 0.0)


class Confidence(Enum):
    """Detection confidence levels"""
    CONFIRMED = "confirmed"    # 100% certain
    HIGH = "high"              # 80-99% confident
    MEDIUM = "medium"          # 60-79% confident
    LOW = "low"                # 40-59% confident
    UNCERTAIN = "uncertain"    # <40% confident

    @classmethod
    def from_percentage(cls, percentage: float) -> 'Confidence':
        """Get confidence level from percentage"""
        if percentage >= 100:
            return cls.CONFIRMED
        elif percentage >= 80:
            return cls.HIGH
        elif percentage >= 60:
            return cls.MEDIUM
        elif percentage >= 40:
            return cls.LOW
        else:
            return cls.UNCERTAIN


@dataclass
class Location:
    """Represents a location in the smart contract code"""
    function: Optional[str] = None
    line_number: Optional[int] = None
    column_number: Optional[int] = None
    instruction_offset: Optional[int] = None
    source_map: Optional[str] = None
    bytecode_offset: Optional[int] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation"""
        return {k: v for k, v in self.__dict__.items() if v is not None}


@dataclass
class Evidence:
    """Evidence supporting a vulnerability finding"""
    code_snippet: Optional[str] = None
    bytecode_snippet: Optional[str] = None
    execution_trace: Optional[List[str]] = None
    call_stack: Optional[List[str]] = None
    affected_variables: Optional[List[str]] = None
    control_flow_path: Optional[List[str]] = None
    proof_of_concept: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation"""
        return {k: v for k, v in self.__dict__.items() if v is not None}


@dataclass
class Remediation:
    """Remediation advice for a vulnerability"""
    recommendation: str
    code_example: Optional[str] = None
    references: List[str] = field(default_factory=list)
    tools: List[str] = field(default_factory=list)
    estimated_effort: Optional[str] = None  # "low", "medium", "high"

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation"""
        return {
            "recommendation": self.recommendation,
            "code_example": self.code_example,
            "references": self.references,
            "tools": self.tools,
            "estimated_effort": self.estimated_effort
        }


@dataclass
class VulnerabilityFinding:
    """
    Represents a single vulnerability finding
    Core data structure for all detector outputs
    """
    # Basic identification
    vulnerability_type: str
    title: str
    description: str
    severity: Severity
    confidence: Confidence

    # Classification
    swc_id: Optional[str] = None  # Smart Contract Weakness ID
    cwe_id: Optional[str] = None  # Common Weakness Enumeration
    detector_id: str = ""
    detector_type: DetectorType = DetectorType.STATIC

    # Location and evidence
    location: Optional[Location] = None
    evidence: Optional[Evidence] = None

    # Remediation
    remediation: Optional[Remediation] = None

    # Additional metadata
    false_positive_likelihood: float = 0.0
    exploitability_score: float = 0.0
    impact_score: float = 0.0
    tags: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        """Post-initialization processing"""
        # Generate unique ID for the finding
        self.id = self._generate_id()

    def _generate_id(self) -> str:
        """Generate unique ID for the finding"""
        data = f"{self.vulnerability_type}:{self.title}:{self.location}:{self.evidence}"
        return hashlib.sha256(data.encode()).hexdigest()[:16]

    def to_dict(self) -> Dict[str, Any]:
        """Convert finding to dictionary for JSON serialization"""
        return {
            "id": self.id,
            "vulnerability_type": self.vulnerability_type,
            "title": self.title,
            "description": self.description,
            "severity": self.severity.value,
            "confidence": self.confidence.value,
            "swc_id": self.swc_id,
            "cwe_id": self.cwe_id,
            "detector_id": self.detector_id,
            "detector_type": self.detector_type.value,
            "location": self.location.to_dict() if self.location else None,
            "evidence": self.evidence.to_dict() if self.evidence else None,
            "remediation": self.remediation.to_dict() if self.remediation else None,
            "false_positive_likelihood": self.false_positive_likelihood,
            "exploitability_score": self.exploitability_score,
            "impact_score": self.impact_score,
            "tags": self.tags,
            "metadata": self.metadata
        }

    def calculate_risk_score(self) -> float:
        """Calculate overall risk score for the vulnerability"""
        base_score = self.severity.to_score()
        confidence_multiplier = {
            Confidence.CONFIRMED: 1.0,
            Confidence.HIGH: 0.9,
            Confidence.MEDIUM: 0.7,
            Confidence.LOW: 0.5,
            Confidence.UNCERTAIN: 0.3
        }.get(self.confidence, 0.5)

        # Factor in exploitability and impact
        risk_score = base_score * confidence_multiplier
        risk_score *= (1 + self.exploitability_score / 10)
        risk_score *= (1 + self.impact_score / 10)

        # Adjust for false positive likelihood
        risk_score *= (1 - self.false_positive_likelihood)

        return min(10.0, max(0.0, risk_score))


@dataclass
class AnalysisContext:
    """Context information for analysis execution"""
    contract_address: str
    chain_id: int
    bytecode: str
    creation_code: Optional[str] = None
    source_code: Optional[str] = None
    compiler_version: Optional[str] = None
    optimization_enabled: Optional[bool] = None
    contract_name: Optional[str] = None
    contract_value: float = 0.0
    transaction_count: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)


class BaseDetector(ABC):
    """
    Abstract base class for all vulnerability detectors
    All detector implementations must inherit from this class
    """

    def __init__(self):
        self.name = self.__class__.__name__
        self.version = "1.0.0"
        self.enabled = True
        self.findings: List[VulnerabilityFinding] = []
        self.execution_time: float = 0.0
        self.errors: List[str] = []

    @property
    @abstractmethod
    def detector_type(self) -> DetectorType:
        """Return the type of detector"""
        pass

    @property
    @abstractmethod
    def vulnerability_types(self) -> List[str]:
        """Return list of vulnerability types this detector can find"""
        pass

    @property
    @abstractmethod
    def supported_standards(self) -> List[str]:
        """Return list of standards supported (e.g., 'ERC20', 'ERC721')"""
        pass

    @abstractmethod
    def detect(self, context: AnalysisContext) -> List[VulnerabilityFinding]:
        """
        Main detection method - must be implemented by all detectors

        Args:
            context: Analysis context with contract information

        Returns:
            List of vulnerability findings
        """
        pass

    def pre_process(self, context: AnalysisContext) -> bool:
        """
        Pre-processing hook - can be overridden

        Returns:
            True if pre-processing successful, False to skip detection
        """
        return True

    def post_process(self, findings: List[VulnerabilityFinding]) -> List[VulnerabilityFinding]:
        """
        Post-processing hook for filtering/modifying findings

        Args:
            findings: Raw findings from detection

        Returns:
            Processed findings
        """
        return findings

    def analyze(self, context: AnalysisContext) -> List[VulnerabilityFinding]:
        """
        Full analysis pipeline with pre/post processing

        Args:
            context: Analysis context

        Returns:
            Final list of findings
        """
        import time

        # Clear previous results
        self.findings = []
        self.errors = []

        # Pre-process
        if not self.pre_process(context):
            return []

        # Run detection with timing
        start_time = time.time()
        try:
            raw_findings = self.detect(context)
        except Exception as e:
            self.errors.append(f"Detection error: {str(e)}")
            raw_findings = []
        finally:
            self.execution_time = time.time() - start_time

        # Post-process findings
        self.findings = self.post_process(raw_findings)

        # Add detector metadata to findings
        for finding in self.findings:
            finding.detector_id = self.name
            finding.detector_type = self.detector_type
            finding.metadata["detector_version"] = self.version
            finding.metadata["execution_time"] = self.execution_time

        return self.findings

    def is_applicable(self, context: AnalysisContext) -> bool:
        """
        Check if detector is applicable to the given context
        Can be overridden for specific conditions
        """
        # Check if contract has bytecode
        if not context.bytecode or len(context.bytecode) < 4:
            return False

        # Check contract size constraints
        bytecode_size = len(context.bytecode) // 2  # Hex string to bytes
        if bytecode_size < 10 or bytecode_size > 50000:
            return False

        return self.enabled

    def get_statistics(self) -> Dict[str, Any]:
        """Get detector execution statistics"""
        return {
            "name": self.name,
            "version": self.version,
            "type": self.detector_type.value,
            "enabled": self.enabled,
            "findings_count": len(self.findings),
            "execution_time": self.execution_time,
            "errors": self.errors,
            "severity_breakdown": self._get_severity_breakdown()
        }

    def _get_severity_breakdown(self) -> Dict[str, int]:
        """Get breakdown of findings by severity"""
        breakdown = {s.value: 0 for s in Severity}
        for finding in self.findings:
            breakdown[finding.severity.value] += 1
        return breakdown


class CompositeDetector(BaseDetector):
    """
    Composite detector that combines multiple sub-detectors
    Useful for creating detector suites or multi-stage analysis
    """

    def __init__(self, detectors: Optional[List[BaseDetector]] = None):
        super().__init__()
        self.detectors = detectors or []

    @property
    def detector_type(self) -> DetectorType:
        return DetectorType.HYBRID

    @property
    def vulnerability_types(self) -> List[str]:
        """Aggregate vulnerability types from all sub-detectors"""
        types = set()
        for detector in self.detectors:
            types.update(detector.vulnerability_types)
        return list(types)

    @property
    def supported_standards(self) -> List[str]:
        """Aggregate supported standards from all sub-detectors"""
        standards = set()
        for detector in self.detectors:
            standards.update(detector.supported_standards)
        return list(standards)

    def add_detector(self, detector: BaseDetector):
        """Add a sub-detector to the composite"""
        self.detectors.append(detector)

    def remove_detector(self, detector: BaseDetector):
        """Remove a sub-detector from the composite"""
        if detector in self.detectors:
            self.detectors.remove(detector)

    def detect(self, context: AnalysisContext) -> List[VulnerabilityFinding]:
        """Run all sub-detectors and aggregate findings"""
        all_findings = []

        for detector in self.detectors:
            if detector.is_applicable(context):
                findings = detector.analyze(context)
                all_findings.extend(findings)

        return all_findings

    def get_detector_by_name(self, name: str) -> Optional[BaseDetector]:
        """Get a specific sub-detector by name"""
        for detector in self.detectors:
            if detector.name == name:
                return detector
        return None

    def enable_detector(self, name: str):
        """Enable a specific sub-detector"""
        detector = self.get_detector_by_name(name)
        if detector:
            detector.enabled = True

    def disable_detector(self, name: str):
        """Disable a specific sub-detector"""
        detector = self.get_detector_by_name(name)
        if detector:
            detector.enabled = False


# SWC Registry mapping
SWC_REGISTRY = {
    "SWC-100": "Function Default Visibility",
    "SWC-101": "Integer Overflow and Underflow",
    "SWC-102": "Outdated Compiler Version",
    "SWC-103": "Floating Pragma",
    "SWC-104": "Unchecked Call Return Value",
    "SWC-105": "Unprotected Ether Withdrawal",
    "SWC-106": "Unprotected SELFDESTRUCT Instruction",
    "SWC-107": "Reentrancy",
    "SWC-108": "State Variable Default Visibility",
    "SWC-109": "Uninitialized Storage Pointer",
    "SWC-110": "Assert Violation",
    "SWC-111": "Use of Deprecated Solidity Functions",
    "SWC-112": "Delegatecall to Untrusted Callee",
    "SWC-113": "DoS with Failed Call",
    "SWC-114": "Transaction Order Dependence",
    "SWC-115": "Authorization through tx.origin",
    "SWC-116": "Block values as a proxy for time",
    "SWC-117": "Signature Malleability",
    "SWC-118": "Incorrect Constructor Name",
    "SWC-119": "Shadowing State Variables",
    "SWC-120": "Weak Sources of Randomness from Chain Attributes",
    "SWC-121": "Missing Protection against Signature Replay Attacks",
    "SWC-122": "Lack of Proper Signature Verification",
    "SWC-123": "Requirement Violation",
    "SWC-124": "Write to Arbitrary Storage Location",
    "SWC-125": "Incorrect Inheritance Order",
    "SWC-126": "Insufficient Gas Griefing",
    "SWC-127": "Arbitrary Jump with Function Type Variable",
    "SWC-128": "DoS With Block Gas Limit",
    "SWC-129": "Typographical Error",
    "SWC-130": "Right-To-Left-Override control character (U+202E)",
    "SWC-131": "Presence of unused variables",
    "SWC-132": "Unexpected Ether balance",
    "SWC-133": "Hash Collisions With Multiple Variable Length Arguments",
    "SWC-134": "Message call with hardcoded gas amount",
    "SWC-135": "Code With No Effects",
    "SWC-136": "Unencrypted Private Data On-Chain"
}
