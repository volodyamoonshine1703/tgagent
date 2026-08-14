from datetime import datetime, timedelta, timezone

from db.database import Database


def test_reminder_roundtrip(tmp_path):
    db = Database(str(tmp_path / 'runtime.sqlite3'))
    uid = db.upsert_user_sync(123)
    db.add_reminder_sync(uid, 777, 'test reminder', '2020-01-01T00:00:00+00:00')
    due = db.due_reminders_sync(datetime.now(timezone.utc).isoformat())
    assert len(due) == 1
    assert due[0]['text'] == 'test reminder'
    db.mark_reminder_sent_sync(due[0]['id'])
    assert db.due_reminders_sync(datetime.now(timezone.utc).isoformat()) == []
