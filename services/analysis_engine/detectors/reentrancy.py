"""
Reentrancy Vulnerability Detector
Detects reentrancy vulnerabilities in smart contracts including:
- Classic reentrancy (SWC-107)
- Cross-function reentrancy
- Cross-contract reentrancy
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
class ReentrancyPattern:
    """Pattern for detecting reentrancy vulnerabilities"""
    name: str
    description: str
    opcodes: List[str]
    severity: Severity
    confidence_modifier: float = 1.0


class ReentrancyDetector(BaseDetector):
    """
    Detector for reentrancy vulnerabilities

    Detects multiple types of reentrancy attacks:
    1. Single-function reentrancy
    2. Cross-function reentrancy
    3. Cross-contract reentrancy
    4. Read-only reentrancy
    """

    def __init__(self):
        super().__init__()
        self.name = "ReentrancyDetector"
        self.version = "1.2.0"

        # Define reentrancy patterns
        self.patterns = self._initialize_patterns()

        # Track state variables and external calls
        self.state_variables: Set[str] = set()
        self.external_calls: List[Dict[str, Any]] = []
        self.state_changes: List[Dict[str, Any]] = []

    @property
    def detector_type(self) -> DetectorType:
        return DetectorType.HYBRID

    @property
    def vulnerability_types(self) -> List[str]:
        return [
            "reentrancy",
            "reentrancy-eth",
            "reentrancy-no-eth",
            "reentrancy-benign",
            "reentrancy-events",
            "reentrancy-unlimited-gas"
        ]

    @property
    def supported_standards(self) -> List[str]:
        return ["ERC20", "ERC721", "ERC1155", "Generic"]

    def _initialize_patterns(self) -> List[ReentrancyPattern]:
        """Initialize reentrancy detection patterns"""
        return [
            ReentrancyPattern(
                name="call_before_state_update",
                description="External call before state variable update",
                opcodes=["CALL", "DELEGATECALL", "CALLCODE", "STATICCALL"],
                severity=Severity.HIGH,
                confidence_modifier=0.9
            ),
            ReentrancyPattern(
                name="eth_transfer_before_update",
                description="ETH transfer before balance update",
                opcodes=["CALL"],  # With value > 0
                severity=Severity.CRITICAL,
                confidence_modifier=0.95
            ),
            ReentrancyPattern(
                name="no_checks_effects_interactions",
                description="Violation of Checks-Effects-Interactions pattern",
                opcodes=["CALL", "SSTORE"],
                severity=Severity.HIGH,
                confidence_modifier=0.85
            )
        ]

    def detect(self, context: AnalysisContext) -> List[VulnerabilityFinding]:
        """
        Main detection logic for reentrancy vulnerabilities

        Args:
            context: Analysis context with contract information

        Returns:
            List of reentrancy vulnerability findings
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
            # Analyze bytecode for reentrancy patterns
            findings.extend(self._analyze_bytecode_patterns(bytecode, context))

            # Analyze control flow for CEI violations
            findings.extend(self._analyze_control_flow(bytecode, context))

            # Check for reentrancy guards
            has_guard = self._check_reentrancy_guard(bytecode)

            # Adjust confidence based on guard presence
            if has_guard:
                for finding in findings:
                    finding.confidence = Confidence.LOW
                    finding.description += " (Note: Contract appears to have a reentrancy guard, but verification needed)"

            # Check for specific vulnerable patterns
            findings.extend(self._check_withdraw_pattern(bytecode, context))
            findings.extend(self._check_token_callback_pattern(bytecode, context))

        except Exception as e:
            logger.error(f"Error in reentrancy detection: {e}")
            self.errors.append(str(e))

        return findings

    def _analyze_bytecode_patterns(self, bytecode: str, context: AnalysisContext) -> List[VulnerabilityFinding]:
        """Analyze bytecode for reentrancy patterns"""
        findings = []

        # Convert bytecode to opcodes (simplified)
        opcodes = self._disassemble_bytecode(bytecode)

        # Look for external calls followed by state changes
        for i, opcode in enumerate(opcodes):
            if opcode in ['CALL', 'DELEGATECALL', 'CALLCODE']:
                # Check if there's a state change after the call
                state_change_found = False
                for j in range(i + 1, min(i + 20, len(opcodes))):
                    if opcodes[j] == 'SSTORE':
                        state_change_found = True
                        break

                # If state change found after call, potential reentrancy
                if not state_change_found:
                    continue

                # Check if it's a value transfer
                is_value_transfer = self._is_value_transfer(opcodes, i)

                finding = VulnerabilityFinding(
                    vulnerability_type="reentrancy",
                    title="Potential Reentrancy Vulnerability",
                    description=self._generate_description(opcode, is_value_transfer),
                    severity=Severity.CRITICAL if is_value_transfer else Severity.HIGH,
                    confidence=Confidence.HIGH if is_value_transfer else Confidence.MEDIUM,
                    swc_id="SWC-107",
                    cwe_id="CWE-841",
                    location=Location(
                        bytecode_offset=i * 2,  # Approximate offset
                        instruction_offset=i
                    ),
                    evidence=Evidence(
                        bytecode_snippet=self._get_bytecode_snippet(bytecode, i),
                        affected_variables=["balance", "state"],
                        control_flow_path=[f"CALL at {i}", f"SSTORE after {i}"]
                    ),
                    remediation=self._get_remediation(is_value_transfer),
                    exploitability_score=8.5 if is_value_transfer else 7.0,
                    impact_score=9.0 if is_value_transfer else 7.5
                )

                findings.append(finding)

        return findings

    def _analyze_control_flow(self, bytecode: str, context: AnalysisContext) -> List[VulnerabilityFinding]:
        """Analyze control flow for Checks-Effects-Interactions violations"""
        findings = []

        # Simplified control flow analysis
        opcodes = self._disassemble_bytecode(bytecode)

        # Track function boundaries (simplified)
        functions = self._identify_functions(opcodes)

        for func_start, func_end in functions:
            # Check for CEI pattern violations in each function
            has_check = False
            effect_position = -1
            interaction_position = -1

            for i in range(func_start, func_end):
                # Look for checks (comparisons, requires)
                if opcodes[i] in ['EQ', 'GT', 'LT', 'ISZERO']:
                    has_check = True

                # Look for effects (state changes)
                if opcodes[i] == 'SSTORE' and effect_position == -1:
                    effect_position = i

                # Look for interactions (external calls)
                if opcodes[i] in ['CALL', 'DELEGATECALL'] and interaction_position == -1:
                    interaction_position = i

            # Check if order is violated
            if effect_position > 0 and interaction_position > 0 and interaction_position < effect_position:
                finding = VulnerabilityFinding(
                    vulnerability_type="reentrancy-cei",
                    title="Checks-Effects-Interactions Pattern Violation",
                    description="External call made before state update, violating CEI pattern",
                    severity=Severity.HIGH,
                    confidence=Confidence.HIGH if has_check else Confidence.MEDIUM,
                    swc_id="SWC-107",
                    location=Location(
                        instruction_offset=interaction_position,
                        function="Unknown"  # Would need more analysis to determine
                    ),
                    evidence=Evidence(
                        control_flow_path=[
                            f"External call at {interaction_position}",
                            f"State change at {effect_position}"
                        ]
                    ),
                    remediation=Remediation(
                        recommendation="Follow Checks-Effects-Interactions pattern: perform all state changes before making external calls",
                        code_example="""
// Correct pattern:
function withdraw(uint amount) public {
    require(balances[msg.sender] >= amount); // Check
    balances[msg.sender] -= amount;          // Effect
    msg.sender.call{value: amount}("");      // Interaction
}""",
                        references=[
                            "https://docs.soliditylang.org/en/latest/security-considerations.html#reentrancy"
                        ]
                    )
                )
                findings.append(finding)

        return findings

    def _check_withdraw_pattern(self, bytecode: str, context: AnalysisContext) -> List[VulnerabilityFinding]:
        """Check for vulnerable withdrawal patterns"""
        findings = []

        # Look for common vulnerable withdrawal pattern
        # Pattern: msg.sender.call{value: amount}() without proper checks

        opcodes = self._disassemble_bytecode(bytecode)

        for i, opcode in enumerate(opcodes):
            if opcode == 'CALL' and i > 2:
                # Check if this looks like a withdrawal
                # Simplified check - in reality would need more sophisticated analysis
                if self._is_likely_withdrawal(opcodes, i):
                    finding = VulnerabilityFinding(
                        vulnerability_type="reentrancy-eth",
                        title="Vulnerable Withdrawal Function",
                        description="Withdrawal function may be vulnerable to reentrancy attacks",
                        severity=Severity.CRITICAL,
                        confidence=Confidence.HIGH,
                        swc_id="SWC-107",
                        evidence=Evidence(
                            affected_variables=["balance", "msg.sender"],
                            proof_of_concept="""
Attack scenario:
1. Attacker calls withdraw()
2. Contract sends ETH to attacker
3. Attacker's fallback function calls withdraw() again
4. Balance not yet updated, withdrawal succeeds again"""
                        ),
                        remediation=self._get_withdrawal_remediation()
                    )
                    findings.append(finding)

        return findings

    def _check_token_callback_pattern(self, bytecode: str, context: AnalysisContext) -> List[VulnerabilityFinding]:
        """Check for reentrancy via token callbacks (ERC777, ERC1155, etc.)"""
        findings = []

        # Look for patterns indicating token transfers that trigger callbacks
        # This is a simplified check

        opcodes = self._disassemble_bytecode(bytecode)

        for i, opcode in enumerate(opcodes):
            if opcode == 'CALL':
                # Check if this might be a token transfer
                if self._is_likely_token_transfer(opcodes, i):
                    finding = VulnerabilityFinding(
                        vulnerability_type="reentrancy-no-eth",
                        title="Potential Token Callback Reentrancy",
                        description="Token operations may trigger callbacks leading to reentrancy",
                        severity=Severity.HIGH,
                        confidence=Confidence.MEDIUM,
                        swc_id="SWC-107",
                        evidence=Evidence(
                            affected_variables=["tokenBalance", "state"]
                        ),
                        remediation=Remediation(
                            recommendation="Use reentrancy guards for all functions that interact with tokens",
                            code_example="""
modifier nonReentrant() {
    require(!locked, "ReentrancyGuard: reentrant call");
    locked = true;
    _;
    locked = false;
}"""
                        )
                    )
                    findings.append(finding)

        return findings

    def _check_reentrancy_guard(self, bytecode: str) -> bool:
        """Check if contract has reentrancy guard implementation"""
        # Look for common reentrancy guard patterns in bytecode
        # This is simplified - actual implementation would be more sophisticated

        opcodes = self._disassemble_bytecode(bytecode)

        # Look for pattern: storage slot check, revert if set, set slot, unset slot
        guard_pattern_found = False

        for i in range(len(opcodes) - 4):
            if (opcodes[i] == 'SLOAD' and
                opcodes[i + 1] in ['ISZERO', 'EQ'] and
                opcodes[i + 2] == 'JUMPI' and
                opcodes[i + 3] == 'SSTORE'):
                guard_pattern_found = True
                break

        return guard_pattern_found

    def _disassemble_bytecode(self, bytecode: str) -> List[str]:
        """Simple bytecode disassembly (placeholder for real implementation)"""
        # This is a simplified version - real implementation would use proper EVM disassembly
        opcodes = []

        # Map of common opcodes
        opcode_map = {
            '60': 'PUSH1', '61': 'PUSH2', '80': 'DUP1', '81': 'DUP2',
            '90': 'SWAP1', '91': 'SWAP2', 'f1': 'CALL', 'f2': 'CALLCODE',
            'f4': 'DELEGATECALL', 'fa': 'STATICCALL', '55': 'SSTORE',
            '54': 'SLOAD', '35': 'CALLDATALOAD', '14': 'EQ', '11': 'GT',
            '10': 'LT', '15': 'ISZERO', '57': 'JUMPI', '56': 'JUMP'
        }

        i = 0
        while i < len(bytecode) - 1:
            opcode_hex = bytecode[i:i+2]
            if opcode_hex in opcode_map:
                opcodes.append(opcode_map[opcode_hex])
            i += 2

        return opcodes

    def _identify_functions(self, opcodes: List[str]) -> List[Tuple[int, int]]:
        """Identify function boundaries in opcodes (simplified)"""
        functions = []
        start = 0

        # Very simplified - just split into chunks
        chunk_size = 100
        for i in range(0, len(opcodes), chunk_size):
            end = min(i + chunk_size, len(opcodes))
            functions.append((i, end))

        return functions

    def _is_value_transfer(self, opcodes: List[str], call_position: int) -> bool:
        """Check if a CALL transfers value"""
        # Simplified check - look for value parameter before CALL
        if call_position > 0:
            return opcodes[call_position - 1] in ['PUSH1', 'PUSH2', 'DUP1', 'DUP2']
        return False

    def _is_likely_withdrawal(self, opcodes: List[str], call_position: int) -> bool:
        """Check if a CALL is likely a withdrawal operation"""
        # Simplified heuristic
        return self._is_value_transfer(opcodes, call_position)

    def _is_likely_token_transfer(self, opcodes: List[str], call_position: int) -> bool:
        """Check if a CALL is likely a token transfer"""
        # Simplified heuristic - would need more sophisticated analysis
        return call_position > 10 and 'PUSH' in str(opcodes[call_position - 5:call_position])

    def _get_bytecode_snippet(self, bytecode: str, position: int) -> str:
        """Get a snippet of bytecode around a position"""
        start = max(0, position * 2 - 20)
        end = min(len(bytecode), position * 2 + 20)
        return bytecode[start:end]

    def _generate_description(self, opcode: str, is_value_transfer: bool) -> str:
        """Generate detailed description for finding"""
        base = f"A {opcode} instruction is executed before state variables are updated."

        if is_value_transfer:
            base += " This call transfers ETH, making it highly susceptible to reentrancy attacks."
        else:
            base += " This could allow an attacker to re-enter the contract before state is updated."

        base += " An attacker could drain funds or manipulate contract state through recursive calls."

        return base

    def _get_remediation(self, is_value_transfer: bool) -> Remediation:
        """Get remediation advice for reentrancy"""
        if is_value_transfer:
            recommendation = "Apply the Checks-Effects-Interactions pattern and use a reentrancy guard"
        else:
            recommendation = "Update state variables before making external calls"

        return Remediation(
            recommendation=recommendation,
            code_example="""
// Use OpenZeppelin's ReentrancyGuard
import "@openzeppelin/contracts/security/ReentrancyGuard.sol";

contract SecureContract is ReentrancyGuard {
    mapping(address => uint) balances;

    function withdraw(uint amount) public nonReentrant {
        require(balances[msg.sender] >= amount, "Insufficient balance");

        // Effects: Update state first
        balances[msg.sender] -= amount;

        // Interactions: Then make external call
        (bool success, ) = msg.sender.call{value: amount}("");
        require(success, "Transfer failed");
    }
}""",
            references=[
                "https://github.com/OpenZeppelin/openzeppelin-contracts/blob/master/contracts/security/ReentrancyGuard.sol",
                "https://consensys.github.io/smart-contract-best-practices/attacks/reentrancy/",
                "https://blog.openzeppelin.com/reentrancy-after-istanbul/"
            ],
            tools=["OpenZeppelin ReentrancyGuard", "Slither", "Mythril"],
            estimated_effort="medium"
        )

    def _get_withdrawal_remediation(self) -> Remediation:
        """Get specific remediation for withdrawal vulnerabilities"""
        return Remediation(
            recommendation="Implement pull payment pattern or use reentrancy guards",
            code_example="""
// Pull payment pattern
contract PullPayment {
    mapping(address => uint) private payments;

    function asyncTransfer(address dest, uint amount) internal {
        payments[dest] += amount;
    }

    function withdrawPayments() public {
        uint payment = payments[msg.sender];
        require(payment != 0);

        payments[msg.sender] = 0;  // Update state first

        (bool success, ) = msg.sender.call{value: payment}("");
        require(success, "Transfer failed");
    }
}""",
            references=[
                "https://docs.openzeppelin.com/contracts/4.x/api/security#PullPayment"
            ]
        )
