"""Property-based tests para acciones rápidas con IA.

# Feature: ai-quick-actions, Property 1: Los planes generados contienen acciones válidas

Validates: Requirements 1.1, 2.1, 3.1, 4.3
"""

from hypothesis import given, settings, strategies as st

from app.quick_actions import VALID_ACTIONS, _filter_valid_items, _build_summary


# ---------------------------------------------------------------------------
# Estrategias de generación
# ---------------------------------------------------------------------------

# Emails aleatorios con id, subject, from, snippet
email_strategy = st.fixed_dictionaries({
    "id": st.text(min_size=1, max_size=30, alphabet=st.characters(whitelist_categories=("L", "N"))),
    "subject": st.text(min_size=0, max_size=100),
    "from": st.text(min_size=0, max_size=80),
    "snippet": st.text(min_size=0, max_size=200),
})

emails_list_strategy = st.lists(email_strategy, min_size=1, max_size=20)

# Acciones válidas e inválidas para generar raw_items mixtos
valid_action_strategy = st.sampled_from(sorted(VALID_ACTIONS))
invalid_action_strategy = st.one_of(
    st.just(None),
    st.just(123),
    st.just(""),
    st.just("move"),
    st.just("spam"),
    st.just("forward"),
)

non_empty_reason = st.text(min_size=1, max_size=100).filter(lambda s: s.strip())

# Item válido: action en VALID_ACTIONS, reason no vacío, id de un email existente
def valid_item_strategy(email_ids):
    """Genera un item válido con id de un email existente."""
    return st.fixed_dictionaries({
        "id": st.sampled_from(sorted(email_ids)),
        "action": valid_action_strategy,
        "reason": non_empty_reason,
        "subject": st.text(min_size=0, max_size=50),
        "from": st.text(min_size=0, max_size=50),
    })

# Item inválido: puede faltar action, id, reason, o tener valores incorrectos
def invalid_item_strategy(email_ids):
    """Genera un item inválido de varias formas."""
    return st.one_of(
        # Sin campo action
        st.fixed_dictionaries({
            "id": st.sampled_from(sorted(email_ids)),
            "reason": non_empty_reason,
        }),
        # Action inválida
        st.fixed_dictionaries({
            "id": st.sampled_from(sorted(email_ids)),
            "action": invalid_action_strategy,
            "reason": non_empty_reason,
        }),
        # Sin reason
        st.fixed_dictionaries({
            "id": st.sampled_from(sorted(email_ids)),
            "action": valid_action_strategy,
        }),
        # Reason vacío
        st.fixed_dictionaries({
            "id": st.sampled_from(sorted(email_ids)),
            "action": valid_action_strategy,
            "reason": st.just(""),
        }),
        # Id que no existe en los emails
        st.fixed_dictionaries({
            "id": st.just("nonexistent_id_xyz"),
            "action": valid_action_strategy,
            "reason": non_empty_reason,
        }),
        # No es un dict
        st.just("not_a_dict"),
        st.just(42),
        st.just(None),
    )


# Tipo de acción aleatorio
action_type_strategy = st.sampled_from(["clean", "auto_label", "organize", "custom"])


# ---------------------------------------------------------------------------
# Property 1: Los planes generados contienen acciones válidas
# ---------------------------------------------------------------------------

