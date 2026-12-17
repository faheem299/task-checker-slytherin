import 'package:flutter_test/flutter_test.dart';
import 'package:overlay/rules.dart';

// Expected values come from the desktop's Python rules.
void main() {
  test('work points: 100 per hour + 50 per leftover half hour', () {
    expect(workPoints(90), 150);
    expect(workPoints(45), 50);
    expect(workPoints(120), 200);
    expect(workPoints(20), 0);
  });

  test('diary points: 50 + 2 per non-empty line', () {
    expect(diaryPoints('a\n\nb'), 54);
    expect(diaryPoints('one line\r\n  \r\ntwo'), 54);
  });

  test('other points', () {
    expect(taskPoints('deep', 1), 100);
    expect(taskPoints('deep', 2), 90);
    expect(taskPoints('deep', 3), 80);
    expect(taskPoints('shallow', 1), 40);
    expect(taskPoints('shallow', 2), 30);
    expect(taskPoints('shallow', 3), 20);
    expect(pagePoints(12), 120);
  });

  test('new deep work starts at the next full hour, or 09:00 on a planned day', () {
    expect(defaultStart(DateTime(2026, 12, 15, 13, 20), null), DateTime(2026, 12, 15, 14));
    expect(defaultStart(DateTime(2026, 12, 15, 23, 5), null), DateTime(2026, 12, 16, 0));
    expect(defaultStart(DateTime(2026, 12, 15, 13, 20), DateTime(2026, 12, 17)), DateTime(2026, 12, 17, 9));
  });

  // Same cases as test_models.py on the desktop.
  test('deep work labels', () {
    final now = DateTime(2026, 12, 15, 13); // Tue 15 Dec
    final s = DateTime(2026, 12, 15, 14), f = DateTime(2026, 12, 15, 16, 30);
    expect(deepStatus(s, f, now), 'starts 14:00');
    expect(deepWindow(s, f, now), '14:00 → 16:30');
    expect(deepStatus(s, f, DateTime(2026, 12, 15, 15, 10)), '1h 20m left');
    expect(deepStatus(s, f, DateTime(2026, 12, 15, 16, 25)), '5m left');
    expect(deepStatus(s, f, f), 'OVERDUE');

    final ms = DateTime(2026, 12, 16, 9), mf = DateTime(2026, 12, 18, 18);
    expect(deepStatus(ms, mf, now), 'starts Wed 09:00');
    expect(deepWindow(ms, mf, now), 'Wed 16 Dec 09:00 → Fri 18 Dec 18:00');
    expect(deepStatus(ms, mf, DateTime(2026, 12, 16, 15)), '2d 3h left');
  });

  test('week runs Saturday to Friday, like planner.py', () {
    for (final ref in [DateTime(2026, 12, 15), DateTime(2026, 12, 12), DateTime(2026, 12, 18)]) {
      final w = weekDates(ref);
      expect(isoDay(w.first), '2026-12-12');
      expect(isoDay(w.last), '2026-12-18');
    }
  });

  test('labels', () {
    expect(minutesLabel(150), '2h 30m');
    expect(minutesLabel(60), '1h');
    expect(minutesLabel(5), '5m');
    expect(taka(-1234567.5), '−৳1,234,567.50');
    expect(taka(12), '৳12.00');
    expect(stamp('2026-12-10T15:49:54.603640'), 'Thu 10 Dec, 15:49');
  });
}
