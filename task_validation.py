"""Validation of task fields arriving through the REST API."""
import math
from datetime import date, datetime

from models import Team, db

VALID_STATUSES = ('status-notstarted', 'status-inprogress', 'status-delayed', 'status-done')
VALID_PRIORITIES = ('high', 'medium', 'low', 'none')


class TaskValidationError(ValueError):
    """Raised with a user-facing (Hebrew) message when a task field is invalid."""


def _parse_date(value, label):
    if value is None or value == '':
        return None
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.strip()).date() if value.strip() else None
        except ValueError:
            pass
    raise TaskValidationError(f'{label} אינו תקין')


def _parse_hours(value):
    if value is None or value == '':
        return None
    try:
        hours = float(value) if not isinstance(value, bool) else math.nan
    except (TypeError, ValueError):
        hours = math.nan
    if not math.isfinite(hours) or hours < 0:
        raise TaskValidationError('שעות משוערות חייבות להיות מספר חיובי או 0')
    return hours


def _parse_members(value):
    if value is None:
        return ''
    if not isinstance(value, list) or not all(isinstance(m, str) for m in value):
        raise TaskValidationError('רשימת חברי הצוות אינה תקינה')
    return ','.join(m.strip() for m in value if m.strip())


def _parse_team_id(value):
    if value is None or value == '':
        return None
    try:
        team_id = int(value)
    except (TypeError, ValueError):
        team_id = None
    if team_id is None or db.session.get(Team, team_id) is None:
        raise TaskValidationError('הצוות שנבחר לא קיים')
    return team_id


def clean_task_fields(data):
    """Validate the task fields present in `data` and return them as model values.

    Fields missing from `data` are missing from the result, so partial updates stay partial.
    """
    if not isinstance(data, dict):
        raise TaskValidationError('הבקשה אינה תקינה')
    clean = {}
    if 'task' in data:
        name = data['task']
        if not isinstance(name, str) or not name.strip():
            raise TaskValidationError('נא להזין שם משימה')
        clean['task'] = name.strip()
    if 'status' in data:
        clean['status'] = data['status'] or 'status-notstarted'
        if clean['status'] not in VALID_STATUSES:
            raise TaskValidationError('הסטטוס שנבחר לא קיים')
    if 'priority' in data:
        clean['priority'] = data['priority'] or 'none'
        if clean['priority'] not in VALID_PRIORITIES:
            raise TaskValidationError('העדיפות שנבחרה לא קיימת')
    if 'notes' in data:
        if data['notes'] is not None and not isinstance(data['notes'], str):
            raise TaskValidationError('ההערות אינן תקינות')
        clean['notes'] = data['notes'] or ''
    if 'members' in data:
        clean['members'] = _parse_members(data['members'])
    if 'team_id' in data:
        clean['team_id'] = _parse_team_id(data['team_id'])
    if 'start_date' in data:
        clean['start_date'] = _parse_date(data['start_date'], 'תאריך ההתחלה')
    if 'end_date' in data:
        clean['end_date'] = _parse_date(data['end_date'], 'תאריך הסיום')
    if 'estimated_hours' in data:
        clean['estimated_hours'] = _parse_hours(data['estimated_hours'])
    return clean


def ensure_date_order(start: date | None, end: date | None):
    if start and end and start > end:
        raise TaskValidationError('תאריך ההתחלה לא יכול להיות מאוחר מתאריך הסיום')