class TestPlansContainValidActions:
    """Property 1: Los planes generados contienen acciones válidas.

    Para cualquier lista de correos y cualquier mezcla de items válidos e
    inválidos, después de filtrar con _filter_valid_items y construir el
    resumen con _build_summary, todos los items resultantes deben tener:
    - action en VALID_ACTIONS
    - reason no vacío
    - id correspondiente a un correo de entrada

    **Validates: Requirements 1.1, 2.1, 3.1, 4.3**
    """

    @given(
        emails=emails_list_strategy,
        action_type=action_type_strategy,
        data=st.data(),
    )
    @settings(max_examples=100)
    def test_filtered_items_have_valid_actions_and_ids(
        self, emails: list[dict], action_type: str, data
    ) -> None:
        """# Feature: ai-quick-actions, Property 1: Los planes generados contienen acciones válidas

        Genera emails aleatorios, crea una mezcla de raw_items válidos e
        inválidos, filtra con _filter_valid_items, y verifica que todos los
        items resultantes tienen action válida, reason no vacío, e id en
        el conjunto de emails de entrada.

        **Validates: Requirements 1.1, 2.1, 3.1, 4.3**
        """
        email_ids = {e["id"] for e in emails}

        # Generar mezcla de items válidos e inválidos
        valid_items = data.draw(
            st.lists(valid_item_strategy(email_ids), min_size=0, max_size=10)
        )
        invalid_items = data.draw(
            st.lists(invalid_item_strategy(email_ids), min_size=0, max_size=10)
        )

        # Mezclar y desordenar
        raw_items = valid_items + invalid_items
        shuffled = data.draw(st.permutations(raw_items))

        # Filtrar
        filtered = _filter_valid_items(shuffled, email_ids)

        # Construir resumen
        summary = _build_summary(filtered)

        # Verificar propiedad: todos los items filtrados son válidos
        for item in filtered:
            assert item["action"] in VALID_ACTIONS, (
                f"Action '{item['action']}' no está en VALID_ACTIONS={VALID_ACTIONS}"
            )
            assert isinstance(item["reason"], str) and item["reason"].strip(), (
                f"Reason vacío o no string: {item['reason']!r}"
            )
            assert item["id"] in email_ids, (
                f"Id '{item['id']}' no corresponde a ningún email de entrada"
            )

        # Verificar que el resumen es consistente con los items
        assert summary["total"] == len(filtered)


# ---------------------------------------------------------------------------
# Estrategias de generación para Property 10
# ---------------------------------------------------------------------------

# Item con acción válida para generar plans aleatorios
plan_item_strategy = st.fixed_dictionaries({
    "id": st.text(min_size=1, max_size=30, alphabet=st.characters(whitelist_categories=("L", "N"))),
    "subject": st.text(min_size=0, max_size=100),
    "from": st.text(min_size=0, max_size=80),
    "action": st.sampled_from(sorted(VALID_ACTIONS)),
    "reason": st.text(min_size=1, max_size=100).filter(lambda s: s.strip()),
})

plan_items_strategy = st.lists(plan_item_strategy, min_size=0, max_size=30)


# ---------------------------------------------------------------------------
# Property 10: El resumen del plan refleja los contadores correctos
# ---------------------------------------------------------------------------

class TestSummaryReflectsCorrectCounters:
    """Property 10: El resumen del plan refleja los contadores correctos.

    Para cualquier plan generado, summary.total debe ser igual a la longitud
    de items, summary.to_archive debe ser igual al número de items con action
    "archive", summary.to_delete al número con "delete", summary.to_label al
    número con "label", y summary.to_keep al número con "keep".

    **Validates: Requirements 1.2, 1.4, 3.2**
    """

    @given(items=plan_items_strategy)
    @settings(max_examples=100)
    def test_summary_counters_match_item_counts(self, items: list[dict]) -> None:
        """# Feature: ai-quick-actions, Property 10: El resumen del plan refleja los contadores correctos

        Genera listas aleatorias de items con distintos action types, llama a
        _build_summary, y verifica que cada contador coincide con el conteo
        real de items por tipo.

        **Validates: Requirements 1.2, 1.4, 3.2**
        """
        summary = _build_summary(items)

        # Conteos esperados calculados manualmente
        expected_total = len(items)
        expected_archive = sum(1 for i in items if i.get("action") == "archive")
        expected_delete = sum(1 for i in items if i.get("action") == "delete")
        expected_label = sum(1 for i in items if i.get("action") == "label")
        expected_keep = sum(1 for i in items if i.get("action") == "keep")

        assert summary["total"] == expected_total, (
            f"total: expected {expected_total}, got {summary['total']}"
        )
        assert summary["to_archive"] == expected_archive, (
            f"to_archive: expected {expected_archive}, got {summary['to_archive']}"
        )
        assert summary["to_delete"] == expected_delete, (
            f"to_delete: expected {expected_delete}, got {summary['to_delete']}"
        )
        assert summary["to_label"] == expected_label, (
            f"to_label: expected {expected_label}, got {summary['to_label']}"
        )
        assert summary["to_keep"] == expected_keep, (
            f"to_keep: expected {expected_keep}, got {summary['to_keep']}"
        )

        # Verificar que los contadores suman el total
        assert (
            summary["to_archive"] + summary["to_delete"]
            + summary["to_label"] + summary["to_keep"]
        ) == expected_total, "Los contadores individuales no suman el total"


