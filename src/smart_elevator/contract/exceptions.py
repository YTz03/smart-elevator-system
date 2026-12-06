"""Domain exceptions for the Smart Elevator Allocation System."""


class SmartElevatorError(Exception):
    """Base exception for all smart-elevator-system domain errors."""


class ContractValidationError(SmartElevatorError):
    """Raised when a JSON, CSV, or model payload violates CONTRACT.md."""


class AllocationError(SmartElevatorError):
    """Raised when elevator allocation fails or violates protocol preconditions."""
