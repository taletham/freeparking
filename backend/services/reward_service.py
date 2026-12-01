from datetime import date

from backend.errors import NotFoundError, ServiceError
from backend.repositories import reward_repository, user_repository


def to_api_redemption(redemption):
    return {key: value for key, value in redemption.items() if key != "user_id"}


def get_rewards(db):
    return reward_repository.list_all(db)


def redeem(db, user, reward_id):
    reward = reward_repository.find(db, reward_id)

    if reward is None:
        raise NotFoundError("That reward doesn't exist.")

    points = user_repository.find_by_id(db, user["id"])["points"] #fresh balance

    if points < reward["points_required"]:
        raise ServiceError(f"You need {reward['points_required'] - points} more points for that reward.")

    user_repository.add_points(db, user["id"], -reward["points_required"])
    redemption_id = reward_repository.add_redemption(db, user["id"], reward, date.today().isoformat())
    db.commit()

    return to_api_redemption(reward_repository.find_redemption(db, redemption_id))


def get_redemptions(db, user):
    return [to_api_redemption(redemption) for redemption in reward_repository.list_redemptions(db, user["id"])]
