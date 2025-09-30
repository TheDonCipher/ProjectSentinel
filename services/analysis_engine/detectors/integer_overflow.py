"""
Integer Overflow/Underflow Vulnerability Detector
Detects arithmetic vulnerabilities in smart contracts including:
- Integer overflow (SWC-101)
- Integer underflow
- Unsafe arithmetic operations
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
class ArithmeticOperation:
    """Represents an arithmetic operation in bytecode"""
    opcode: str
    position: int
    operand_size: int
    is_signed: bool
    has_check: bool = False
    in_safe_context: bool = False


class IntegerOverflowDetector(BaseDetector):
    """
    Detector for integer overflow and underflow vulnerabilities

    Detects:
    1. Unchecked arithmetic operations
    2. Missing SafeMath library usage (pre-0.8.0)
    3. Unsafe type conversions
    4. Multiplication before division patterns
    """

    def __init__(self):
        super().__init__()
        self.name = "IntegerOverflowDetector"
        self.version = "1.3.0"

        # Arithmetic opcodes
        self.arithmetic_opcodes = {
            'ADD': 'addition',
            'MUL': 'multiplication',
            'SUB': 'subtraction',
            'DIV': 'division',
            'SDIV': 'signed division',
            'MOD': 'modulo',
            'SMOD': 'signed modulo',
            'ADDMOD': 'modular addition',
            'MULMOD': 'modular multiplication',
            'EXP': 'exponentiation',
            'SIGNEXTEND': 'sign extension'
        }

        # Track SafeMath usage indicators
        self.safemath_patterns = [
            'SafeMath',
            'safeAdd',
            'safeSub',
            'safeMul',
            'safeDiv'
        ]

        self.operations: List[ArithmeticOperation] = []
        self.has_safemath = False
        self.solidity_version = None

    @property
    def detector_type(self) -> DetectorType:
        return DetectorType.HYBRID

    @property
    def vulnerability_types(self) -> List[str]:
        return [
            "integer-overflow",
            "integer-underflow",
            "unsafe-arithmetic",
            "unsafe-type-conversion",
            "multiplication-before-division"
        ]

    @property
    def supported_standards(self) -> List[str]:
        return ["ERC20", "ERC721", "ERC1155", "Generic"]

    def detect(self, context: AnalysisContext) -> List[VulnerabilityFinding]:
        """
        Main detection logic for integer overflow/underflow vulnerabilities

        Args:
            context: Analysis context with contract information

        Returns:
            List of integer overflow/underflow findings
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
            # Determine Solidity version if available
            self.solidity_version = self._detect_solidity_version(context)

            # Check for SafeMath usage
            self.has_safemath = self._check_safemath_usage(bytecode, context)

            # If Solidity >= 0.8.0, built-in overflow checks are present
            if self._has_builtin_checks():
                logger.info("Solidity >= 0.8.0 detected, built-in overflow protection present")
                # Still check for unsafe patterns
                findings.extend(self._check_unsafe_patterns(bytecode, context))
            else:
                # Analyze arithmetic operations
                findings.extend(self._analyze_arithmetic_operations(bytecode, context))

                # Check for specific vulnerable patterns
                findings.extend(self._check_multiplication_before_division(bytecode, context))
                findings.extend(self._check_unsafe_type_conversions(bytecode, context))

                # Check for unchecked loops
                findings.extend(self._check_loop_overflow(bytecode, context))

        except Exception as e:
            logger.error(f"Error in integer overflow detection: {e}")
            self.errors.append(str(e))

        return findings

    def _detect_solidity_version(self, context: AnalysisContext) -> Optional[str]:
        """Detect Solidity compiler version from context"""
        if context.compiler_version:
            return context.compiler_version

        # Try to detect from metadata if available
        if context.metadata and 'compiler' in context.metadata:
            return context.metadata['compiler'].get('version')

        return None

    def _has_builtin_checks(self) -> bool:
        """Check if contract has built-in overflow protection"""
        if not self.solidity_version:
            return False

        # Extract version number
        import re
        match = re.search(r'(\d+)\.(\d+)\.(\d+)', self.solidity_version)
        if match:
            major, minor, patch = map(int, match.groups())
            # Solidity 0.8.0+ has built-in overflow checks
            return major > 0 or (major == 0 and minor >= 8)

        return False

    def _check_safemath_usage(self, bytecode: str, context: AnalysisContext) -> bool:
        """Check if contract uses SafeMath library"""
        # Look for SafeMath patterns in bytecode or metadata

        # Check source code if available
        if context.source_code:
            for pattern in self.safemath_patterns:
                if pattern in context.source_code:
                    return True

        # Check for common SafeMath bytecode patterns
        # This is simplified - real implementation would be more sophisticated
        safemath_signatures = [
            '0x771602f7',  # add(uint256,uint256)
            '0xb67d77c5',  # sub(uint256,uint256)
            '0xc8a4ac9c',  # mul(uint256,uint256)
            '0xa391c15b'   # div(uint256,uint256)
        ]

        for sig in safemath_signatures:
            if sig[2:] in bytecode:  # Remove 0x prefix
                return True

        return False

    def _analyze_arithmetic_operations(self, bytecode: str, context: AnalysisContext) -> List[VulnerabilityFinding]:
        """Analyze arithmetic operations for overflow/underflow risks"""
        findings = []

        # Disassemble bytecode
        opcodes = self._disassemble_bytecode(bytecode)

        # Track arithmetic operations
        for i, opcode in enumerate(opcodes):
            if opcode in self.arithmetic_opcodes:
                operation = ArithmeticOperation(
                    opcode=opcode,
                    position=i,
                    operand_size=256,  # Default for uint256
                    is_signed=opcode.startswith('S'),
                    has_check=self._has_overflow_check(opcodes, i),
                    in_safe_context=self.has_safemath
                )

                self.operations.append(operation)

                # Check if operation is unsafe
                if not operation.has_check and not operation.in_safe_context:
                    finding = self._create_finding_for_operation(operation, context)
                    findings.append(finding)

        return findings

    def _check_multiplication_before_division(self, bytecode: str, context: AnalysisContext) -> List[VulnerabilityFinding]:
        """Check for multiplication before division pattern that can cause overflow"""
        findings = []

        opcodes = self._disassemble_bytecode(bytecode)

        for i in range(len(opcodes) - 2):
            # Look for pattern: MUL followed by DIV
            if opcodes[i] == 'MUL' and opcodes[i+1] == 'DIV':
                # This pattern can overflow in intermediate result
                finding = VulnerabilityFinding(
                    vulnerability_type="multiplication-before-division",
                    title="Multiplication Before Division Pattern",
                    description="Multiplication before division can cause intermediate overflow even if final result fits",
                    severity=Severity.MEDIUM,
                    confidence=Confidence.HIGH,
                    swc_id="SWC-101",
                    cwe_id="CWE-190",
                    location=Location(
                        instruction_offset=i,
                        bytecode_offset=i * 2
                    ),
                    evidence=Evidence(
                        bytecode_snippet=self._get_bytecode_snippet(bytecode, i),
                        control_flow_path=[f"MUL at {i}", f"DIV at {i+1}"]
                    ),
                    remediation=Remediation(
                        recommendation="Reorder operations to divide before multiplying when possible",
                        code_example="""
// Unsafe: (a * b) / c can overflow in (a * b)
uint result = (a * b) / c;

// Safe: Rearrange if possible
uint result = (a / c) * b;

// Or use mulDiv from libraries
uint result = mulDiv(a, b, c);""",
                        references=[
                            "https://github.com/Uniswap/v3-core/blob/main/contracts/libraries/FullMath.sol"
                        ]
                    ),
                    exploitability_score=5.0,
                    impact_score=6.0
                )
                findings.append(finding)

        return findings

    def _check_unsafe_type_conversions(self, bytecode: str, context: AnalysisContext) -> List[VulnerabilityFinding]:
        """Check for unsafe type conversions that can cause overflow"""
        findings = []

        opcodes = self._disassemble_bytecode(bytecode)

        # Look for patterns indicating type conversion
        for i, opcode in enumerate(opcodes):
            if opcode in ['AND', 'BYTE', 'SIGNEXTEND']:
                # These can indicate type conversions
                if self._is_unsafe_conversion(opcodes, i):
                    finding = VulnerabilityFinding(
                        vulnerability_type="unsafe-type-conversion",
                        title="Unsafe Type Conversion",
                        description="Type conversion without proper bounds checking can lead to overflow/underflow",
                        severity=Severity.MEDIUM,
                        confidence=Confidence.MEDIUM,
                        swc_id="SWC-101",
                        location=Location(instruction_offset=i),
                        evidence=Evidence(
                            bytecode_snippet=self._get_bytecode_snippet(bytecode, i)
                        ),
                        remediation=self._get_type_conversion_remediation()
                    )
                    findings.append(finding)

        return findings

    def _check_loop_overflow(self, bytecode: str, context: AnalysisContext) -> List[VulnerabilityFinding]:
        """Check for potential overflow in loop counters"""
        findings = []

        opcodes = self._disassemble_bytecode(bytecode)

        # Look for loop patterns with incrementing counters
        for i in range(len(opcodes) - 3):
            # Simplified loop detection
            if opcodes[i] == 'ADD' and opcodes[i+1] in ['DUP1', 'DUP2'] and opcodes[i+2] == 'JUMPI':
                # Potential loop with counter increment
                if not self._has_overflow_check(opcodes, i):
                    finding = VulnerabilityFinding(
                        vulnerability_type="integer-overflow",
                        title="Potential Loop Counter Overflow",
                        description="Loop counter increment without overflow check could cause infinite loop",
                        severity=Severity.MEDIUM,
                        confidence=Confidence.LOW,
                        swc_id="SWC-101",
                        location=Location(instruction_offset=i),
                        evidence=Evidence(
                            control_flow_path=["Loop increment without bounds check"]
                        ),
                        remediation=Remediation(
                            recommendation="Add explicit bounds checking for loop counters",
                            code_example="""
// Add explicit check
for (uint i = 0; i < array.length; i++) {
    require(i < type(uint256).max, "Counter overflow");
    // ... loop body
}"""
                        )
                    )
                    findings.append(finding)

        return findings

    def _check_unsafe_patterns(self, bytecode: str, context: AnalysisContext) -> List[VulnerabilityFinding]:
        """Check for unsafe patterns even in Solidity 0.8+"""
        findings = []

        # Check for unchecked blocks (would need more sophisticated analysis)
        # Check for assembly blocks with arithmetic
        # Check for type conversions that bypass checks

        return findings

    def _has_overflow_check(self, opcodes: List[str], position: int) -> bool:
        """Check if arithmetic operation has overflow protection"""
        # Look for common overflow check patterns nearby
        check_range = 10
        start = max(0, position - check_range)
        end = min(len(opcodes), position + check_range)

        check_patterns = [
            ['LT', 'JUMPI'],       # Less than check with conditional jump
            ['GT', 'JUMPI'],       # Greater than check
            ['ISZERO', 'JUMPI'],   # Zero check
            ['REVERT'],            # Revert on overflow
            ['INVALID']            # Invalid opcode (used in some checks)
        ]

        for pattern in check_patterns:
            for i in range(start, end - len(pattern) + 1):
                if opcodes[i:i+len(pattern)] == pattern:
                    return True

        return False

    def _is_unsafe_conversion(self, opcodes: List[str], position: int) -> bool:
        """Check if a type conversion is potentially unsafe"""
        # Simplified check - would need more sophisticated analysis
        return position > 0 and opcodes[position-1] in ['ADD', 'SUB', 'MUL']

    def _create_finding_for_operation(self, operation: ArithmeticOperation, context: AnalysisContext) -> VulnerabilityFinding:
        """Create a vulnerability finding for an unsafe arithmetic operation"""
        operation_name = self.arithmetic_opcodes.get(operation.opcode, "arithmetic")

        if operation.opcode in ['ADD', 'MUL', 'EXP']:
            vuln_type = "integer-overflow"
            title = f"Potential Integer Overflow in {operation_name.title()}"
            description = f"Unchecked {operation_name} operation can overflow"
        else:  # SUB, DIV, MOD
            vuln_type = "integer-underflow"
            title = f"Potential Integer Underflow in {operation_name.title()}"
            description = f"Unchecked {operation_name} operation can underflow"

        severity = Severity.HIGH if not self.has_safemath else Severity.MEDIUM
        confidence = Confidence.HIGH if not self._has_builtin_checks() else Confidence.LOW

        return VulnerabilityFinding(
            vulnerability_type=vuln_type,
            title=title,
            description=description + ". No SafeMath library detected and Solidity version < 0.8.0",
            severity=severity,
            confidence=confidence,
            swc_id="SWC-101",
            cwe_id="CWE-190" if vuln_type == "integer-overflow" else "CWE-191",
            location=Location(
                instruction_offset=operation.position,
                bytecode_offset=operation.position * 2
            ),
            evidence=Evidence(
                affected_variables=["uint256 values"],
                control_flow_path=[f"{operation.opcode} at {operation.position}"]
            ),
            remediation=self._get_arithmetic_remediation(),
            exploitability_score=7.0,
            impact_score=8.0,
            false_positive_likelihood=0.2 if self.has_safemath else 0.1
        )

    def _get_arithmetic_remediation(self) -> Remediation:
        """Get remediation advice for arithmetic vulnerabilities"""
        return Remediation(
            recommendation="Use Solidity 0.8.0+ or SafeMath library for arithmetic operations",
            code_example="""
// Option 1: Upgrade to Solidity 0.8.0+
pragma solidity ^0.8.0;
// Arithmetic operations are automatically checked

// Option 2: Use OpenZeppelin SafeMath
import "@openzeppelin/contracts/utils/math/SafeMath.sol";

contract SafeContract {
    using SafeMath for uint256;

    function safeAdd(uint256 a, uint256 b) public pure returns (uint256) {
        return a.add(b);  // Will revert on overflow
    }
}

// Option 3: Manual checks
function manualSafeAdd(uint256 a, uint256 b) public pure returns (uint256) {
    uint256 c = a + b;
    require(c >= a, "Addition overflow");
    return c;
}""",
            references=[
                "https://docs.soliditylang.org/en/v0.8.0/control-structures.html#checked-or-unchecked-arithmetic",
                "https://github.com/OpenZeppelin/openzeppelin-contracts/blob/master/contracts/utils/math/SafeMath.sol",
                "https://consensys.github.io/smart-contract-best-practices/attacks/insecure-arithmetic/"
            ],
            tools=["OpenZeppelin SafeMath", "Solidity 0.8.0+"],
            estimated_effort="low"
        )

    def _get_type_conversion_remediation(self) -> Remediation:
        """Get remediation advice for type conversion issues"""
        return Remediation(
            recommendation="Always validate values before type conversion",
            code_example="""
// Safe type conversion with bounds checking
function safeCastToUint8(uint256 value) public pure returns (uint8) {
    require(value <= type(uint8).max, "Value too large for uint8");
    return uint8(value);
}

// Using OpenZeppelin SafeCast
import "@openzeppelin/contracts/utils/math/SafeCast.sol";
uint8 smallValue = SafeCast.toUint8(largeValue);""",
            references=[
                "https://github.com/OpenZeppelin/openzeppelin-contracts/blob/master/contracts/utils/math/SafeCast.sol"
            ]
        )

    def _disassemble_bytecode(self, bytecode: str) -> List[str]:
        """Simple bytecode disassembly (placeholder for real implementation)"""
        # This is a simplified version - real implementation would use proper EVM disassembly
        opcodes = []

        # Map of common opcodes
        opcode_map = {
            '01': 'ADD', '02': 'MUL', '03': 'SUB', '04': 'DIV', '05': 'SDIV',
            '06': 'MOD', '07': 'SMOD', '08': 'ADDMOD', '09': 'MULMOD',
            '0a': 'EXP', '0b': 'SIGNEXTEND', '10': 'LT', '11': 'GT',
            '14': 'EQ', '15': 'ISZERO', '16': 'AND', '17': 'OR',
            '18': 'XOR', '19': 'NOT', '1a': 'BYTE', '35': 'CALLDATALOAD',
            '54': 'SLOAD', '55': 'SSTORE', '56': 'JUMP', '57': 'JUMPI',
            '60': 'PUSH1', '61': 'PUSH2', '80': 'DUP1', '81': 'DUP2',
            'fd': 'REVERT', 'fe': 'INVALID'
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