# ---------------------------------------------------------------------------
# Property 8: Respuestas malformadas de IA se omiten sin romper el plan
# ---------------------------------------------------------------------------

class TestMalformedResponsesOmitted:
    """Property 8: Respuestas malformadas de IA se omiten sin romper el plan.

    Para cualquier respuesta de IA que contenga una mezcla de items válidos e
    inválidos (sin campo action, sin campo id, o con tipos incorrectos), el
    generador de plan debe incluir solo los items válidos y omitir los
    inválidos, sin lanzar excepción.

    **Validates: Requirements 2.6, 4.6**
    """

    @given(
        emails=emails_list_strategy,
        data=st.data(),
    )
    @settings(max_examples=100)
    def test_malformed_items_are_omitted_without_exception(
        self, emails: list[dict], data
    ) -> None:
        """# Feature: ai-quick-actions, Property 8: Respuestas malformadas de IA se omiten sin romper el plan

        Genera emails aleatorios, crea una mezcla de items válidos e inválidos
        (sin campo action, sin id, tipos incorrectos, valores no-dict como
        strings/ints/None), pasa por _filter_valid_items y verifica que:
        1. No se lanza excepción
        2. Todos los items retornados son válidos
        3. Todos los items válidos de entrada aparecen en la salida
        4. Ningún item inválido aparece en la salida

        **Validates: Requirements 2.6, 4.6**
        """
        email_ids = {e["id"] for e in emails}

        # Generar mezcla de items válidos e inválidos
        valid_items = data.draw(
            st.lists(valid_item_strategy(email_ids), min_size=0, max_size=10),
            label="valid_items",
        )
        invalid_items = data.draw(
            st.lists(invalid_item_strategy(email_ids), min_size=0, max_size=10),
            label="invalid_items",
        )

        raw_items = valid_items + invalid_items
        shuffled = data.draw(st.permutations(raw_items), label="shuffled_items")

        # 1. No se lanza excepción
        filtered = _filter_valid_items(shuffled, email_ids)

        # 2. Todos los items retornados son válidos
        for item in filtered:
            assert isinstance(item, dict), f"Item no es dict: {item!r}"
            assert item["action"] in VALID_ACTIONS, (
                f"Action '{item['action']}' no está en VALID_ACTIONS"
            )
            assert isinstance(item["reason"], str) and item["reason"].strip(), (
                f"Reason vacío o no string: {item['reason']!r}"
            )
            assert item["id"] in email_ids, (
                f"Id '{item['id']}' no corresponde a ningún email de entrada"
            )

        # 3. Todos los items válidos de entrada aparecen en la salida
        for v_item in valid_items:
            assert v_item in filtered, (
                f"Item válido perdido en el filtrado: {v_item!r}"
            )

        # 4. Ningún item inválido aparece en la salida
        for inv_item in invalid_items:
            assert inv_item not in filtered, (
                f"Item inválido presente en la salida: {inv_item!r}"
            )


from unittest.mock import patch, MagicMock, call

from app.quick_actions import execute_plan, QuickActionPlan


# ---------------------------------------------------------------------------
# Estrategias de generación para Property 2
# ---------------------------------------------------------------------------

# Item de plan con acción válida, id, reason, subject, from
plan_item_with_label_strategy = st.fixed_dictionaries({
    "id": st.text(min_size=1, max_size=30, alphabet=st.characters(whitelist_categories=("L", "N"))),
    "action": st.sampled_from(sorted(VALID_ACTIONS)),
    "reason": st.text(min_size=1, max_size=100).filter(lambda s: s.strip()),
    "subject": st.text(min_size=0, max_size=50),
    "from": st.text(min_size=0, max_size=50),
    "label": st.text(min_size=1, max_size=30),
})

plan_items_for_execution_strategy = st.lists(plan_item_with_label_strategy, min_size=1, max_size=15)


