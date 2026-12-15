import 'dart:async';

import 'package:flutter/material.dart';

import 'data.dart';
import 'rules.dart';
import 'theme.dart';

const _priorityNames = {1: 'High', 2: 'Medium', 3: 'Low'};
const _priorityColors = {1: terracotta, 2: mustard, 3: teal};

/// Points, tasks and the four daily zikr counters.
class TodayPage extends StatefulWidget {
  const TodayPage({super.key});

  @override
  State<TodayPage> createState() => _TodayPageState();
}

class _TodayPageState extends LoadState<TodayPage> {
  int _points = 0;
  List<Map<String, dynamic>> _tasks = [], _ibadah = [];
  final Map<int, int> _progress = {}; // saved count per ibadah id
  final Map<int, int> _pending = {}; // taps not sent yet
  Timer? _flushTimer;

  @override
  Future<void> fetch() async {
    final r = await Future.wait<dynamic>([
      db.from('score').select('total').eq('id', 1).maybeSingle(),
      db.from('tasks').select('id,title,priority')
          .order('priority', ascending: true).order('id', ascending: true),
      db.from('ibadah_definitions').select().order('id', ascending: true),
      db.from('ibadah_progress').select('ibadah_id,progress').eq('day', isoDay(DateTime.now())),
    ]);
    _points = (r[0] as Map?)?['total'] as int? ?? 0;
    _tasks = List.of(r[1]);
    _ibadah = List.of(r[2]);
    _progress
      ..clear()
      ..addAll({for (final p in r[3]) p['ibadah_id'] as int: p['progress'] as int});
  }

  @override
  void dispose() {
    _flushTimer?.cancel();
    _flush(); // send taps made just before leaving the tab
    super.dispose();
  }

  // ── Tasks ────────────────────────────────────────────────
  Future<void> _complete(Map<String, dynamic> task) async {
    final pts = priorityPoints(task['priority'] as int);
    final ok = await save(context, () async {
      final gone = await db.from('tasks').delete().eq('id', task['id']).select('id');
      if (gone.isNotEmpty) await award(pts); // empty = already completed on the desktop
    }, done: '${task['title']}  +$pts pts');
    if (ok) reload();
  }

  Future<void> _addTask() async {
    final title = TextEditingController();
    var priority = 2;
    final added = await showDialog<bool>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setDialog) => AlertDialog(
          title: const Text('New task'),
          content: Column(mainAxisSize: MainAxisSize.min, children: [
            TextField(controller: title, autofocus: true, textCapitalization: TextCapitalization.sentences),
            const SizedBox(height: 16),
            SegmentedButton<int>(
              segments: [for (final e in _priorityNames.entries) ButtonSegment(value: e.key, label: Text(e.value))],
              selected: {priority},
              onSelectionChanged: (s) => setDialog(() => priority = s.first),
            ),
          ]),
          actions: [
            TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Cancel')),
            FilledButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('Add')),
          ],
        ),
      ),
    );
    if (added != true || title.text.trim().isEmpty || !mounted) return;
    if (await save(context, () => db.from('tasks').insert({'title': title.text.trim(), 'priority': priority}))) {
      reload();
    }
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
      final after = await db.rpc('add_ibadah_progress',
          params: {'p_ibadah_id': id, 'p_day': isoDay(DateTime.now()), 'p_amount': amount}) as int;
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
    if (await confirm(context, 'Sign out of this phone?')) await db.auth.signOut();
  }

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(title: const Text('Today'), actions: [
          IconButton(onPressed: _signOut, icon: const Icon(Icons.logout), tooltip: 'Sign out'),
        ]),
        floatingActionButton: FloatingActionButton.extended(
            onPressed: _addTask, icon: const Icon(Icons.add), label: const Text('Task')),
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
              heading('Tasks'),
              if (_tasks.isEmpty) const Text('Nothing left. Nice.', style: TextStyle(color: inkSoft)),
              for (final t in _tasks)
                Card(
                  child: ListTile(
                    leading: Checkbox(value: false, onChanged: (_) => _complete(t)),
                    title: Text(t['title'] as String),
                    trailing: Text(_priorityNames[t['priority']] ?? '',
                        style: TextStyle(color: _priorityColors[t['priority']], fontWeight: FontWeight.bold)),
                  ),
                ),
              heading('Ibadah'),
              for (final i in _ibadah) _ibadahCard(i),
            ]),
      );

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
