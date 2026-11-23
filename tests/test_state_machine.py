import pytest
from pathlib import Path

from forge.core.state_machine import StateMachine, FactoryState
from forge.core.errors import StateMachineError


def test_state_machine_valid_transitions():
    sm = StateMachine(initial_state=FactoryState.INIT, context={"project": "ForgeAI"})
    assert sm.current_state == FactoryState.INIT
    assert sm.context["project"] == "ForgeAI"

    sm.transition_to(FactoryState.INGESTION, reason="Ingesting docs", context_updates={"doc_count": 5})
    assert sm.current_state == FactoryState.INGESTION
    assert sm.context["doc_count"] == 5

    sm.transition_to(FactoryState.INTAKE_INTERVIEW, reason="Running dialogue")
    assert sm.current_state == FactoryState.INTAKE_INTERVIEW

    sm.transition_to(FactoryState.GROUNDABILITY_CHECK, reason="Verifying facts")
    assert sm.current_state == FactoryState.GROUNDABILITY_CHECK

    assert len(sm.history) == 3
    assert sm.history[0].from_state == FactoryState.INIT
    assert sm.history[0].to_state == FactoryState.INGESTION


def test_state_machine_invalid_transition_raises():
    sm = StateMachine(initial_state=FactoryState.INIT)
    # Direct jump from INIT to COMPLETE is forbidden
    with pytest.raises(StateMachineError, match="Invalid state transition from 'INIT' to 'COMPLETE'"):
        sm.transition_to(FactoryState.COMPLETE)


def test_state_machine_checkpoint_and_recovery(temp_workspace: Path):
    checkpoint_file = temp_workspace / "state_checkpoint.json"

    # 1. Initialize and run a few transitions
    sm = StateMachine(initial_state=FactoryState.INIT, context={"domain": "Maritime Spares"})
    sm.transition_to(FactoryState.INGESTION, context_updates={"chunks": 120})
    sm.transition_to(FactoryState.INTAKE_INTERVIEW, context_updates={"questions": 3})

    # 2. Persist checkpoint
    sm.checkpoint(checkpoint_file)
    assert checkpoint_file.exists()

    # 3. Recover in a fresh instance
    recovered_sm = StateMachine.recover(checkpoint_file)

    assert recovered_sm.current_state == FactoryState.INTAKE_INTERVIEW
    assert recovered_sm.context["domain"] == "Maritime Spares"
    assert recovered_sm.context["chunks"] == 120
    assert recovered_sm.context["questions"] == 3
    assert len(recovered_sm.history) == 2
    assert recovered_sm.history[1].to_state == FactoryState.INTAKE_INTERVIEW

    # 4. Confirm recovered instance can continue valid transitions
    recovered_sm.transition_to(FactoryState.GROUNDABILITY_CHECK)
    assert recovered_sm.current_state == FactoryState.GROUNDABILITY_CHECK