# ---------------------------------------------------------------------------
# Property 2: La ejecución de un plan aplica la acción correcta por tipo
# ---------------------------------------------------------------------------

class TestExecutionAppliesCorrectAction:
    """Property 2: La ejecución de un plan aplica la acción correcta por tipo.

    Para cualquier plan válido con items de distintos tipos de acción,
    execute_plan debe invocar archive_email para items con action "archive",
    delete_email para "delete", get_or_create_label + apply_label para "label",
    y no hacer nada para "keep".

    **Validates: Requirements 1.3, 2.3, 3.3**
    """

    @given(items=plan_items_for_execution_strategy)
    @settings(max_examples=100)
    def test_correct_function_called_per_action_type(self, items: list[dict]) -> None:
        """# Feature: ai-quick-actions, Property 2: La ejecución de un plan aplica la acción correcta por tipo

        Genera plans aleatorios con items de distintos action types, mockea
        las funciones de gmail_service, y verifica que se invoca la función
        correcta para cada tipo de acción.

        **Validates: Requirements 1.3, 2.3, 3.3**
        """
        # Build the plan
        summary = _build_summary(items)
        plan = QuickActionPlan(action_type="clean", items=items, summary=summary)

        credentials = MagicMock()

        with (
            patch("app.quick_actions.archive_email") as mock_archive,
            patch("app.quick_actions.delete_email") as mock_delete,
            patch("app.quick_actions.get_or_create_label", return_value="label_id_123") as mock_get_label,
            patch("app.quick_actions.apply_label") as mock_apply_label,
        ):
            result = execute_plan(credentials, plan)

            # Collect expected calls per action type
            expected_archive_calls = []
            expected_delete_calls = []
            expected_get_label_calls = []
            expected_apply_label_calls = []
            expected_keep_ids = set()

            for item in items:
                action = item["action"]
                item_id = item["id"]

                if action == "archive":
                    expected_archive_calls.append(call(credentials, item_id))
                elif action == "delete":
                    expected_delete_calls.append(call(credentials, item_id))
                elif action == "label":
                    label_name = item.get("label", "Sin etiqueta")
                    expected_get_label_calls.append(call(credentials, label_name))
                    expected_apply_label_calls.append(call(credentials, item_id, "label_id_123"))
                elif action == "keep":
                    expected_keep_ids.add(item_id)

            # Verify archive calls
            assert mock_archive.call_args_list == expected_archive_calls, (
                f"archive_email calls mismatch: "
                f"expected {expected_archive_calls}, got {mock_archive.call_args_list}"
            )

            # Verify delete calls
            assert mock_delete.call_args_list == expected_delete_calls, (
                f"delete_email calls mismatch: "
                f"expected {expected_delete_calls}, got {mock_delete.call_args_list}"
            )

            # Verify label calls
            assert mock_get_label.call_args_list == expected_get_label_calls, (
                f"get_or_create_label calls mismatch: "
                f"expected {expected_get_label_calls}, got {mock_get_label.call_args_list}"
            )
            assert mock_apply_label.call_args_list == expected_apply_label_calls, (
                f"apply_label calls mismatch: "
                f"expected {expected_apply_label_calls}, got {mock_apply_label.call_args_list}"
            )

            # Verify "keep" items did not trigger any gmail calls
            all_archive_ids = {c.args[1] for c in mock_archive.call_args_list}
            all_delete_ids = {c.args[1] for c in mock_delete.call_args_list}
            all_apply_label_ids = {c.args[1] for c in mock_apply_label.call_args_list}
            all_called_ids = all_archive_ids | all_delete_ids | all_apply_label_ids

            for keep_id in expected_keep_ids:
                # A keep_id might also appear as another action if there are
                # duplicate ids with different actions; only check pure keep ids
                keep_only = not any(
                    i["id"] == keep_id and i["action"] != "keep"
                    for i in items
                )
                if keep_only:
                    assert keep_id not in all_called_ids, (
                        f"'keep' item {keep_id} should not trigger any gmail call"
                    )

            # All items should succeed (no errors mocked)
            assert result.succeeded == len(items)
            assert result.failed == 0


