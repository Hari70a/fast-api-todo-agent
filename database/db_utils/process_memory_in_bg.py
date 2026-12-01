
from LLM.client import client, MODEL
from database.db_engine import SessionLocal
from database.db_utils.process_memory import process_memory


def process_memory_in_background(
    user_id: int,
    user_message: str,
):
    db = SessionLocal()

    try:
        process_memory(
            db=db,
            client=client,
            model=MODEL,
            user_id=user_id,
            user_message=user_message,
        )

        db.commit()

    except Exception as exc:
        db.rollback()
        print(f"Background memory extraction failed: {exc}")

    finally:
        db.close()