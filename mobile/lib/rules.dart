// Points rules and date formats copied from the desktop app,
// so a thing done on the phone earns exactly what it earns there.

int priorityPoints(int priority) => const {1: 100, 2: 50, 3: 20}[priority] ?? 0; // points.py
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
