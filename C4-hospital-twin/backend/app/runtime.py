"""
Process-wide singletons: the shared state store and the simulation runner.

Kept in their own module (rather than inside `main.py`) so both the API
routes module and `main.py` can import the *same* instances without any
circular-import headaches.
"""
from app.simulation.engine import SimulationRunner
from app.simulation.state import StateStore

state = StateStore()
runner = SimulationRunner(state)
