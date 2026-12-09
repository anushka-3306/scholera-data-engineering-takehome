
from datetime import datetime, timezone

EXPORT_TIME = datetime(
    2026, 11, 20, 12, 0,
    tzinfo=timezone.utc
)

CATEGORY_WEIGHTS = {
    "quiz": 0.30,
    "assignment": 0.40,
    "midterm": 0.30
}

LATE_PENALTY_PER_DAY = 0.10
MAX_LATE_PENALTY = 0.50

DROP_LOWEST_QUIZ = True
MIN_QUIZZES_TO_DROP = 2
