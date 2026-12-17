# Offline phone app — design

## Intent
The phone app ("New day") must work with no internet. Everything you can do on
the phone today keeps working offline, is saved on the phone at once, and is sent
to Supabase when the connection returns. The desktop keeps reading Supabase as
now and sees phone changes on its next refresh (≤ 60 s).

## Goals
- Every phone screen reads from a local copy: tasks, planner, diary, thoughts,
  money, pages/work logs, ibadah, points total.
- Every phone action works offline: add/finish/untick/delete tasks, add/tick/delete
  plans, write diary, add/delete thoughts, add/delete money, log pages/work,
  count ibadah.
- Points show immediately on the phone and reach Supabase later, counted once.
- A small status note: "Offline · N changes waiting" while anything is unsent.

## Non-goals
- Desktop offline (stays online-only, retries as today).
- Editing existing items (the phone has no edit screens today; not added).
- Calendar / study / routine on the phone.
- Real-time push from desktop to phone (phone pulls on open/resume/refresh/sync).

## Anti-goals (failure even if it "works")
- Points counted twice (retry after a lost reply, or phone + desktop both finishing).
- A change made offline silently lost.
- Duplicate rows after a retried insert.
- Sign-out throwing away unsent changes without warning.

## Approaches considered
1. **Local database + outbox, built into the app** — chosen. No new service; all
   sync rules are ours. Most code.
2. PowerSync (hosted sync service for Supabase) — less sync code, but a new
   account/service, and conflict rules still hand-written.
3. Read-only cache — doesn't allow offline writes; rejected.

## How it works

### Local store (phone)
- `sqflite` database mirroring the server columns the phone uses, for: `tasks`,
  `planner_items`, `diary_entries`, `thoughts`, `money_log`, `book_pages_log`,
  `work_log`, `ibadah_definitions`, `ibadah_progress`, `score`.
- An `outbox` table: `seq` (order), `op_id` (random 128-bit hex, made on the
  phone), `type`, `tbl`, `row_id`, `payload` (JSON), `created_at`.
- Pages never call Supabase directly any more; they call a local repository that
  (1) changes the local row, (2) appends an outbox op, (3) asks the sync engine
  to run. Pages re-read local data after every change, so the UI is instant.

### IDs for rows made offline
- New local rows get a temporary negative id (-1, -2, …).
- Every inserted row also carries `client_id` (= the op_id of its insert).
  Server tables gain a nullable `client_id TEXT UNIQUE`; desktop rows keep NULL.
- Pushing an insert = upsert on `client_id` (ignore duplicate) then read back the
  real id by `client_id` → a retried insert can never duplicate.
- After the real id is known, the local row and every later outbox op that
  points at the temporary id are rewritten to the real id.

### Operations and their server side
| Phone action | Outbox op | Server effect |
|---|---|---|
| add task / plan / diary / thought / money / pages / work | `insert` | upsert by `client_id` |
| delete any of those | `delete` | delete by id (missing row = fine) |
| finish task | `finish_task` (points) | RPC `finish_task(op, id, points, day)`: sets `completed=1` only if it was 0, and awards only then |
| untick task | `set` completed=0 | plain update |
| tick plan | `tick_plan` (+100) | RPC `tick_plan(op, id, points, day)`: same pattern on `planner_items.done` |
| untick plan | `set` done=0 | plain update |
| log pages / work | `insert` + `award` | insert, then RPC `award_points_once(op, amount, day)` |
| diary | `insert` + `award` | same |
| ibadah taps | `ibadah_add` | RPC `add_ibadah_progress_once(op, ibadah, day, amount)` |

- Every points-carrying RPC first records `op_id` in a new `applied_ops` table
  (primary key); if it is already there the call does nothing. So retries never
  double-count. All in one transaction per call.
- Deleting a row whose insert hasn't been sent yet just removes both ops from the
  outbox (nothing goes to the server).

### Clash rules (phone offline while the desktop changes things)
- Finish is "only if not finished yet": if the desktop already finished the task,
  the phone's finish does nothing on the server and its points are not counted
  (the phone's total corrects itself on the next download).
- Delete beats everything: an op on a row that no longer exists is a no-op.
- Ibadah counts add up (server caps at the target, awards once).
- Money, diary, thoughts, pages, work: add/delete only → no clashes.
- Untick: applied as sent (it is a deliberate action and the later one).

### Sync engine
- Runs: app start, app resume, right after any local change, every 30 s while
  the outbox is not empty, and on pull-to-refresh.
- **Push**: send outbox ops oldest first; remove each after the server confirms.
  Stop at the first network error (try again later). A server *rejection* (e.g.
  permission) keeps the op and shows the error in the status note — never drops
  data silently.
- **Pull**: only when the outbox is empty. Downloads the full tables (all rows;
  money/diary paged past PostgREST's 1000-row cap), plus today's+recent ibadah
  progress and the score, and replaces the local copy in one transaction.
- One sync at a time (a running flag); a request while running schedules one more.

### Details settled during review
- Ibadah taps update local progress at once (capped at the target) and award the
  item's points locally on first reaching it — same rule as the server.
- Every op's payload carries the day it was done; awards use that day, so an
  action at 23:59 offline counts for that day even if sent next morning.
- First open after updating (local copy empty) while offline shows
  "Connect once to download your data" instead of empty lists.

### Points on the phone
- Local `score.total` is bumped at once when you earn points offline.
- After a successful pull it's replaced by the server's total (which by then
  includes everything sent), so it can't drift.

### Sign-in / sign-out
- First sign-in needs internet. Afterwards the saved session lets the app open
  offline; the token refreshes when online.
- Sign-out with unsent changes asks first ("3 changes haven't been sent and will
  be lost"). Sign-out clears the local database.

### Server changes (Supabase)
One idempotent SQL file `backend/offline_sync.sql`, run by the desktop at startup
(the desktop already creates/alters tables):
- `client_id TEXT UNIQUE` on the 7 insertable tables.
- `applied_ops(op_id TEXT PRIMARY KEY, applied_at TEXT)` with the owner-only RLS
  like every other table.
- RPCs `award_points_once`, `finish_task`, `tick_plan`, `add_ibadah_progress_once`,
  granted to `authenticated` only.
- Order of rollout: restart desktop (applies SQL) → install new APK.

### Status note (phone)
In each tab's app bar: nothing when synced; "Offline · 3 waiting" when changes
are queued; "Sync error — tap" when the server rejected something (tap shows it).

## Testing
- Sync engine unit tests with an in-memory sqflite (`sqflite_common_ffi`, dev
  only) and a fake server: offline insert → remap ids → finish → push order;
  retry after "lost reply" doesn't duplicate; deleting an item that was never sent sends the add and then the delete (nothing is cancelled locally, which keeps ids simple);
  finish on already-finished task awards nothing; pull blocked while outbox
  non-empty.
- Server functions checked on the local test Postgres: each `*_once` RPC called
  twice with the same op_id awards once.
- Existing rule tests keep passing; `flutter analyze` clean.

## Left to the builder
- Exact local table DDL (mirror server columns used by the phone).
- Repository method names per page.
- Status-note styling within the existing theme.
- Pull page size (≤ 1000).

## Calls made by Claude (user can overrule)
- sqflite, no connectivity package (30 s retry instead).
- Unticking applies as sent.
- Server SQL applied by the desktop at startup.
- Sign-out with pending changes asks first and then discards them.
