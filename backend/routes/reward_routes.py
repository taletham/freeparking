from fastapi import APIRouter, Depends

from backend.dependencies import current_user, get_db
from backend.services import reward_service

router = APIRouter(prefix="/rewards", tags=["rewards"])


@router.get("")
def get_rewards(db=Depends(get_db)):
    """All rewards, cheapest first."""
    return reward_service.get_rewards(db)


@router.post("/{reward_id}/redeem")
def redeem_reward(reward_id: int, db=Depends(get_db), user=Depends(current_user)):
    return reward_service.redeem(db, user, reward_id)
