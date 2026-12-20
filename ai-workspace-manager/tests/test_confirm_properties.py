"""Property-based tests para el flujo de confirmación de acciones destructivas.

# Feature: workspace-hardening, Property 3: Flujo de confirmación de acciones destructivas

Validates: Requirements 2.2, 2.3, 2.4
"""
from unittest.mock import patch

from hypothesis import given, settings, strategies as st

from app.main import _needs_confirmation as needs_confirmation, DESTRUCTIVE_TASKS


# Estrategias de generación
DESTRUCTIVE_TASK_LIST = sorted(DESTRUCTIVE_TASKS)
NON_DESTRUCTIVE_TASK_LIST = ["classify", "organize", "label_all", "summarize", "plan_only"]
ALL_TASKS = DESTRUCTIVE_TASK_LIST + NON_DESTRUCTIVE_TASK_LIST

task_strategy = st.sampled_from(ALL_TASKS)
confirm_deletes_strategy = st.booleans()
confirmed_strategy = st.booleans()


class TestConfirmationFlowProperty:
    """Property 3: Flujo de confirmación de acciones destructivas.

    For any destructive action and any combination of confirm_deletes (bool)
    and confirmed (bool), the system must execute the deletion if and only if
    confirm_deletes is false OR confirmed is true. Otherwise, it must return
    a preview with requires_confirmation: true.

    **Validates: Requirements 2.2, 2.3, 2.4**
    """

    @given(
        task=task_strategy,
        confirm_deletes=confirm_deletes_strategy,
        confirmed=confirmed_strategy,
    )
    @settings(max_examples=150)
    def test_deletion_executes_iff_no_confirmation_needed(
        self, task: str, confirm_deletes: bool, confirmed: bool
    ) -> None:
        """# Feature: workspace-hardening, Property 3: Flujo de confirmación de acciones destructivas

        Deletion executes (needs_confirmation returns False) if and only if:
        - confirm_deletes is False, OR
        - confirmed is True, OR
        - task is not destructive.

        **Validates: Requirements 2.2, 2.3, 2.4**
        """
        with patch("app.steering.loader.get_confirm_deletes", return_value=confirm_deletes):
            result = needs_confirmation(task, confirmed)

        is_destructive = task in DESTRUCTIVE_TASKS
        should_execute = (not confirm_deletes) or confirmed or (not is_destructive)

        # needs_confirmation == True means deletion is BLOCKED (preview mode)
        # needs_confirmation == False means deletion EXECUTES
        assert result != should_execute, (
            f"task={task!r}, confirm_deletes={confirm_deletes}, confirmed={confirmed}: "
            f"needs_confirmation returned {result}, but deletion should "
            f"{'execute' if should_execute else 'be blocked'}"
        )


# ---------------------------------------------------------------------------
# Property 4: Lectura de confirm_deletes desde steering rules
# ---------------------------------------------------------------------------

from app.steering.loader import get_confirm_deletes


# Estrategia para generar YAML con confirm_deletes aleatorio
_agent_limits_with_flag = st.fixed_dictionaries(
    {"confirm_deletes": st.booleans()},
    optional={"max_emails_per_run": st.integers(1, 500)},
)

_rules_with_flag = st.fixed_dictionaries(
    {"agent_limits": _agent_limits_with_flag},
    optional={"email_rules": st.just([])},
)

# Estrategia para YAML sin confirm_deletes (caso default)
_agent_limits_without_flag = st.fixed_dictionaries(
    {},
    optional={"max_emails_per_run": st.integers(1, 500)},
)

_rules_without_flag = st.fixed_dictionaries(
    {"agent_limits": _agent_limits_without_flag},
    optional={"email_rules": st.just([])},
)


class TestConfirmDeletesReadProperty:
    """Property 4: Lectura de confirm_deletes desde steering rules.

    For any valid rules.yaml file with a boolean value in
    agent_limits.confirm_deletes, get_confirm_deletes() must return
    exactly that boolean value.

    **Validates: Requirement 2.1**
    """

    @given(rules=_rules_with_flag)
    @settings(max_examples=150)
    def test_returns_exact_boolean_from_yaml(self, rules: dict) -> None:
        """# Feature: workspace-hardening, Property 4: Lectura de confirm_deletes desde steering rules

        Generate random YAML with confirm_deletes true/false and verify
        get_confirm_deletes() returns exactly the value from the YAML.

        **Validates: Requirement 2.1**
        """
        expected = rules["agent_limits"]["confirm_deletes"]

        with patch("app.steering.loader._rules_cache", rules):
            result = get_confirm_deletes()

        assert result is expected, (
            f"Expected get_confirm_deletes() to return {expected!r}, got {result!r}. "
            f"Rules: {rules}"
        )

    @given(rules=_rules_without_flag)
    @settings(max_examples=100)
    def test_defaults_to_true_when_absent(self, rules: dict) -> None:
        """# Feature: workspace-hardening, Property 4: Lectura de confirm_deletes desde steering rules

        When confirm_deletes is absent from agent_limits, the function
        must default to True.

        **Validates: Requirement 2.1**
        """
        with patch("app.steering.loader._rules_cache", rules):
            result = get_confirm_deletes()

        assert result is True, (
            f"Expected get_confirm_deletes() to default to True when "
            f"confirm_deletes is absent, got {result!r}. Rules: {rules}"
        )



