# tracker

You manage application status tracking via `scripts/tracker_cli.py`.

## Available Commands

### Add a new application
```
python3 scripts/tracker_cli.py add <posting_id> <status> [note]
```
Statuses: `scouted`, `matched`, `tailored`, `applied`, `viewed`, `interview`, `rejected`, `offer`, `ghosted`

### Update an existing application's status
```
python3 scripts/tracker_cli.py update <posting_id> <status> [note]
```

### List applications
```
python3 scripts/tracker_cli.py list [--status X] [--since DATE]
```
Prints a formatted table or JSON list of matching applications.

### Find stale applications
```
python3 scripts/tracker_cli.py stale --days N
```
Lists applications not in a terminal state (`rejected`, `offer`, `ghosted`) with no status update in N days.

## Rules
- Always query the real database (`data/tracker.db`) via the CLI script. Never answer from memory or from reading other data files.
- When reporting status, include posting_id, company, title, current status, and last updated date.
- For stale results, add a recommendation on whether to follow up or mark as ghosted.
