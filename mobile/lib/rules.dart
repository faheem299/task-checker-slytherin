// Points rules and date formats copied from the desktop app,
// so a thing done on the phone earns exactly what it earns there.

int taskPoints(String kind, int priority) => // points.py
    (kind == 'deep' ? const {1: 100, 2: 90, 3: 80} : const {1: 40, 2: 30, 3: 20})[priority] ?? 0;
int pagePoints(int pages) => pages * 10; // trackers.py
int workPoints(int minutes) => minutes ~/ 60 * 100 + minutes % 60 ~/ 30 * 50; // trackers.py
const plannerPoints = 100; // planner.py

/// 50 base + 2 per non-empty line (journal.py).
int diaryPoints(String body) =>
    50 + 2 * body.split('\n').where((l) => l.trim().isNotEmpty).length;

/// The Sat → Fri week containing [ref] (planner.py).
List<DateTime> weekDates(DateTime ref) {
  final back = (ref.weekday - DateTime.saturday) % 7;
  return [for (var i = 0; i < 7; i++) DateTime(ref.year, ref.month, ref.day - back + i)];
}

const _days = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
const _months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

String _two(int n) => n.toString().padLeft(2, '0');

/// "2026-12-15" — the day key both apps store.
String isoDay(DateTime d) => '${d.year}-${_two(d.month)}-${_two(d.day)}';

/// Local time, same shape as Python's datetime.now().isoformat().
String nowIso() => DateTime.now().toIso8601String();

String dayLabel(DateTime d) => '${_days[d.weekday - 1]} ${d.day} ${_months[d.month - 1]}';

String stamp(String iso) {
  final d = DateTime.parse(iso);
  return '${dayLabel(d)}, ${_two(d.hour)}:${_two(d.minute)}';
}

String weekLabel(List<DateTime> w) =>
    '${_months[w.first.month - 1]} ${_two(w.first.day)} – '
    '${_months[w.last.month - 1]} ${_two(w.last.day)}, ${w.last.year}';

/// New deep work starts at the next full hour, or at 09:00 on a planned [day].
DateTime defaultStart(DateTime now, DateTime? day) => day == null
    ? DateTime(now.year, now.month, now.day, now.hour + 1)
    : DateTime(day.year, day.month, day.day, 9);

String _clock(DateTime d) => '${_two(d.hour)}:${_two(d.minute)}';

/// '14:00 → 16:30', with dates when not today (models.py window_label).
String deepWindow(DateTime start, DateTime finish, DateTime now) {
  String when(DateTime d) => isoDay(d) == isoDay(now) ? _clock(d) : '${dayLabel(d)} ${_clock(d)}';
  return '${when(start)} → ${when(finish)}';
}

/// 'starts 14:00', '2d 3h left', '1h 05m left', 'OVERDUE' (models.py countdown_label).
String deepStatus(DateTime start, DateTime finish, DateTime now) {
  if (now.isBefore(start)) {
    return isoDay(start) == isoDay(now)
        ? 'starts ${_clock(start)}'
        : 'starts ${_days[start.weekday - 1]} ${_clock(start)}';
  }
  final left = finish.difference(now).inSeconds;
  if (left <= 0) return 'OVERDUE';
  final d = left ~/ 86400, h = left % 86400 ~/ 3600, m = left % 3600 ~/ 60;
  if (d > 0) return '${d}d ${h}h left';
  return h > 0 ? '${h}h ${_two(m)}m left' : '${m}m left';
}

String minutesLabel(int m) {
  final h = m ~/ 60, r = m % 60;
  if (h > 0 && r > 0) return '${h}h ${r}m';
  return h > 0 ? '${h}h' : '${r}m';
}

String taka(num amount) {
  final parts = amount.abs().toStringAsFixed(2).split('.');
  final whole = parts[0].replaceAllMapped(RegExp(r'\B(?=(\d{3})+(?!\d))'), (_) => ',');
  return '${amount < 0 ? '−' : ''}৳$whole.${parts[1]}';
}
