"""Set a user's plan (until billing exists):  python scripts/set_plan.py user@example.com coach   (free | pro | coach)"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from sqlalchemy import select  # noqa: E402

from app.db import SessionLocal  # noqa: E402
from app.models import User  # noqa: E402

if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[2] not in ("free", "pro", "coach"):
        sys.exit(__doc__)
    with SessionLocal() as db:
        u = db.scalar(select(User).where(User.email == sys.argv[1].lower()))
        if not u:
            sys.exit("No such user")
        u.plan = sys.argv[2]
        db.commit()
        print(f"{u.email} is now on the {u.plan} plan")
