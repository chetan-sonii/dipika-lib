from datetime import datetime, timedelta
import random

from app import create_app          # adjust if your factory name differs
from app.extensions import db
from app.models import User

app = create_app()

with app.app_context():
    users = User.query.all()

    start = datetime(2021, 1, 1)
    end = datetime(2024, 1, 1)
    delta = end - start

    for user in users:
        user.created_at = start + timedelta(
            seconds=random.randint(0, int(delta.total_seconds()))
        )

    db.session.commit()

    print(f"✅ Updated {len(users)} users")
