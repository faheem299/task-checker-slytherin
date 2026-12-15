import 'package:flutter/material.dart';

import 'data.dart';
import 'rules.dart';
import 'theme.dart';

/// The Sat → Fri weekly planner.
class PlannerPage extends StatefulWidget {
  const PlannerPage({super.key});

  @override
  State<PlannerPage> createState() => _PlannerPageState();
}

class _PlannerPageState extends LoadState<PlannerPage> {
  DateTime _ref = DateTime.now();
  Map<String, List<Map<String, dynamic>>> _byDay = {};

  List<DateTime> get _week => weekDates(_ref);

  @override
  Future<void> fetch() async {
    final days = _week.map(isoDay).toList();
    final rows = await db
        .from('planner_items')
        .select()
        .inFilter('day_date', days)
        .order('day_date', ascending: true)
        .order('created_at', ascending: true);
    _byDay = {for (final d in days) d: []};
    for (final r in rows) {
      _byDay[r['day_date']]?.add(r);
    }
  }

  void _shiftWeeks(int weeks) {
    _ref = weeks == 0 ? DateTime.now() : DateTime(_ref.year, _ref.month, _ref.day + 7 * weeks);
    reload();
  }

  Future<void> _toggle(Map<String, dynamic> item) async {
    final ok = await save(context, () async {
      if (item['done'] == 1) {
        await db.from('planner_items').update({'done': 0}).eq('id', item['id']);
      } else {
        // only the request that actually flips it earns points
        final flipped = await db.from('planner_items').update({'done': 1}).eq('id', item['id']).eq('done', 0).select('id');
        if (flipped.isNotEmpty) await award(plannerPoints);
      }
    }, done: item['done'] == 1 ? null : '+$plannerPoints pts');
    if (ok) reload();
  }

  Future<void> _add(DateTime day) async {
    final text = await askText(context, 'Plan for ${dayLabel(day)}');
    if (text == null || text.isEmpty || !mounted) return;
    final ok = await save(context, () => db.from('planner_items').insert({
          'day_date': isoDay(day),
          'content': text,
          'done': 0,
          'created_at': nowIso(),
        }));
    if (ok) reload();
  }

  Future<void> _delete(Map<String, dynamic> item) async {
    if (!await confirm(context, 'Delete "${item['content']}"?') || !mounted) return;
    if (await save(context, () => db.from('planner_items').delete().eq('id', item['id']))) reload();
  }

  @override
  Widget build(BuildContext context) {
    final today = isoDay(DateTime.now());
    return Scaffold(
      appBar: AppBar(
        title: Text(weekLabel(_week), style: const TextStyle(fontSize: 17)),
        actions: [
          IconButton(onPressed: () => _shiftWeeks(-1), icon: const Icon(Icons.chevron_left), tooltip: 'Last week'),
          IconButton(onPressed: () => _shiftWeeks(0), icon: const Icon(Icons.today), tooltip: 'This week'),
          IconButton(onPressed: () => _shiftWeeks(1), icon: const Icon(Icons.chevron_right), tooltip: 'Next week'),
        ],
      ),
      body: list(() => [
            for (final day in _week) ...[
              heading(
                isoDay(day) == today ? '${dayLabel(day)}  ·  today' : dayLabel(day),
                trailing: IconButton(
                    onPressed: () => _add(day), icon: const Icon(Icons.add), tooltip: 'Add to ${dayLabel(day)}'),
              ),
              for (final item in _byDay[isoDay(day)] ?? <Map<String, dynamic>>[])
                Card(
                  child: ListTile(
                    leading: Checkbox(value: item['done'] == 1, onChanged: (_) => _toggle(item)),
                    title: Text(
                      item['content'] as String,
                      style: item['done'] == 1
                          ? const TextStyle(decoration: TextDecoration.lineThrough, color: inkSoft)
                          : null,
                    ),
                    onLongPress: () => _delete(item),
                  ),
                ),
            ],
            const Padding(
              padding: EdgeInsets.only(top: 12),
              child: Text('Hold a plan to delete it.', style: TextStyle(color: inkSoft, fontSize: 12)),
            ),
          ]),
    );
  }
}