# ---------------------------------------------------------------------------
# Property 3: La exclusión de correos se respeta en la ejecución
# ---------------------------------------------------------------------------

class TestExclusionRespected:
    """Property 3: La exclusión de correos se respeta en la ejecución.

    Para cualquier plan válido y cualquier subconjunto de IDs excluidos,
    execute_plan con excluded_ids debe procesar únicamente los items cuyo
    id no está en el conjunto de exclusión. El campo skipped del resultado
    debe ser igual al número de IDs excluidos que estaban en el plan.

    **Validates: Requirements 3.6**
    """

    @given(
        items=plan_items_for_execution_strategy,
        data=st.data(),
    )
    @settings(max_examples=100)
    def test_excluded_ids_are_skipped_and_not_processed(
        self, items: list[dict], data
    ) -> None:
        """# Feature: ai-quick-actions, Property 3: La exclusión de correos se respeta en la ejecución

        Genera plans aleatorios, selecciona un subconjunto aleatorio de IDs
        a excluir, ejecuta el plan con mocks de gmail, y verifica que:
        1. No se invocó ninguna función de gmail para IDs excluidos
        2. result.skipped == número de items cuyo ID está en excluded_set
        3. result.succeeded == número de items no excluidos
        4. result.succeeded + result.failed + result.skipped == result.processed

        **Validates: Requirements 3.6**
        """
        # Build the plan
        summary = _build_summary(items)
        plan = QuickActionPlan(action_type="clean", items=items, summary=summary)

        # Pick a random subset of item IDs to exclude
        all_ids = [item["id"] for item in items]
        excluded_list = data.draw(
            st.lists(st.sampled_from(sorted(set(all_ids))), unique=True),
            label="excluded_ids",
        )
        excluded_set = set(excluded_list)

        credentials = MagicMock()

        with (
            patch("app.quick_actions.archive_email") as mock_archive,
            patch("app.quick_actions.delete_email") as mock_delete,
            patch("app.quick_actions.get_or_create_label", return_value="label_id_123") as mock_get_label,
            patch("app.quick_actions.apply_label") as mock_apply_label,
        ):
            result = execute_plan(credentials, plan, excluded_ids=excluded_list)

            # Collect all IDs that were passed to any gmail function
            called_ids: set[str] = set()
            for c in mock_archive.call_args_list:
                called_ids.add(c.args[1])
            for c in mock_delete.call_args_list:
                called_ids.add(c.args[1])
            for c in mock_apply_label.call_args_list:
                called_ids.add(c.args[1])

            # 1. No gmail function was called for excluded IDs
            for item in items:
                if item["id"] in excluded_set:
                    assert item["id"] not in called_ids or any(
                        i["id"] == item["id"] and i["id"] not in excluded_set
                        for i in items
                    ), (
                        f"Gmail function was called for excluded ID '{item['id']}'"
                    )

            # Count how many items in the plan have their ID in the excluded set
            excluded_count = sum(1 for item in items if item["id"] in excluded_set)
            non_excluded_count = len(items) - excluded_count

            # 2. result.skipped equals the number of items whose ID is in excluded_set
            assert result.skipped == excluded_count, (
                f"skipped: expected {excluded_count}, got {result.skipped}"
            )

            # 3. result.succeeded equals the number of non-excluded items
            assert result.succeeded == non_excluded_count, (
                f"succeeded: expected {non_excluded_count}, got {result.succeeded}"
            )

            # 4. succeeded + failed + skipped == processed
            assert result.succeeded + result.failed + result.skipped == result.processed, (
                f"Counters inconsistent: {result.succeeded} + {result.failed} + "
                f"{result.skipped} != {result.processed}"
            )


# ---------------------------------------------------------------------------
# Property 4: Los contadores del resultado son consistentes
# ---------------------------------------------------------------------------

from app.quick_actions import QuickActionResult


# Estrategia: details aleatorios con success booleano
detail_item_strategy = st.fixed_dictionaries({
    "id": st.text(min_size=1, max_size=30, alphabet=st.characters(whitelist_categories=("L", "N"))),
    "subject": st.text(min_size=0, max_size=50),
    "action": st.sampled_from(sorted(VALID_ACTIONS)),
    "success": st.booleans(),
    "error": st.one_of(st.none(), st.text(min_size=1, max_size=50)),
})

