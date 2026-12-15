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
    expect(priorityPoints(1), 100);
    expect(priorityPoints(3), 20);
    expect(pagePoints(12), 120);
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
