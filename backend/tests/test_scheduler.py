from datetime import UTC, datetime

from backend.app.models import ReviewRating
from backend.app.services.scheduler import FSRSReviewScheduler


def test_fsrs_round_trip_and_review() -> None:
    scheduler = FSRSReviewScheduler()
    state, due = scheduler.new_card()
    now = datetime.now(UTC)
    assert due.tzinfo is not None

    result = scheduler.review(
        state,
        ReviewRating.good,
        desired_retention=0.9,
        review_time=now,
    )
    assert result.due_at > now
    assert '"due"' in result.state_json
    assert '"rating": 3' in result.review_log_json

