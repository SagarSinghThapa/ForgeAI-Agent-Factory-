from datetime import datetime, timezone
from enum import Enum
import json
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set
from pydantic import BaseModel, Field

from forge.core.errors import StateMachineError


class FactoryState(str, Enum):
    INIT = "INIT"
    INGESTION = "INGESTION"
    INTAKE_INTERVIEW = "INTAKE_INTERVIEW"
    GROUNDABILITY_CHECK = "GROUNDABILITY_CHECK"
    AGENT_GENERATION = "AGENT_GENERATION"
    EVAL_GENERATION = "EVAL_GENERATION"
    EVAL_JUDGE = "EVAL_JUDGE"
    OPTIMIZE_CRITIC = "OPTIMIZE_CRITIC"
    COMPLETE = "COMPLETE"
    ERROR = "ERROR"


# Explicit valid transition graph for the ForgeAI factory
VALID_TRANSITIONS: Dict[FactoryState, Set[FactoryState]] = {
    FactoryState.INIT: {FactoryState.INGESTION, FactoryState.ERROR},
    FactoryState.INGESTION: {FactoryState.INTAKE_INTERVIEW, FactoryState.ERROR},
    FactoryState.INTAKE_INTERVIEW: {FactoryState.GROUNDABILITY_CHECK, FactoryState.ERROR},
    FactoryState.GROUNDABILITY_CHECK: {FactoryState.AGENT_GENERATION, FactoryState.ERROR},
    FactoryState.AGENT_GENERATION: {FactoryState.EVAL_GENERATION, FactoryState.ERROR},
    FactoryState.EVAL_GENERATION: {FactoryState.EVAL_JUDGE, FactoryState.ERROR},
    FactoryState.EVAL_JUDGE: {FactoryState.OPTIMIZE_CRITIC, FactoryState.COMPLETE, FactoryState.ERROR},
    FactoryState.OPTIMIZE_CRITIC: {FactoryState.EVAL_JUDGE, FactoryState.COMPLETE, FactoryState.ERROR},
    FactoryState.COMPLETE: set(),
    FactoryState.ERROR: {FactoryState.INIT},  # error can reset to INIT
}


class StateTransitionRecord(BaseModel):
    from_state: FactoryState
    to_state: FactoryState
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    reason: Optional[str] = None
    payload_snapshot: Dict[str, Any] = Field(default_factory=dict)


class StateMachineCheckpoint(BaseModel):
    current_state: FactoryState
    context: Dict[str, Any]
    history: List[StateTransitionRecord]
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class StateMachine:
    """
    Explicit, lightweight typed state machine for ForgeAI.
    Manages deterministic transitions, state history, and checkpoint/recovery.
    """

    def __init__(self, initial_state: FactoryState = FactoryState.INIT, context: Optional[Dict[str, Any]] = None):
        self._current_state = initial_state
        self._context: Dict[str, Any] = context or {}
        self._history: List[StateTransitionRecord] = []
        self._listeners: List[Callable[[FactoryState, FactoryState, Dict[str, Any]], None]] = []

    @property
    def current_state(self) -> FactoryState:
        return self._current_state

    @property
    def context(self) -> Dict[str, Any]:
        return self._context

    @property
    def history(self) -> List[StateTransitionRecord]:
        return list(self._history)

    def add_listener(self, callback: Callable[[FactoryState, FactoryState, Dict[str, Any]], None]):
        self._listeners.append(callback)

    def transition_to(
        self,
        target_state: FactoryState,
        reason: Optional[str] = None,
        context_updates: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Executes a validated transition to the target state."""
        allowed = VALID_TRANSITIONS.get(self._current_state, set())
        if target_state not in allowed:
            raise StateMachineError(
                f"Invalid state transition from '{self._current_state.value}' to '{target_state.value}'. "
                f"Allowed target states: {[s.value for s in allowed]}"
            )

        if context_updates:
            self._context.update(context_updates)

        record = StateTransitionRecord(
            from_state=self._current_state,
            to_state=target_state,
            reason=reason,
            payload_snapshot=dict(self._context),
        )
        self._history.append(record)

        prev_state = self._current_state
        self._current_state = target_state

        for listener in self._listeners:
            try:
                listener(prev_state, target_state, self._context)
            except Exception:
                pass

    def checkpoint(self, file_path: Path) -> None:
        """Persists the full state machine state and history to a JSON checkpoint."""
        data = StateMachineCheckpoint(
            current_state=self._current_state,
            context=self._context,
            history=self._history,
        )
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(data.model_dump_json(indent=2), encoding="utf-8")

    @classmethod
    def recover(cls, file_path: Path) -> "StateMachine":
        """Recovers a StateMachine instance from a serialized JSON checkpoint."""
        if not file_path.exists():
            raise StateMachineError(f"Checkpoint file does not exist: {file_path}")

        try:
            raw = json.loads(file_path.read_text(encoding="utf-8"))
            checkpoint = StateMachineCheckpoint.model_validate(raw)
            sm = cls(initial_state=checkpoint.current_state, context=checkpoint.context)
            sm._history = checkpoint.history
            return sm
        except Exception as e:
            raise StateMachineError(f"Failed to recover state machine from checkpoint: {e}")
