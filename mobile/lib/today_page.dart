import 'dart:async';

import 'package:flutter/material.dart';
import 'package:supabase_flutter/supabase_flutter.dart' show SignOutScope;

import 'data.dart';
import 'rules.dart';
import 'tasks.dart';
import 'theme.dart';

/// Points, tasks and the four daily zikr counters.
class TodayPage extends StatefulWidget {
  const TodayPage({super.key});

  @override
  State<TodayPage> createState() => _TodayPageState();
}

class _TodayPageState extends LoadState<TodayPage> {
  int _points = 0;
  List<Map<String, dynamic>> _deep = [], _shallow = [], _ibadah = [];
  final Map<int, int> _progress = {}; // saved count per ibadah id
  final Map<int, int> _pending = {}; // taps not sent yet
  Timer? _flushTimer, _clock;

  @override
  void initState() {
    super.initState();
    // keeps "1h 20m left" current
    _clock = Timer.periodic(const Duration(minutes: 1), (_) => setState(() {}));
  }

  @override
  Future<void> fetch() async {
    final today = isoDay(DateTime.now());
    // open tasks, plus planned ones whose day has come
    const open = 'SELECT id,title,priority,kind,started_at,duration_mins FROM tasks '
        'WHERE kind = ? AND completed = 0 AND (plan_day IS NULL OR plan_day <= ?)';
    _points = (await store.rows('SELECT total FROM score WHERE id = 1')).firstOrNull?['total'] as int? ?? 0;
    _deep = await store.rows('$open ORDER BY started_at, id', ['deep', today]);
    _shallow = await store.rows('$open ORDER BY priority, id', ['shallow', today]);
    _ibadah = await store.rows('SELECT * FROM ibadah_definitions ORDER BY id');
    _progress
      ..clear()
      ..addAll({
        for (final p in await store.rows('SELECT ibadah_id, progress FROM ibadah_progress WHERE day = ?', [today]))
          p['ibadah_id'] as int: p['progress'] as int
      });
  }

  @override
  void dispose() {
    _clock?.cancel();
    _flushTimer?.cancel();
    _flush(); // send taps made just before leaving the tab
    super.dispose();
  }

  // ── Tasks ────────────────────────────────────────────────
  Future<void> _complete(Map<String, dynamic> task) async {
    final pts = taskPoints(task['kind'] as String, task['priority'] as int);
    final ok = await save(context, () => finishTask(task), done: '${task['title']}  +$pts pts');
    if (ok) reload();
  }

  /// [kind] is 'deep' or 'shallow' — the section whose + was tapped.
  Future<void> _addTask(String kind) async {
    final row = await askTask(context, kind);
    if (row == null || !mounted) return;
    if (await save(context, () => store.add('tasks', row))) reload();
  }

  // ── Ibadah ───────────────────────────────────────────────
  void _tap(int id, int target) {
    if ((_progress[id] ?? 0) + (_pending[id] ?? 0) >= target) return;
    setState(() => _pending[id] = (_pending[id] ?? 0) + 1);
    _flushTimer?.cancel();
    _flushTimer = Timer(const Duration(milliseconds: 700), _flush); // one request per burst of taps
  }

  Future<void> _flush() async {
    final batch = Map.of(_pending);
    _pending.clear();
    for (final e in batch.entries) {
      await _addIbadah(e.key, e.value);
    }
  }

  Future<void> _addIbadah(int id, int amount) async {
    final item = _ibadah.firstWhere((i) => i['id'] == id);
    final target = item['target'] as int;
    final before = _progress[id] ?? 0;
    try {
      final after = await store.addIbadah(id, amount);
      _progress[id] = after;
      if (!mounted) return;
      if (before < target && after >= target) {
        toast(context, '${item['name']} complete  +${item['points']} pts');
        reload(); // points changed
      } else {
        setState(() {});
      }
    } catch (e) {
      if (!mounted) return;
      setState(() => _pending[id] = (_pending[id] ?? 0) + amount); // keep them; next tap retries
      toast(context, 'Couldn\'t save $amount ${item['name']} — will retry on your next tap.');
    }
  }

