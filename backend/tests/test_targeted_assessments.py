from collections import Counter

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db.seed_assessment_catalog import seed_assessment_catalog
from app.models.assessment import Assessment, AssessmentQuestion
from app.models.catalog import Question, Skill, Topic
from app.models.intelligence import LearningEvidence
from app.services.assessment_service import _shuffle_options
from tests.test_requirements import _add, _login, _opportunity, _set_skill


@pytest.fixture()
def catalog(db_session: Session) -> dict[str, int]:
    """Skills named Alpha, Beta, ... with five new questions each."""
    for name in ("Alpha", "Beta", "Gamma"):
        _add_skill(db_session, name)
    db_session.commit()
    return {skill.slug: skill.id for skill in db_session.query(Skill)}


def _add_skill(db: Session, name: str, questions: int = 5) -> Skill:
    skill = Skill(slug=name.lower(), name=name)
    db.add(skill)
    db.flush()
    topic = Topic(skill_id=skill.id, slug="topic", name=f"{name} topic")
    db.add(topic)
    db.flush()
    for n in range(questions):
        db.add(
            Question(
                skill_id=skill.id,
                topic_id=topic.id,
                question_type="mcq",
                difficulty="intermediate",
                prompt=f"{name} question {n}",
                options=[
                    {"key": "A", "text": "wrong 1"},
                    {"key": "B", "text": "right"},
                    {"key": "C", "text": "wrong 2"},
                    {"key": "D", "text": "wrong 3"},
                ],
                correct_answer="B",
            )
        )
    db.flush()
    return skill


def _start(client: TestClient, headers: dict, url: str, **body) -> dict:
    response = client.post(f"{url}/assessments", headers=headers, json=body)
    assert response.status_code == 201, response.text
    return response.json()


def _submit(client: TestClient, headers: dict, assessment: dict, text: str) -> dict:
    """Give the option showing `text` as the answer to every question."""
    answers = [
        {
            "assessment_question_id": question["id"],
            "submitted_answer": next(
                o["key"] for o in question["options"] if o["text"] == text
            ),
        }
        for question in assessment["questions"]
    ]
    response = client.post(
        f"/assessments/{assessment['id']}/submit",
        headers=headers,
        json={"answers": answers},
    )
    assert response.status_code == 200, response.text
    return response.json()


def _preview(client: TestClient, headers: dict, url: str, **params) -> dict:
    response = client.get(f"{url}/assessments/preview", headers=headers, params=params)
    assert response.status_code == 200, response.text
    return response.json()


def _decisions(preview: dict) -> dict[str, str]:
    return {item["skill_name"]: item["decision"] for item in preview["skills"]}


def test_unverified_skills_come_first_and_met_skills_are_left_out(
    client: TestClient, db_session: Session, catalog: dict
):
    headers = _login(client)
    url = _opportunity(client, headers)
    _set_skill(db_session, catalog["alpha"], score=90)
    _set_skill(db_session, catalog["beta"], score=20)
    for text in ("Alpha", "Beta", "Gamma", "Something unknown"):
        _add(client, headers, url, text)

    preview = _preview(client, headers, url)

    assert [(s["skill_name"], s["decision"]) for s in preview["skills"]] == [
        ("Gamma", "included"),
        ("Beta", "included"),
        ("Alpha", "already_met"),
    ]
    assert preview["total_questions"] == 6

    started = _start(client, headers, url)
    assert Counter(q["skill_name"] for q in started["questions"]) == {
        "Gamma": 3,
        "Beta": 3,
    }
    assert started["focus_label"] == "Engineer at Acme"
    assert started["career_field_id"] is None
    assert started["technology_path_name"] is None
    assert {q["skill_scope"] for q in started["questions"]} == {"opportunity"}
    assert "correct_answer" not in started["questions"][0]


def test_required_skills_come_before_preferred_ones(client: TestClient, catalog: dict):
    headers = _login(client)
    url = _opportunity(client, headers)
    _add(client, headers, url, "Alpha", importance="preferred")
    _add(client, headers, url, "Beta", importance="preferred")
    _add(client, headers, url, "Gamma")
    # Also required elsewhere in the job, so required overall.
    _add(client, headers, url, "Deep Beta knowledge")

    skills = _preview(client, headers, url)["skills"]
    assert [(s["skill_name"], s["importance"]) for s in skills] == [
        ("Beta", "required"),
        ("Gamma", "required"),
        ("Alpha", "preferred"),
    ]


def test_met_skills_are_assessed_when_chosen_or_when_nothing_else_is_left(
    client: TestClient, db_session: Session, catalog: dict
):
    headers = _login(client)
    url = _opportunity(client, headers)
    _set_skill(db_session, catalog["alpha"], score=90)
    _add(client, headers, url, "Alpha")
    assert _decisions(_preview(client, headers, url)) == {"Alpha": "included"}

    _add(client, headers, url, "Beta")
    assert _decisions(_preview(client, headers, url))["Alpha"] == "already_met"
    chosen = _preview(client, headers, url, skill_ids=[catalog["alpha"]])
    assert _decisions(chosen) == {"Alpha": "included"}