details_list_strategy = st.lists(detail_item_strategy, min_size=0, max_size=30)


class TestResultCountersConsistent:
    """Property 4: Los contadores del resultado son consistentes.

    Para cualquier resultado de ejecución de plan, la suma
    succeeded + failed + skipped debe ser igual a processed,
    y la longitud de details debe ser igual a processed.

    **Validates: Requirements 1.4, 6.2**
    """

    @given(
        items=plan_items_for_execution_strategy,
        data=st.data(),
    )
    @settings(max_examples=100)
    def test_execute_plan_counters_consistent(self, items: list[dict], data) -> None:
        """# Feature: ai-quick-actions, Property 4: Los contadores del resultado son consistentes

        Genera plans aleatorios con items, selecciona un subconjunto aleatorio
        de IDs a excluir, y opcionalmente hace que algunas llamadas a gmail
        fallen. Ejecuta el plan y verifica que los contadores del resultado
        son consistentes.

        **Validates: Requirements 1.4, 6.2**
        """
        summary = _build_summary(items)
        plan = QuickActionPlan(action_type="clean", items=items, summary=summary)

        # Random subset of IDs to exclude
        all_ids = sorted({item["id"] for item in items})
        excluded_list = data.draw(
            st.lists(st.sampled_from(all_ids), unique=True) if all_ids else st.just([]),
            label="excluded_ids",
        )

        # Random set of IDs that will fail when gmail is called
        non_excluded_ids = sorted({item["id"] for item in items if item["id"] not in set(excluded_list)})
        fail_ids = set(data.draw(
            st.lists(st.sampled_from(non_excluded_ids), unique=True) if non_excluded_ids else st.just([]),
            label="fail_ids",
        ))

        credentials = MagicMock()

        def make_side_effect(fail_set):
            """Create a side effect that raises for IDs in fail_set."""
            def side_effect(creds, msg_id, *args):
                if msg_id in fail_set:
                    raise Exception(f"Simulated failure for {msg_id}")
            return side_effect

        effect = make_side_effect(fail_ids)

        with (
            patch("app.quick_actions.archive_email", side_effect=effect),
            patch("app.quick_actions.delete_email", side_effect=effect),
            patch("app.quick_actions.get_or_create_label", side_effect=lambda creds, name: "lbl_id"),
            patch("app.quick_actions.apply_label", side_effect=lambda creds, msg_id, lbl: effect(creds, msg_id)),
        ):
            result = execute_plan(credentials, plan, excluded_ids=excluded_list)

        # Key invariant: succeeded + failed + skipped == processed
        assert result.succeeded + result.failed + result.skipped == result.processed, (
            f"Counters inconsistent: {result.succeeded} + {result.failed} + "
            f"{result.skipped} != {result.processed}"
        )

        # Key invariant: len(details) == processed
        assert len(result.details) == result.processed, (
            f"Details length {len(result.details)} != processed {result.processed}"
        )

        # Additional: processed should equal total items in plan
        assert result.processed == len(items), (
            f"processed {result.processed} != len(items) {len(items)}"
        )

    @given(details=details_list_strategy)
    @settings(max_examples=100)
    def test_direct_construction_counters_consistent(self, details: list[dict]) -> None:
        """# Feature: ai-quick-actions, Property 4: Los contadores del resultado son consistentes

        Construye directamente un QuickActionResult con valores derivados de
        una lista aleatoria de details y verifica que el invariante se mantiene.

        **Validates: Requirements 1.4, 6.2**
        """
        succeeded = sum(1 for d in details if d.get("success") is True)
        failed = sum(1 for d in details if d.get("success") is False)
        skipped = 0  # In direct construction, no items are skipped
        processed = succeeded + failed + skipped

        result = QuickActionResult(
            processed=processed,
            succeeded=succeeded,
            failed=failed,
            skipped=skipped,
            details=details,
        )

        # Key invariant: succeeded + failed + skipped == processed
        assert result.succeeded + result.failed + result.skipped == result.processed

        # Key invariant: len(details) == processed
        assert len(result.details) == result.processed
