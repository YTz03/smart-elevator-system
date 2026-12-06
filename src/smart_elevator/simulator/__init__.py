"""Building physics and discrete-event elevator simulator."""

from smart_elevator.simulator.car import CarStatus, ElevatorCar, PassengerRecord
from smart_elevator.simulator.engine import BuildingSimulator, SimulationResult
from smart_elevator.simulator.kinematics import position_at_time, travel_time_s
from smart_elevator.simulator.options import SimulatorOptions
from smart_elevator.simulator.protocol import (
    AllocatorProtocol,
    ValidatingAllocatorAdapter,
)
from smart_elevator.simulator.stub import FirstEligibleStubAllocator

__all__ = [
    "AllocatorProtocol",
    "BuildingSimulator",
    "CarStatus",
    "ElevatorCar",
    "FirstEligibleStubAllocator",
    "PassengerRecord",
    "SimulationResult",
    "SimulatorOptions",
    "ValidatingAllocatorAdapter",
    "position_at_time",
    "travel_time_s",
]
