import argparse
import json

from .db import initialize, transaction


def main():
    parser = argparse.ArgumentParser(description="Экспорт заявок и обращений в JSON Lines")
    parser.add_argument("kind", choices=["investment", "place_report", "review_complaint", "copyright"])
    args = parser.parse_args()
    initialize()
    with transaction() as db:
        for row in db.execute(
            """SELECT submissions.*, users.email FROM submissions LEFT JOIN users ON users.id = submissions.user_id
            WHERE kind = ? ORDER BY submissions.id""", (args.kind,)
        ):
            record = dict(row)
            record["payload"] = json.loads(record["payload"])
            print(json.dumps(record, ensure_ascii=False))


if __name__ == "__main__":
    main()