  Future<void> _typeAmount(int id) async {
    final n = int.tryParse(await askText(context, 'How many?', number: true) ?? '');
    if (n != null && n > 0) await _addIbadah(id, n);
  }

  Future<void> _signOut() async {
    final waiting = await store.waiting();
    if (!mounted) return;
    final question = waiting == 0
        ? 'Sign out of this phone?'
        : '$waiting change${waiting == 1 ? '' : 's'} on this phone haven\'t been sent yet and will be lost. Sign out anyway?';
    if (!await confirm(context, question)) return;
    await store.clear();
    await db.auth.signOut(scope: SignOutScope.local); // works offline too
  }

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(title: const Text('Today'), actions: [
          const SyncBadge(),
          IconButton(onPressed: _signOut, icon: const Icon(Icons.logout), tooltip: 'Sign out'),
        ]),
        body: list(() => [
              Card(
                color: slate,
                child: Padding(
                  padding: const EdgeInsets.all(20),
                  child: Row(children: [
                    const Text('Points', style: TextStyle(color: cream, fontSize: 16)),
                    const Spacer(),
                    Text('$_points',
                        style: TextStyle(
                            color: _points >= 0 ? teal : terracotta,
                            fontSize: 28,
                            fontWeight: FontWeight.bold)),
                  ]),
                ),
              ),
              heading('Deep work', trailing: _addButton('deep')),
              if (_deep.isEmpty) const Text('No deep work planned.', style: TextStyle(color: inkSoft)),
              for (final t in _deep) _taskCard(t),
              heading('Shallow work', trailing: _addButton('shallow')),
              if (_shallow.isEmpty) const Text('Nothing left. Nice.', style: TextStyle(color: inkSoft)),
              for (final t in _shallow) _taskCard(t),
              heading('Ibadah'),
              for (final i in _ibadah) _ibadahCard(i),
            ]),
      );

  Widget _addButton(String kind) => IconButton(
      onPressed: () => _addTask(kind), icon: const Icon(Icons.add), tooltip: 'Add $kind work');

  Widget _taskCard(Map<String, dynamic> t) {
    String? when;
    var overdue = false;
    if (t['kind'] == 'deep' && t['started_at'] != null && t['duration_mins'] != null) {
      final start = DateTime.parse(t['started_at'] as String);
      final finish = start.add(Duration(minutes: t['duration_mins'] as int));
      final now = DateTime.now(), status = deepStatus(start, finish, now);
      overdue = status == 'OVERDUE';
      when = '${deepWindow(start, finish, now)}  ·  $status';
    }
    return Card(
      child: ListTile(
        leading: Checkbox(value: false, onChanged: (_) => _complete(t)),
        title: Text(t['title'] as String),
        subtitle: when == null ? null : Text(when, style: TextStyle(color: overdue ? terracotta : inkSoft)),
        trailing: Text(priorityNames[t['priority']] ?? '',
            style: TextStyle(color: priorityColors[t['priority']], fontWeight: FontWeight.bold)),
      ),
    );
  }

  Widget _ibadahCard(Map<String, dynamic> i) {
    final id = i['id'] as int, target = i['target'] as int;
    final shown = (_progress[id] ?? 0) + (_pending[id] ?? 0);
    final done = shown >= target;
    return Card(
      child: InkWell(
        borderRadius: BorderRadius.circular(12),
        onTap: () => _tap(id, target),
        onLongPress: done ? null : () => _typeAmount(id),
        child: Padding(
          padding: const EdgeInsets.all(14),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Row(children: [
              Expanded(child: Text(i['name'] as String, style: const TextStyle(fontWeight: FontWeight.bold))),
              Text('$shown / $target'),
            ]),
            const SizedBox(height: 8),
            LinearProgressIndicator(
              value: shown / target,
              minHeight: 8,
              borderRadius: BorderRadius.circular(4),
              color: done ? teal : mustard,
              backgroundColor: creamDark,
            ),
            const SizedBox(height: 6),
            Text(done ? 'Done today  ·  +${i['points']} pts' : 'Tap to count  ·  hold to type a number',
                style: const TextStyle(color: inkSoft, fontSize: 12)),
          ]),
        ),
      ),
    );
  }
}
