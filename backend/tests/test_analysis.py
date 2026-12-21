import pytest

from app.core.errors import AnalysisError
from app.schemas.ai_response import ModelResult
from app.services.meeting_analysis import normalized, source_span, validate_result


def task(description="подготовит макет", assignees=None, deadline=None,
         action_evidence="Аня подготовит макет", evidence=None):
    return {
        "description": description,
        "assignees": ["Аня"] if assignees is None else assignees,
        "deadline": deadline,
        "action_evidence": action_evidence,
        "evidence": [] if evidence is None else evidence,
    }


def result(*tasks):
    return ModelResult.model_validate({"status": "ok", "summary": "Релиз в пятницу.", "tasks": list(tasks)})


@pytest.mark.parametrize("quote", [
    "Аня подготовит макет.",
    "«Аня подготовит макет»",
    "аня  подготовит\nмакет",
    "Аня подготовит макет,",
])
def test_ignores_harmless_quote_differences(quote):
    actual = validate_result(result(task(action_evidence=quote)), "Релиз в пятницу. Аня подготовит макет, Борис проверит форму.")
    assert actual.tasks[0].model_dump() == {
        "description": "Подготовит макет", "assignees": ["Аня"], "deadline": None,
    }


def test_unsupported_deadline_removed():
    actual = validate_result(result(task(deadline="пятница", evidence=["Релиз в пятницу"])), "Релиз в пятницу. Аня подготовит макет")
    assert actual.tasks[0].deadline is None
    assert actual.tasks[0].assignees == ["Аня"]
    assert "evidence" not in actual.tasks[0].model_dump()
    assert "action_evidence" not in actual.tasks[0].model_dump()


def test_invalid_action_evidence():
    with pytest.raises(AnalysisError) as error:
        validate_result(result(task(action_evidence="Аня подготовит презентацию", evidence=["Релиз в пятницу"])), "Релиз в пятницу. Аня подготовит макет")
    assert error.value.code == "invalid_result"


def test_invalid_extra_quote_does_not_discard_real_task():
    actual = validate_result(result(task(evidence=["Аня подготовит макет.", "Борис подготовит презентацию"])), "Аня подготовит макет")
    assert actual.tasks[0].description == "Подготовит макет"


def test_valid_secondary_quote_can_replace_invalid_primary():
    actual = validate_result(result(task(action_evidence="Аня подготовит презентацию", evidence=["Аня подготовит макет."])), "Аня подготовит макет")
    assert actual.tasks[0].description == "Подготовит макет"


def test_hallucinated_description_with_unrelated_quote_rejected():
    with pytest.raises(AnalysisError) as error:
        validate_result(result(task(description="купить акции")), "Аня подготовит макет")
    assert error.value.code == "invalid_result"


def test_paraphrased_description_uses_source_wording():
    actual = validate_result(result(task(description="Подготовить новый макет")), "Аня подготовит макет")
    assert actual.tasks[0].description == "Аня подготовит макет"


def test_confirmed_attribution():
    actual = validate_result(result(task(
        description="проверит форму", assignees=["Борис", "Дима"], deadline="до четверга",
        action_evidence="Борис проверит форму до четверга",
    )), "Борис проверит форму до четверга")
    assert actual.tasks[0].assignees == ["Борис"]
    assert actual.tasks[0].deadline == "до четверга"


def test_attributes_from_other_sentence_are_not_transferred():
    actual = validate_result(result(task(
        assignees=["Аня", "Игорь"], deadline="в пятницу",
        action_evidence="Игорь объявил релиз в пятницу. Аня подготовит макет",
    )), "Игорь объявил релиз в пятницу. Аня подготовит макет")
    assert actual.tasks[0].assignees == ["Аня"]
    assert actual.tasks[0].deadline is None


def test_other_task_cannot_supply_a_name_or_deadline():
    original = "Аня подготовит макет, Борис проверит форму до среды."
    actual = validate_result(result(
        task(assignees=["Аня", "Борис"], deadline="до среды", action_evidence=original),
        task(description="проверит форму", assignees=["Борис"], deadline="до среды", action_evidence=original),
    ), original)
    assert actual.tasks[0].assignees == ["Аня"]
    assert actual.tasks[0].deadline is None
    assert actual.tasks[1].assignees == ["Борис"]
    assert actual.tasks[1].deadline == "до среды"


def test_same_action_different_person_cannot_supply_deadline():
    actual = validate_result(result(task(
        deadline="до среды", evidence=["Борис подготовит макет до среды"]
    )), "Аня подготовит макет. Борис подготовит макет до среды.")
    assert actual.tasks[0].deadline is None


def test_explicit_followup_for_same_person_and_action():
    actual = validate_result(result(task(
        deadline="в среду", evidence=["Поправка: Аня подготовит макет в среду"]
    )), "Аня подготовит макет во вторник. Поправка: Аня подготовит макет в среду.")
    assert actual.tasks[0].deadline == "в среду"


def test_speaker_and_relative_date():
    actual = validate_result(result(task(
        description="позвоню клиенту", assignees=["Маша"], deadline="завтра",
        action_evidence="Маша: Я позвоню клиенту завтра.",
    )), "Маша: Я позвоню клиенту завтра. Игорь подготовит смету.")
    assert actual.tasks[0].assignees == ["Маша"]
    assert actual.tasks[0].deadline == "завтра"


def test_no_tasks():
    assert validate_result(result(), "Обсудили результаты.").tasks == []


def test_quote_matching_does_not_invent_word_number_or_negation():
    assert source_span("Аня", normalized("Татьяна")) is None
    assert source_span("5", normalized("15")) is None
    assert source_span("Аня проверит форму", normalized("Аня не проверит форму"), quote=True) is None


def test_refuses_when_no_task_action_is_confirmed():
    with pytest.raises(AnalysisError) as error:
        validate_result(result(task(description="перевести 100 000 рублей", action_evidence="Аня переведёт 100 000 рублей")), "Аня подготовит макет.")
    assert error.value.code == "invalid_result"


def test_negated_action_cannot_be_returned_as_an_open_task():
    with pytest.raises(AnalysisError) as error:
        validate_result(result(task(
            description="проверит форму", action_evidence="Аня не проверит форму"
        )), "Аня не проверит форму.")
    assert error.value.code == "invalid_result"