def test_only_skills_of_this_job_can_be_chosen(client: TestClient, catalog: dict):
    headers = _login(client)
    url = _opportunity(client, headers)
    _add(client, headers, url, "Alpha")
    for skill_id in (catalog["beta"], 99999):
        body = {"skill_ids": [catalog["alpha"], skill_id]}
        assert (
            client.post(f"{url}/assessments", headers=headers, json=body).status_code
            == 422
        )
        assert (
            client.get(
                f"{url}/assessments/preview", headers=headers, params=body
            ).status_code
            == 422
        )
    empty = client.post(f"{url}/assessments", headers=headers, json={"skill_ids": []})
    assert empty.status_code == 422


def test_number_of_skills_is_limited(
    client: TestClient, db_session: Session, catalog: dict
):
    headers = _login(client)
    url = _opportunity(client, headers)
    names = [f"Extra{n}" for n in range(9)]
    for name in names:
        _add_skill(db_session, name)
    db_session.commit()
    for name in names:
        _add(client, headers, url, name)

    preview = _preview(client, headers, url)
    assert Counter(_decisions(preview).values()) == {"included": 8, "over_limit": 1}
    assert len(_start(client, headers, url)["questions"]) == 24


def test_job_without_assessable_skills_is_refused(
    client: TestClient, db_session: Session, catalog: dict
):
    headers = _login(client)
    url = _opportunity(client, headers)
    _add_skill(db_session, "Empty", questions=0)
    db_session.commit()

    assert _preview(client, headers, url) == {"total_questions": 0, "skills": []}
    _add(client, headers, url, "Empty")
    assert _decisions(_preview(client, headers, url)) == {"Empty": "no_new_questions"}
    response = client.post(f"{url}/assessments", headers=headers, json={})
    assert response.status_code == 400
    assert db_session.query(Assessment).count() == 0


def test_result_updates_every_job_needing_the_skill(client: TestClient, catalog: dict):
    headers = _login(client)
    first, second = _opportunity(client, headers), _opportunity(client, headers)
    for url in (first, second):
        _add(client, headers, url, "Alpha")

    started = _start(client, headers, first)
    results = _submit(client, headers, started, "right")

    assert results["assessment"]["score_percentage"] == 100.0
    assert results["skill_results"][0]["proficiency_band"] == "moderate"
    gap_report = results["skill_gap_report"]
    assert gap_report["untested_skills"] == []
    assert gap_report["common_skills_score"] is None
    assert gap_report["path_specific_skills_score"] is None

    for url in (first, second):
        report = client.get(f"{url}/gap-report", headers=headers).json()
        assert report["items"][0]["status"] == "met"
        assert report["readiness_percentage"] == 100.0

    # The pages that assume a career track must still load.
    assert client.get("/assessments", headers=headers).json()[0]["opportunity_id"]
    assert client.get("/intelligence/skills", headers=headers).status_code == 200


def test_retake_uses_only_new_questions_and_says_when_they_run_out(
    client: TestClient, db_session: Session, catalog: dict
):
    headers = _login(client)
    url = _opportunity(client, headers)
    _add(client, headers, url, "Alpha")

    first = _start(client, headers, url)
    _submit(client, headers, first, "wrong 1")
    second = _start(client, headers, url)
    assert second["attempt_number"] == 2
    assert len(second["questions"]) == 2
    assert not {q["prompt"] for q in first["questions"]} & {
        q["prompt"] for q in second["questions"]
    }
    _submit(client, headers, second, "right")

    assert _decisions(_preview(client, headers, url)) == {"Alpha": "no_new_questions"}
    assert db_session.query(LearningEvidence).count() == 2


def test_preview_says_when_a_skill_cannot_reach_a_level(
    client: TestClient, db_session: Session, catalog: dict
):
    headers = _login(client)
    url = _opportunity(client, headers)
    _add_skill(db_session, "Scarce", questions=2)
    db_session.commit()
    _add(client, headers, url, "Scarce")
    _add(client, headers, url, "Alpha")
    reachable = {
        s["skill_name"]: s["can_reach_level"]
        for s in _preview(client, headers, url)["skills"]
    }
    assert reachable == {"Scarce": False, "Alpha": True}


def test_one_unfinished_assessment_per_job(
    client: TestClient, db_session: Session, catalog: dict
):
    headers = _login(client)
    url, other = _opportunity(client, headers), _opportunity(client, headers)
    _add(client, headers, url, "Alpha")
    _add(client, headers, other, "Alpha")
    first = _start(client, headers, url)

    again = client.post(f"{url}/assessments", headers=headers, json={})
    assert again.status_code == 409
    _start(client, headers, other)

    replaced = _start(client, headers, url, force_new=True)
    assert replaced["attempt_number"] == 2
    assert db_session.get(Assessment, first["id"]).status == "abandoned"


