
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
    if value.tzinfo is not None:
        return value.astimezone(timezone.utc).replace(tzinfo=None)
    return value


def calculate_late_days(submitted_at, due_at):
    if submitted_at <= due_at:
        return 0
    return math.ceil(
        (submitted_at - due_at).total_seconds() / 86400
    )


def calculate_adjusted_score(score, possible, submitted_at, due_at):
    days = calculate_late_days(submitted_at, due_at)
    penalty = min(
        days * LATE_PENALTY_PER_DAY,
        MAX_LATE_PENALTY
    )
    return max(0.0, float(score) - possible * penalty)


def main():
    cutoff = db_time(EXPORT_TIME)
    con = duckdb.connect(DB_PATH, read_only=True)

    students = con.execute("""
        SELECT s.student_id, s.name
        FROM students s
        JOIN enrollments e ON e.student_id = s.student_id
        WHERE e.status = 'active'
        ORDER BY s.student_id
    """).fetchall()

    assessments = con.execute("""
        SELECT assessment_id, title, category, due_at, points_possible
        FROM assessments
        WHERE due_at <= ?
        ORDER BY due_at
    """, [cutoff]).fetchall()

    questions = con.execute("""
        SELECT question_id, assessment_id, points
        FROM questions
    """).fetchall()

    responses = con.execute("""
        SELECT
            student_id, question_id, score,
            submitted_at, graded_at, response_id
        FROM responses
    """).fetchall()

    submissions = con.execute("""
        SELECT
            student_id, assessment_id, submitted_at,
            score, graded_at, submission_id
        FROM assignment_submissions
    """).fetchall()

    con.close()

    # Select latest response version independently.
    latest = {}

    for row in responses:
        student_id, question_id, score, submitted_at, graded_at, response_id = row
        key = (student_id, question_id)

        sort_key = (
            graded_at is not None,
            graded_at or datetime.min,
            submitted_at or datetime.min,
            response_id
        )

        if key not in latest or sort_key > latest[key][0]:
            latest[key] = (sort_key, row)

    latest = {key: value[1] for key, value in latest.items()}

    questions_by_assessment = defaultdict(list)
    for question_id, assessment_id, points in questions:
        questions_by_assessment[assessment_id].append(
            (question_id, points)
        )

    # Detect duplicate assignment submissions before calculating.
    submission_groups = defaultdict(list)
    for row in submissions:
        submission_groups[(row[0], row[1])].append(row)

    duplicates = {
        key: values
        for key, values in submission_groups.items()
        if len(values) > 1
    }

    if duplicates:
        print("ERROR: Duplicate assignment submissions found:")
        for key, values in duplicates.items():
            print(key, [row[5] for row in values])
        print("Resolve the duplicate policy before numerical verification.")
        return

    assignment_lookup = {
        (row[0], row[1]): row
        for row in submissions
    }

    independently_calculated = {}

    for student_id, student_name in students:
        item_results = []

        for assessment_id, title, category, due_at, possible in assessments:
            category = category.lower()
            possible = float(possible)

            if category in ("quiz", "midterm"):
                expected = questions_by_assessment.get(
                    assessment_id, []
                )

                selected = []
                missing = []
                ungraded = []
                timestamps = set()

                for question_id, question_points in expected:
                    response = latest.get((student_id, question_id))

                    if response is None:
                        missing.append(question_id)
                        continue

                    selected.append(response)

                    if response[3] is not None:
                        timestamps.add(response[3])

                    if response[2] is None or response[4] is None:
                        ungraded.append(question_id)

                if not selected:
                    status = "ZERO_NO_SUBMISSION"
                    earned = 0.0

                elif missing or ungraded:
                    status = "EXCLUDED_INCOMPLETE"
                    earned = 0.0

                elif len(timestamps) != 1:
                    status = "EXCLUDED_TIMESTAMP_AMBIGUITY"
                    earned = 0.0

                else:
                    raw_score = sum(float(row[2]) for row in selected)
                    submitted_at = next(iter(timestamps))
                    earned = calculate_adjusted_score(
                        raw_score, possible, submitted_at, due_at
                    )
                    status = "COUNTED"

            elif category == "assignment":
                submission = assignment_lookup.get(
                    (student_id, assessment_id)
                )

                if submission is None:
                    status = "ZERO_NO_SUBMISSION"
                    earned = 0.0

                else:
                    submitted_at = submission[2]
                    score = submission[3]
                    graded_at = submission[4]

                    if score is None or graded_at is None:
                        status = "EXCLUDED_UNGRADED"
                        earned = 0.0
                    else:
                        earned = calculate_adjusted_score(
                            score, possible, submitted_at, due_at
                        )
                        status = "COUNTED"

            else:
                status = "EXCLUDED_UNKNOWN_CATEGORY"
                earned = 0.0

            item_results.append({
                "assessment_id": assessment_id,
                "category": category,
                "possible": possible,
                "earned": earned,
                "status": status,
                "dropped": False
            })

        # Drop lowest eligible quiz.
        eligible_quizzes = [
            item for item in item_results
            if item["category"] == "quiz"
            and item["status"] in (
                "COUNTED", "ZERO_NO_SUBMISSION"
            )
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

        # Calculate category percentages.
        totals = defaultdict(
            lambda: {"earned": 0.0, "possible": 0.0}
        )

        for item in item_results:
            if item["status"] not in (
                "COUNTED", "ZERO_NO_SUBMISSION"
            ):
                continue

            if item["dropped"]:
                continue

            totals[item["category"]]["earned"] += item["earned"]
            totals[item["category"]]["possible"] += item["possible"]

        percentages = {}

        for category, values in totals.items():
            if values["possible"] > 0:
                percentages[category] = (
                    values["earned"] / values["possible"]
                ) * 100

        available = [
            category for category in percentages
            if category in CATEGORY_WEIGHTS
        ]

        if available:
            weight_total = sum(
                CATEGORY_WEIGHTS[category]
                for category in available
            )

            final_grade = sum(
                percentages[category] * CATEGORY_WEIGHTS[category]
                for category in available
            ) / weight_total
        else:
            final_grade = None

        independently_calculated[student_id] = {
            "name": student_name,
            "grade": final_grade,
            "categories": percentages
        }

    # Compare independent calculations with existing CSV.
    with open("grades.csv", newline="", encoding="utf-8") as f:
        exported = {
            row["student_id"]: row
            for row in csv.DictReader(f)
        }

    print("\n========== NUMERICAL GRADE RECONCILIATION ==========")
    print("Independently calculated students:", len(independently_calculated))
    print("Exported students:", len(exported))

    mismatches = []

    for student_id, result in independently_calculated.items():
        row = exported.get(student_id)

        if row is None:
            mismatches.append((student_id, "Missing from grades.csv"))
            continue

        expected_grade = result["grade"]

        if expected_grade is None:
            mismatches.append((student_id, "No independently calculated grade"))
            continue

        actual_grade = float(row["current_grade"])
        expected_grade = round(expected_grade, 2)

        if abs(actual_grade - expected_grade) > 0.01:
            mismatches.append((
                student_id,
                "Overall grade mismatch",
                expected_grade,
                actual_grade
            ))

        for category, csv_column in [
            ("quiz", "quiz_percentage"),
            ("assignment", "assignment_percentage"),
            ("midterm", "midterm_percentage")
        ]:
            expected_category = result["categories"].get(category)
            actual_category = row[csv_column]

            if expected_category is None:
                if actual_category.strip() != "":
                    mismatches.append((
                        student_id, category,
                        "Expected blank", actual_category
                    ))
            elif (
                actual_category.strip() == ""
                or abs(
                    round(expected_category, 2)
                    - float(actual_category)
                ) > 0.01
            ):
                mismatches.append((
                    student_id,
                    category,
                    round(expected_category, 2),
                    actual_category
                ))

    if len(exported) != len(independently_calculated):
        mismatches.append((
            "EXPORT",
            "Student count mismatch",
            len(independently_calculated),
            len(exported)
        ))

    if mismatches:
        print("\nMISMATCHES FOUND:")
        for mismatch in mismatches:
            print(mismatch)
        print("\nRESULT: REVIEW REQUIRED")
    else:
        print("\nAll overall grades match.")
        print("All category percentages match.")
        print("RESULT: PASS")

    print("\nExisting grades.csv was only read, not modified.")


if __name__ == "__main__":
    main()
