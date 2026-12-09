
import csv
import math
import duckdb
from collections import defaultdict
from datetime import datetime, timezone

from config import (
    EXPORT_TIME,
    CATEGORY_WEIGHTS,
    LATE_PENALTY_PER_DAY,
    MAX_LATE_PENALTY,
    DROP_LOWEST_QUIZ,
    MIN_QUIZZES_TO_DROP,
)

DB_PATH = "data/gradebook.duckdb"


def db_time(value):
    """Convert configured timezone-aware export time to DB's naive UTC format."""
    if value.tzinfo is not None:
        return value.astimezone(timezone.utc).replace(tzinfo=None)
    return value


def late_days(submitted_at, due_at):
    """Any part of a late day counts as one full day."""
    if submitted_at <= due_at:
        return 0

    seconds_late = (submitted_at - due_at).total_seconds()
    return math.ceil(seconds_late / 86400)


def calculate_penalty(submitted_at, due_at):
    days = late_days(submitted_at, due_at)
    fraction = min(
        days * LATE_PENALTY_PER_DAY,
        MAX_LATE_PENALTY
    )
    return days, fraction


def main():
    export_time = db_time(EXPORT_TIME)
    con = duckdb.connect(DB_PATH, read_only=True)

    # --------------------------------------------------
    # 1. Load active students
    # --------------------------------------------------
    students = con.execute("""
        SELECT s.student_id, s.name
        FROM students s
        JOIN enrollments e ON e.student_id = s.student_id
        WHERE e.status = 'active'
        ORDER BY s.student_id
    """).fetchall()

    # --------------------------------------------------
    # 2. Load assessments and their questions
    # --------------------------------------------------
    assessments = con.execute("""
        SELECT assessment_id, title, category,
               due_at, points_possible
        FROM assessments
        ORDER BY due_at
    """).fetchall()

    questions = con.execute("""
        SELECT q.question_id, q.assessment_id, q.points
        FROM questions q
    """).fetchall()

    questions_by_assessment = defaultdict(list)
    for question_id, assessment_id, points in questions:
        questions_by_assessment[assessment_id].append(
            (question_id, points)
        )

    # --------------------------------------------------
    # 3. Load responses and select latest version
    # --------------------------------------------------
    response_rows = con.execute("""
        SELECT
            student_id,
            question_id,
            score,
            submitted_at,
            graded_at,
            response_id
        FROM responses
    """).fetchall()

    latest_responses = {}

    for row in response_rows:
        student_id, question_id, score, submitted_at, graded_at, response_id = row

        key = (student_id, question_id)

        # Prefer the latest graded version. Use timestamps and
        # response_id as deterministic tie-breakers.
        sort_key = (
            graded_at is not None,
            graded_at or datetime.min,
            submitted_at or datetime.min,
            response_id
        )

        if key not in latest_responses:
            latest_responses[key] = (sort_key, row)
        elif sort_key > latest_responses[key][0]:
            latest_responses[key] = (sort_key, row)

    latest_responses = {
        key: value[1]
        for key, value in latest_responses.items()
    }

    # --------------------------------------------------
    # 4. Load assignment submissions
    # --------------------------------------------------
    assignment_rows = con.execute("""
        SELECT
            student_id,
            assessment_id,
            submitted_at,
            score,
            graded_at,
            submission_id
        FROM assignment_submissions
    """).fetchall()

    assignments = {
        (row[0], row[1]): row
        for row in assignment_rows
    }

    con.close()

    # --------------------------------------------------
    # 5. Calculate each student's assessment results
    # --------------------------------------------------
    audit_rows = []
    student_results = {}

    for student_id, student_name in students:
        item_results = []

        for assessment in assessments:
            assessment_id, title, category, due_at, possible = assessment
            category = category.lower()

            # Ignore assessments that were not due at export time.
            if due_at > export_time:
                continue

            result = {
                "student_id": student_id,
                "assessment_id": assessment_id,
                "title": title,
                "category": category,
                "possible": float(possible),
                "earned": 0.0,
                "status": "",
                "late_days": 0,
                "penalty_fraction": 0.0,
                "dropped": False,
                "source_ids": "",
            }

            # ------------------------------------------
            # Quiz and midterm: question-based scoring
            # ------------------------------------------
            if category in ("quiz", "midterm"):
                expected_questions = questions_by_assessment.get(
                    assessment_id, []
                )

                selected = []
                missing = []
                ungraded = []
                timestamps = set()

                for question_id, question_points in expected_questions:
                    response = latest_responses.get(
                        (student_id, question_id)
                    )

                    if response is None:
                        missing.append(question_id)
                        continue

                    (
                        _, _, score, submitted_at,
                        graded_at, response_id
                    ) = response

                    selected.append(response_id)

                    if submitted_at is not None:
                        timestamps.add(submitted_at)

                    if score is None or graded_at is None:
                        ungraded.append(question_id)

                # No response at all: past-due non-submission.
                if not selected:
                    result["status"] = "ZERO_NO_SUBMISSION"

                # Partial or incomplete submission:
                # do not treat missing/ungraded parts as zero.
                elif missing or ungraded:
                    result["status"] = "EXCLUDED_INCOMPLETE"
                    result["source_ids"] = ";".join(selected)

                elif len(timestamps) != 1:
                    # Timestamp ambiguity should be investigated,
                    # not silently used for a late penalty.
                    result["status"] = "EXCLUDED_TIMESTAMP_AMBIGUITY"
                    result["source_ids"] = ";".join(selected)

                else:
                    raw_score = 0.0

                    for question_id, _ in expected_questions:
                        response = latest_responses[
                            (student_id, question_id)
                        ]
                        raw_score += float(response[2])

                    submitted_at = next(iter(timestamps))
                    days, penalty_fraction = calculate_penalty(
                        submitted_at, due_at
                    )

                    penalty_points = possible * penalty_fraction

                    result["earned"] = max(
                        0.0, raw_score - penalty_points
                    )
                    result["late_days"] = days
                    result["penalty_fraction"] = penalty_fraction
                    result["status"] = "COUNTED"
                    result["source_ids"] = ";".join(selected)

            # ------------------------------------------
            # Assignment: submission-based scoring
            # ------------------------------------------
            elif category == "assignment":
                submission = assignments.get(
                    (student_id, assessment_id)
                )

                if submission is None:
                    result["status"] = "ZERO_NO_SUBMISSION"

                else:
                    (
                        _, _, submitted_at, score,
                        graded_at, submission_id
                    ) = submission

                    result["source_ids"] = submission_id

                    if score is None or graded_at is None:
                        result["status"] = "EXCLUDED_UNGRADED"

                    else:
                        days, penalty_fraction = calculate_penalty(
                            submitted_at, due_at
                        )

                        penalty_points = possible * penalty_fraction

                        result["earned"] = max(
                            0.0, float(score) - penalty_points
                        )
                        result["late_days"] = days
                        result["penalty_fraction"] = penalty_fraction
                        result["status"] = "COUNTED"

            else:
                result["status"] = "EXCLUDED_UNKNOWN_CATEGORY"

            item_results.append(result)
            audit_rows.append(result.copy())

        # ----------------------------------------------
        # 6. Drop the lowest eligible quiz
        # ----------------------------------------------
        eligible_quizzes = [
            item for item in item_results
            if item["category"] == "quiz"
            and item["status"] in ("COUNTED", "ZERO_NO_SUBMISSION")
        ]

        if (
            DROP_LOWEST_QUIZ
            and len(eligible_quizzes) >= MIN_QUIZZES_TO_DROP
        ):
            lowest = min(
                eligible_quizzes,
                key=lambda item: (
                    item["earned"] / item["possible"]
                    if item["possible"] else 0,
                    item["assessment_id"]
                )
            )
            lowest["dropped"] = True

            # Also update the corresponding audit record.
            for audit in audit_rows:
                if (
                    audit["student_id"] == student_id
                    and audit["assessment_id"] == lowest["assessment_id"]
                ):
                    audit["dropped"] = True

        # ----------------------------------------------
        # 7. Calculate category percentages
        # ----------------------------------------------
        category_totals = defaultdict(
            lambda: {"earned": 0.0, "possible": 0.0}
        )

        for item in item_results:
            if item["status"] not in (
                "COUNTED", "ZERO_NO_SUBMISSION"
            ):
                continue

            if item["dropped"]:
                continue

            totals = category_totals[item["category"]]
            totals["earned"] += item["earned"]
            totals["possible"] += item["possible"]

        category_percentages = {}

        for category, totals in category_totals.items():
            if totals["possible"] > 0:
                category_percentages[category] = (
                    totals["earned"] / totals["possible"]
                ) * 100

        # ----------------------------------------------
        # 8. Weighted grade with normalized weights
        # ----------------------------------------------
        available_categories = [
            category
            for category in category_percentages
            if category in CATEGORY_WEIGHTS
        ]

        if available_categories:
            total_weight = sum(
                CATEGORY_WEIGHTS[c]
                for c in available_categories
            )

            final_grade = sum(
                category_percentages[c] * CATEGORY_WEIGHTS[c]
                for c in available_categories
            ) / total_weight

        else:
            final_grade = None

        student_results[student_id] = {
            "student_name": student_name,
            "grade": final_grade,
            "categories": category_percentages,
            "items": item_results,
        }

    # --------------------------------------------------
    # 9. Export grades.csv
    # --------------------------------------------------
    with open("grades.csv", "w", newline="", encoding="utf-8") as file:
        columns = [
            "student_id",
            "student_name",
            "current_grade",
            "quiz_percentage",
            "assignment_percentage",
            "midterm_percentage",
            "counted_assessments",
            "dropped_quiz",
            "zero_assessments",
            "excluded_assessments",
            "export_time_utc",
        ]

        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()

        for student_id, result in student_results.items():
            items = result["items"]

            def assessment_ids(predicate):
                return ";".join(
                    item["assessment_id"]
                    for item in items if predicate(item)
                )

            categories = result["categories"]

            writer.writerow({
                "student_id": student_id,
                "student_name": result["student_name"],
                "current_grade": (
                    round(result["grade"], 2)
                    if result["grade"] is not None else ""
                ),
                "quiz_percentage": round(categories["quiz"], 2)
                    if "quiz" in categories else "",
                "assignment_percentage": round(categories["assignment"], 2)
                    if "assignment" in categories else "",
                "midterm_percentage": round(categories["midterm"], 2)
                    if "midterm" in categories else "",
                "counted_assessments": assessment_ids(
                    lambda x: x["status"] in (
                        "COUNTED", "ZERO_NO_SUBMISSION"
                    ) and not x["dropped"]
                ),
                "dropped_quiz": assessment_ids(
                    lambda x: x["dropped"]
                ),
                "zero_assessments": assessment_ids(
                    lambda x: x["status"] == "ZERO_NO_SUBMISSION"
                ),
                "excluded_assessments": assessment_ids(
                    lambda x: x["status"].startswith("EXCLUDED")
                ),
                "export_time_utc": EXPORT_TIME.isoformat(),
            })

    # --------------------------------------------------
    # 10. Export item-level audit trail
    # --------------------------------------------------
    with open("grade_audit.csv", "w", newline="", encoding="utf-8") as file:
        columns = [
            "student_id",
            "assessment_id",
            "title",
            "category",
            "possible",
            "earned",
            "status",
            "late_days",
            "penalty_fraction",
            "dropped",
            "source_ids",
        ]

        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()

        for item in audit_rows:
            writer.writerow({
                **item,
                "earned": round(item["earned"], 2),
                "penalty_fraction": round(
                    item["penalty_fraction"], 4
                ),
            })

    print(f"Active students processed: {len(student_results)}")
    print(f"Assessment audit rows: {len(audit_rows)}")
    print("Created grades.csv")
    print("Created grade_audit.csv")


if __name__ == "__main__":
    main()
