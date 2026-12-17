import 'package:flutter/material.dart';

import 'data.dart';
import 'rules.dart';
import 'tasks.dart';
import 'theme.dart';

/// The Sat → Fri weekly planner: plans, plus deep/shallow tasks planned ahead
/// (they join the Today list on their day).
class PlannerPage extends StatefulWidget {
  const PlannerPage({super.key});

  @override
  State<PlannerPage> createState() => _PlannerPageState();
}

class _PlannerPageState extends LoadState<PlannerPage> {
  DateTime _ref = DateTime.now();
  Map<String, List<Map<String, dynamic>>> _byDay = {}, _tasksByDay = {};

  List<DateTime> get _week => weekDates(_ref);

  @override
  Future<void> fetch() async {
    final days = _week.map(isoDay).toList();
    final inWeek = List.filled(days.length, '?').join(',');
    _byDay = {for (final d in days) d: []};
    _tasksByDay = {for (final d in days) d: []};
    for (final row in await store.rows(
        'SELECT * FROM planner_items WHERE day_date IN ($inWeek) ORDER BY day_date, created_at', days)) {
      _byDay[row['day_date']]?.add(row);
    }
    for (final row in await store.rows(
        'SELECT id,title,priority,kind,started_at,duration_mins,completed,plan_day FROM tasks '
        'WHERE plan_day IN ($inWeek) ORDER BY kind, started_at, priority, id',
        days)) {
      _tasksByDay[row['plan_day']]?.add(row);
    }
  }

  void _shiftWeeks(int weeks) {
    _ref = weeks == 0 ? DateTime.now() : DateTime(_ref.year, _ref.month, _ref.day + 7 * weeks);
    reload();
  }

  Future<void> _toggle(Map<String, dynamic> item) async {
    final ok = await save(context, () async {
      if (item['done'] == 1) {
        await store.set('planner_items', item['id'] as int, {'done': 0});
      } else {
        await store.tickPlan(item['id'] as int, plannerPoints); // points counted once
      }
    }, done: item['done'] == 1 ? null : '+$plannerPoints pts');
    if (ok) reload();
  }

  Future<void> _add(DateTime day) async {
    final type = await showDialog<String>(
      context: context,
      builder: (ctx) => SimpleDialog(title: Text('Add to ${dayLabel(day)}'), children: [
        for (final (value, label) in [('plan', 'Plan'), ('deep', 'Deep work'), ('shallow', 'Shallow work')])
          SimpleDialogOption(
            onPressed: () => Navigator.pop(ctx, value),
            child: Padding(padding: const EdgeInsets.symmetric(vertical: 6), child: Text(label)),
          ),
      ]),
    );
    if (type == null || !mounted) return;
    if (type != 'plan') {
      final row = await askTask(context, type, day: day);
      if (row == null || !mounted) return;
      if (await save(context, () => store.add('tasks', row))) reload();
      return;
    }
    final text = await askText(context, 'Plan for ${dayLabel(day)}');
    if (text == null || text.isEmpty || !mounted) return;
    final ok = await save(context, () => store.add('planner_items', {
          'day_date': isoDay(day),
          'content': text,
          'done': 0,
          'created_at': nowIso(),
        }));
    if (ok) reload();
  }

  Future<void> _delete(Map<String, dynamic> item) async {
    if (!await confirm(context, 'Delete "${item['content']}"?') || !mounted) return;
    if (await save(context, () => store.remove('planner_items', item['id'] as int))) reload();
  }

  Future<void> _toggleTask(Map<String, dynamic> task) async {
    final done = task['completed'] == 1;
    final pts = taskPoints(task['kind'] as String, task['priority'] as int);
    final ok = await save(
      context,
      () => done ? store.set('tasks', task['id'] as int, {'completed': 0}) : finishTask(task),
      done: done ? null : '${task['title']}  +$pts pts',
    );
    if (ok) reload();
  }

  Future<void> _deleteTask(Map<String, dynamic> task) async {
    if (!await confirm(context, 'Delete "${task['title']}"?') || !mounted) return;
    if (await save(context, () => store.remove('tasks', task['id'] as int))) reload();
  }

  /// "Deep · High · 09:00 → 10:00" (times only, when it starts on [day]).
  String _tag(Map<String, dynamic> t, DateTime day) {
    final deep = t['kind'] == 'deep';
    var tag = '${deep ? 'Deep' : 'Shallow'} · ${priorityNames[t['priority']] ?? ''}';
    if (deep && t['started_at'] != null && t['duration_mins'] != null) {
      final start = DateTime.parse(t['started_at'] as String);
      tag += ' · ${deepWindow(start, start.add(Duration(minutes: t['duration_mins'] as int)), day)}';
    }
    return tag;
  }

  @override
  Widget build(BuildContext context) {
    final today = isoDay(DateTime.now());
    return Scaffold(
      appBar: AppBar(
        title: Text(weekLabel(_week), style: const TextStyle(fontSize: 17)),
        actions: [
          const SyncBadge(),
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
              for (final t in _tasksByDay[isoDay(day)] ?? <Map<String, dynamic>>[])
                Card(
                  child: ListTile(
                    leading: Checkbox(value: t['completed'] == 1, onChanged: (_) => _toggleTask(t)),
                    title: Text(
                      t['title'] as String,
                      style: t['completed'] == 1
                          ? const TextStyle(decoration: TextDecoration.lineThrough, color: inkSoft)
                          : null,
                    ),
                    subtitle: Text(_tag(t, day),
                        style: TextStyle(
                            color: t['kind'] == 'deep' ? terracotta : teal,
                            fontSize: 12,
                            fontWeight: FontWeight.bold)),
                    onLongPress: () => _deleteTask(t),
                  ),
                ),
            ],
            const Padding(
              padding: EdgeInsets.only(top: 12),
              child: Text('Hold an item to delete it. Deep and shallow work joins the Today list on its day.',
                  style: TextStyle(color: inkSoft, fontSize: 12)),
            ),
          ]),
    );
  }
}
