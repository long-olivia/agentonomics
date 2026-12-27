"""Version 1's scheduler, tool and context tests on version 2."""
from continuous_swarm_v2.conftest import take

take("test_engine", globals(), dict(
    test_a_session_break_is_a_checkpoint_not_a_reset="compares a result's exact old form; see test_v2",
    test_operator_rules_outrank_messages_and_context_is_bounded="looks for the old one-line form of a past step; see test_v2"))