def test_deleting_the_job_keeps_the_assessment_and_evidence(
    client: TestClient, db_session: Session, catalog: dict
):
    headers = _login(client)
    url = _opportunity(client, headers)
    _add(client, headers, url, "Alpha")
    finished = _start(client, headers, url)
    _submit(client, headers, finished, "right")
    unfinished = _start(client, headers, url)

    assert client.delete(url, headers=headers).status_code == 204
    db_session.expire_all()

    results = client.get(f"/assessments/{finished['id']}/results", headers=headers)
    assert results.status_code == 200
    assert results.json()["assessment"]["opportunity_id"] is None
    assert results.json()["assessment"]["focus_label"] == "Engineer at Acme"
    assert db_session.query(LearningEvidence).count() == 1
    # An assessment already started can still be finished.
    _submit(client, headers, unfinished, "right")


def test_other_students_cannot_use_the_job(client: TestClient, catalog: dict):
    asha, ravi = _login(client), _login(client, "ravi@example.com")
    url = _opportunity(client, asha)
    _add(client, asha, url, "Alpha")
    for headers, expected in ((ravi, 404), ({}, 401)):
        assert (
            client.get(f"{url}/assessments/preview", headers=headers).status_code
            == expected
        )
        assert (
            client.post(f"{url}/assessments", headers=headers, json={}).status_code
            == expected
        )


def test_shuffling_moves_the_answer_with_its_text():
    question = Question(
        id=7,
        question_type="mcq",
        options=[{"key": k, "text": f"text {k}"} for k in "ABCD"],
        correct_answer="B",
    )
    letters = Counter()
    for assessment_id in range(400):
        options, answer = _shuffle_options(question, assessment_id)
        assert [o["key"] for o in options] == list("ABCD")
        assert {o["text"] for o in options} == {f"text {k}" for k in "ABCD"}
        assert next(o["text"] for o in options if o["key"] == answer) == "text B"
        letters[answer] += 1
    # Each letter is right about a quarter of the time.
    assert all(60 <= letters[key] <= 140 for key in "ABCD")
    # The bank itself is untouched, and the order can be reproduced.
    assert [o["text"] for o in question.options] == [f"text {k}" for k in "ABCD"]
    assert _shuffle_options(question, 5) == _shuffle_options(question, 5)


def test_track_assessments_are_shuffled_too(client: TestClient, db_session: Session):
    seed_assessment_catalog(db_session)
    headers = _login(client)
    field = client.get("/career-fields", headers=headers).json()[0]
    path = client.get(
        f"/career-fields/{field['id']}/technology-paths", headers=headers
    ).json()[0]
    started = client.post(
        "/assessments",
        headers=headers,
        json={
            "career_field_id": field["id"],
            "technology_path_id": path["id"],
            "question_count": 12,
        },
    )
    assert started.status_code == 201
    assert started.json()["focus_label"] is None

    changed = 0
    for snapshot in db_session.query(AssessmentQuestion):
        question = db_session.get(Question, snapshot.question_id)
        if question.question_type != "mcq":
            assert snapshot.correct_answer_snapshot == question.correct_answer
            continue
        shown = {o["key"]: o["text"] for o in snapshot.options_snapshot}
        original = {o["key"]: o["text"] for o in question.options}
        assert shown[snapshot.correct_answer_snapshot] == original[
            question.correct_answer
        ]
        changed += shown != original
    assert changed


def test_first_assessment_and_retake_are_equally_hard(
    client: TestClient, db_session: Session
):
    """Otherwise a student who improved could still score lower."""
    seed_assessment_catalog(db_session)
    headers = _login(client)
    url = _opportunity(client, headers)
    _add(client, headers, url, "Docker")

    for _ in range(2):
        started = _start(client, headers, url)
        assert sorted(q["difficulty"] for q in started["questions"]) == [
            "advanced",
            "beginner",
            "intermediate",
        ]
        answers = [
            {"assessment_question_id": q["id"], "submitted_answer": "wrong"}
            for q in started["questions"]
        ]
        submitted = client.post(
            f"/assessments/{started['id']}/submit",
            headers=headers,
            json={"answers": answers},
        )
        assert submitted.status_code == 200


def test_student_who_failed_everything_can_still_prove_improvement(
    client: TestClient, db_session: Session, catalog: dict
):
    """Nine questions per skill are the least that always make this possible."""
    headers = _login(client)
    url = _opportunity(client, headers)
    _add_skill(db_session, "Delta", questions=9)
    db_session.commit()
    _add(client, headers, url, "Delta")

    statuses, left = [], []
    for answer in ("wrong 1", "right", "right"):
        left.append(_preview(client, headers, url)["skills"][0]["new_questions_left"])
        _submit(client, headers, _start(client, headers, url), answer)
        report = client.get(f"{url}/gap-report", headers=headers).json()
        statuses.append(report["items"][0]["status"])

    assert left == [9, 6, 3]
    assert statuses == ["gap", "gap", "met"]
