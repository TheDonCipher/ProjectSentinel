"""
Unchecked External Calls Vulnerability Detector
Detects unchecked return values from external calls including:
- Unchecked call return values (SWC-104)
- Unchecked send return values
- Unchecked delegatecall return values
"""

import re
from typing import List, Dict, Any, Optional, Set, Tuple
from dataclasses import dataclass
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


@dataclass
class ExternalCall:
    """Represents an external call in the bytecode"""
    opcode: str
    position: int
    has_value_check: bool = False
    has_success_check: bool = False
    call_type: str = "unknown"  # call, send, delegatecall, staticcall
    is_low_level: bool = True


class UncheckedCallsDetector(BaseDetector):
    """
    Detector for unchecked external call vulnerabilities

    Detects:
    1. Unchecked return values from low-level calls
    2. Unchecked send operations
    3. Unchecked delegatecall operations
    4. Missing require/assert after external calls
    """

    def __init__(self):
        super().__init__()
        self.name = "UncheckedCallsDetector"
        self.version = "1.1.0"

        # Track external calls
        self.external_calls: List[ExternalCall] = []

        # Opcodes for external calls
        self.call_opcodes = {
            'CALL': 'call',
            'DELEGATECALL': 'delegatecall',
            'STATICCALL': 'staticcall',
            'CALLCODE': 'callcode'
        }

    @property
    def detector_type(self) -> DetectorType:
        return DetectorType.STATIC

    @property
    def vulnerability_types(self) -> List[str]:
        return [
            "unchecked-call",
            "unchecked-send",
            "unchecked-delegatecall",
            "unchecked-lowlevel",
            "missing-return-check"
        ]

    @property
    def supported_standards(self) -> List[str]:
        return ["ERC20", "ERC721", "ERC1155", "Generic"]

    def detect(self, context: AnalysisContext) -> List[VulnerabilityFinding]:
        """
        Main detection logic for unchecked call vulnerabilities

        Args:
            context: Analysis context with contract information

        Returns:
            List of unchecked call vulnerability findings
        """
        findings = []

        # Parse bytecode
        bytecode = context.bytecode
        if not bytecode or len(bytecode) < 10:
            return findings

        # Remove 0x prefix if present
        if bytecode.startswith('0x'):
            bytecode = bytecode[2:]

        try:
            # Analyze bytecode for unchecked calls
            findings.extend(self._analyze_call_patterns(bytecode, context))

            # Check for specific patterns
            findings.extend(self._check_send_pattern(bytecode, context))
            findings.extend(self._check_delegatecall_pattern(bytecode, context))
            findings.extend(self._check_transfer_pattern(bytecode, context))

        except Exception as e:
            logger.error(f"Error in unchecked calls detection: {e}")
            self.errors.append(str(e))

        return findings

    def _analyze_call_patterns(self, bytecode: str, context: AnalysisContext) -> List[VulnerabilityFinding]:
        """Analyze bytecode for unchecked call patterns"""
        findings = []

        # Disassemble bytecode
        opcodes = self._disassemble_bytecode(bytecode)

        # Look for external calls
        for i, opcode in enumerate(opcodes):
            if opcode in self.call_opcodes:
                call = ExternalCall(
                    opcode=opcode,
                    position=i,
                    call_type=self.call_opcodes[opcode],
                    has_success_check=self._has_success_check(opcodes, i)
                )

                self.external_calls.append(call)

                # Check if call return value is checked
                if not call.has_success_check:
                    finding = self._create_finding_for_unchecked_call(call, context)
                    findings.append(finding)

        return findings

    def _check_send_pattern(self, bytecode: str, context: AnalysisContext) -> List[VulnerabilityFinding]:
        """Check for unchecked send operations"""
        findings = []

        opcodes = self._disassemble_bytecode(bytecode)

        # Look for send pattern (simplified)
        for i, opcode in enumerate(opcodes):
            if opcode == 'CALL' and self._is_likely_send(opcodes, i):
                if not self._has_success_check(opcodes, i):
                    finding = VulnerabilityFinding(
                        vulnerability_type="unchecked-send",
                        title="Unchecked Send Operation",
                        description="The return value of a send() operation is not checked, which could lead to failed transfers being ignored",
                        severity=Severity.MEDIUM,
                        confidence=Confidence.HIGH,
                        swc_id="SWC-104",
                        cwe_id="CWE-252",
                        location=Location(
                            instruction_offset=i,
                            bytecode_offset=i * 2
                        ),
                        evidence=Evidence(
                            bytecode_snippet=self._get_bytecode_snippet(bytecode, i),
                            control_flow_path=[f"SEND at {i}", "No success check"]
                        ),
                        remediation=self._get_send_remediation(),
                        exploitability_score=6.0,
                        impact_score=5.0
                    )
                    findings.append(finding)

        return findings

    def _check_delegatecall_pattern(self, bytecode: str, context: AnalysisContext) -> List[VulnerabilityFinding]:
        """Check for unchecked delegatecall operations"""
        findings = []

        opcodes = self._disassemble_bytecode(bytecode)

        for i, opcode in enumerate(opcodes):
            if opcode == 'DELEGATECALL':
                if not self._has_success_check(opcodes, i):
                    finding = VulnerabilityFinding(
                        vulnerability_type="unchecked-delegatecall",
                        title="Unchecked Delegatecall",
                        description="The return value of delegatecall is not checked, which could lead to silent failures",
                        severity=Severity.HIGH,
                        confidence=Confidence.HIGH,
                        swc_id="SWC-104",
                        cwe_id="CWE-252",
                        location=Location(
                            instruction_offset=i,
                            bytecode_offset=i * 2
                        ),
                        evidence=Evidence(
                            bytecode_snippet=self._get_bytecode_snippet(bytecode, i),
                            control_flow_path=[f"DELEGATECALL at {i}"]
                        ),
                        remediation=self._get_delegatecall_remediation(),
                        exploitability_score=7.5,
                        impact_score=8.0
                    )
                    findings.append(finding)

        return findings

    def _check_transfer_pattern(self, bytecode: str, context: AnalysisContext) -> List[VulnerabilityFinding]:
        """Check for problematic transfer patterns"""
        findings = []

        # This would check for patterns where transfer might fail silently
        # Simplified implementation

        return findings

    def _has_success_check(self, opcodes: List[str], call_position: int) -> bool:
        """Check if a call's return value is checked"""
        # Look for patterns that indicate the return value is checked
        check_range = 10
        end_pos = min(len(opcodes), call_position + check_range)

        # Common patterns for checking return values
        check_patterns = [
            ['ISZERO', 'JUMPI'],     # if (!success) revert
            ['EQ', 'JUMPI'],          # if (success == true)
            ['PUSH1', 'EQ', 'JUMPI'], # require(success == true)
            ['REVERT'],               # Immediate revert
            ['INVALID']               # Invalid opcode
        ]

        # Check if return value is stored and checked
        for i in range(call_position + 1, end_pos):
            # Check for DUP operations that might indicate using return value
            if opcodes[i] in ['DUP1', 'DUP2']:
                # Look for subsequent check
                for pattern in check_patterns:
                    pattern_found = True
                    for j, op in enumerate(pattern):
                        if i + j + 1 >= len(opcodes) or opcodes[i + j + 1] != op:
                            pattern_found = False
                            break
                    if pattern_found:
                        return True

        return False

    def _is_likely_send(self, opcodes: List[str], position: int) -> bool:
        """Check if a CALL is likely a send() operation"""
        # Simplified heuristic - check for gas limit pattern
        if position > 2:
            # send() typically uses 2300 gas
            return 'PUSH' in opcodes[position - 2]
        return False

    def _create_finding_for_unchecked_call(self, call: ExternalCall, context: AnalysisContext) -> VulnerabilityFinding:
        """Create a vulnerability finding for an unchecked call"""
        severity = Severity.HIGH if call.call_type == "delegatecall" else Severity.MEDIUM

        return VulnerabilityFinding(
            vulnerability_type="unchecked-call",
            title=f"Unchecked {call.call_type.title()} Return Value",
            description=f"The return value of {call.call_type}() is not checked. Failed calls may go unnoticed, leading to unexpected behavior.",
            severity=severity,
            confidence=Confidence.HIGH,
            swc_id="SWC-104",
            cwe_id="CWE-252",
            location=Location(
                instruction_offset=call.position,
                bytecode_offset=call.position * 2
            ),
            evidence=Evidence(
                affected_variables=["success", "returndata"],
                control_flow_path=[f"{call.opcode} at {call.position}", "Missing success check"]
            ),
            remediation=self._get_general_remediation(),
            exploitability_score=6.5,
            impact_score=7.0 if call.call_type == "delegatecall" else 5.0,
            false_positive_likelihood=0.1
        )

    def _get_general_remediation(self) -> Remediation:
        """Get general remediation advice for unchecked calls"""
        return Remediation(
            recommendation="Always check the return value of external calls and handle failures appropriately",
            code_example="""
// Always check return values
(bool success, bytes memory data) = target.call{value: amount}("");
require(success, "External call failed");

// Or use a safer pattern
function safeTransfer(address to, uint256 amount) internal {
    (bool success, ) = to.call{value: amount}("");
    if (!success) {
        revert TransferFailed(to, amount);
    }
}

// For token transfers, check both success and return data
(bool success, bytes memory data) = token.call(
    abi.encodeWithSelector(IERC20.transfer.selector, to, amount)
);
require(success && (data.length == 0 || abi.decode(data, (bool))),
        "Token transfer failed");
""",
            references=[
                "https://consensys.github.io/smart-contract-best-practices/development-recommendations/general/external-calls/",
                "https://swcregistry.io/docs/SWC-104"
            ],
            tools=["Slither", "Mythril"],
            estimated_effort="low"
        )

    def _get_send_remediation(self) -> Remediation:
        """Get remediation for unchecked send"""
        return Remediation(
            recommendation="Check send() return value or use transfer() for automatic revert on failure",
            code_example="""
// Bad: Unchecked send
msg.sender.send(amount);

// Good: Check return value
bool sent = msg.sender.send(amount);
require(sent, "Failed to send Ether");

// Better: Use transfer (reverts on failure)
msg.sender.transfer(amount);

// Best: Use call with proper checks (post-Istanbul)
(bool success, ) = msg.sender.call{value: amount}("");
require(success, "Transfer failed");
""",
            references=[
                "https://consensys.github.io/smart-contract-best-practices/development-recommendations/general/external-calls/#use-call-over-transfer-and-send"
            ]
        )

    def _get_delegatecall_remediation(self) -> Remediation:
        """Get remediation for unchecked delegatecall"""
        return Remediation(
            recommendation="Always check delegatecall return values and validate the target contract",
            code_example="""
// Always check delegatecall success
(bool success, bytes memory data) = target.delegatecall(payload);
require(success, "Delegatecall failed");

// Better: Wrap in a safe function
function safeDelegateCall(address target, bytes memory data) internal returns (bytes memory) {
    (bool success, bytes memory returndata) = target.delegatecall(data);

    if (!success) {
        // Bubble up the revert reason
        if (returndata.length > 0) {
            assembly {
                revert(add(32, returndata), mload(returndata))
            }
        }
        revert("Delegatecall failed without reason");
    }

    return returndata;
}
""",
            references=[
                "https://docs.openzeppelin.com/contracts/4.x/api/utils#Address-functionDelegateCall-address-bytes-"
            ]
        )

    def _disassemble_bytecode(self, bytecode: str) -> List[str]:
        """Simple bytecode disassembly (placeholder for real implementation)"""
        opcodes = []

        # Map of common opcodes
        opcode_map = {
            'f1': 'CALL', 'f2': 'CALLCODE', 'f4': 'DELEGATECALL',
            'fa': 'STATICCALL', '15': 'ISZERO', '14': 'EQ',
            '57': 'JUMPI', '56': 'JUMP', '80': 'DUP1', '81': 'DUP2',
            '60': 'PUSH1', '61': 'PUSH2', 'fd': 'REVERT', 'fe': 'INVALID',
            '55': 'SSTORE', '54': 'SLOAD'
        }

        i = 0
        while i < len(bytecode) - 1:
            opcode_hex = bytecode[i:i+2]
            if opcode_hex in opcode_map:
                opcodes.append(opcode_map[opcode_hex])
            i += 2

        return opcodes

    def _get_bytecode_snippet(self, bytecode: str, position: int) -> str:
        """Get a snippet of bytecode around a position"""
        start = max(0, position * 2 - 20)
        end = min(len(bytecode), position * 2 + 20)
        return bytecode[start:end]
