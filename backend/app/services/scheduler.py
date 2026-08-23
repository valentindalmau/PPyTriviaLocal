from dataclasses import dataclass
from datetime import UTC, datetime

from fsrs import Card as FSRSCard
from fsrs import Rating as FSRSRating
from fsrs import Scheduler

from backend.app.models import ReviewRating

RATING_MAP = {
    ReviewRating.again: FSRSRating.Again,
    ReviewRating.hard: FSRSRating.Hard,
    ReviewRating.good: FSRSRating.Good,
    ReviewRating.easy: FSRSRating.Easy,
}


@dataclass(frozen=True)
class ScheduleResult:
    state_json: str
    review_log_json: str
    due_at: datetime


class FSRSReviewScheduler:
    def new_card(self) -> tuple[str, datetime]:
        card = FSRSCard()
        return card.to_json(), card.due

    def review(
        self,
        card_json: str,
        rating: ReviewRating,
        *,
        desired_retention: float,
        review_time: datetime | None = None,
    ) -> ScheduleResult:
        scheduler = Scheduler(desired_retention=desired_retention)
        card = FSRSCard.from_json(card_json)
        now = review_time or datetime.now(UTC)
        if now.tzinfo is None:
            now = now.replace(tzinfo=UTC)
        updated_card, review_log = scheduler.review_card(
            card, RATING_MAP[rating], review_datetime=now
        )
        return ScheduleResult(
            state_json=updated_card.to_json(),
            review_log_json=review_log.to_json(),
            due_at=updated_card.due,
        )

    def retrievability(self, card_json: str, *, desired_retention: float) -> float:
        scheduler = Scheduler(desired_retention=desired_retention)
        return float(scheduler.get_card_retrievability(FSRSCard.from_json(card_json)))
