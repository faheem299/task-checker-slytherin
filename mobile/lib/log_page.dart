import 'package:flutter/material.dart';

import 'data.dart';
import 'rules.dart';
import 'theme.dart';

/// Money, book pages and work minutes.
class LogPage extends StatefulWidget {
  const LogPage({super.key});

  @override
  State<LogPage> createState() => _LogPageState();
}

class _LogPageState extends LoadState<LogPage> {
  double _balance = 0;
  List<Map<String, dynamic>> _recent = [];
  int _pages = 0, _minutes = 0;
  final _amount = TextEditingController(), _label = TextEditingController();

  @override
  Future<void> fetch() async {
    final today = isoDay(DateTime.now());
    final r = await Future.wait<dynamic>([
      db.rpc('money_balance'),
      db.from('money_log').select().order('created_at', ascending: false).limit(30),
      db.from('book_pages_log').select('pages').eq('day', today),
      db.from('work_log').select('minutes').eq('day', today),
    ]);
    _balance = (r[0] as num).toDouble();
    _recent = List.of(r[1]);
    _pages = (r[2] as List).fold(0, (s, t) => s + (t['pages'] as int));
    _minutes = (r[3] as List).fold(0, (s, t) => s + (t['minutes'] as int));
  }

  Future<void> _money(bool income) async {
    final a = double.tryParse(_amount.text.trim());
    if (a == null || a <= 0) return toast(context, 'Enter an amount first.');
    final ok = await save(context, () => db.from('money_log').insert({
          'amount': income ? a : -a,
          'label': _label.text.trim(),
          'created_at': nowIso(),
        }));
    if (!ok) return;
    _amount.clear();
    _label.clear();
    reload();
  }

  Future<void> _deleteMoney(Map<String, dynamic> t) async {
    if (!await confirm(context, 'Delete ${taka(t['amount'] as num)} ${t['label']}?') || !mounted) return;
    if (await save(context, () => db.from('money_log').delete().eq('id', t['id']))) reload();
  }

  Future<void> _logPages() async {
    final n = int.tryParse(await askText(context, 'Pages read', number: true) ?? '');
    if (n == null || n <= 0 || !mounted) return;
    final ok = await save(context, () async {
      final now = DateTime.now();
      await db.from('book_pages_log').insert({'day': isoDay(now), 'pages': n, 'logged_at': now.toIso8601String()});
      await award(pagePoints(n));
    }, done: '+${pagePoints(n)} pts');
    if (ok) reload();
  }

  Future<void> _logWork() async {
    final n = int.tryParse(await askText(context, 'Minutes worked', number: true) ?? '');
    if (n == null || n <= 0 || !mounted) return;
    final ok = await save(context, () async {
      final now = DateTime.now();
      await db.from('work_log').insert({'day': isoDay(now), 'minutes': n, 'logged_at': now.toIso8601String()});
      await award(workPoints(n));
    }, done: '+${workPoints(n)} pts');
    if (ok) reload();
  }

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(title: const Text('Log')),
        body: list(() => [
              heading('Reading & work'),
              Card(
                child: Column(children: [
                  ListTile(
                    leading: const Icon(Icons.menu_book, color: teal),
                    title: const Text('Pages today'),
                    subtitle: Text('${_pages}p'),
                    trailing: IconButton(onPressed: _logPages, icon: const Icon(Icons.add_circle, color: teal)),
                  ),
                  ListTile(
                    leading: const Icon(Icons.work_outline, color: teal),
                    title: const Text('Work today'),
                    subtitle: Text(minutesLabel(_minutes)),
                    trailing: IconButton(onPressed: _logWork, icon: const Icon(Icons.add_circle, color: teal)),
                  ),
                ]),
              ),
              heading('Money'),
              Card(
                color: slate,
                child: Padding(
                  padding: const EdgeInsets.all(20),
                  child: Row(children: [
                    const Text('Balance', style: TextStyle(color: cream, fontSize: 16)),
                    const Spacer(),
                    Text(taka(_balance),
                        style: TextStyle(
                            color: _balance >= 0 ? teal : terracotta, fontSize: 24, fontWeight: FontWeight.bold)),
                  ]),
                ),
              ),
              Card(
                child: Padding(
                  padding: const EdgeInsets.all(12),
                  child: Column(children: [
                    Row(children: [
                      SizedBox(
                        width: 110,
                        child: TextField(
                          controller: _amount,
                          keyboardType: const TextInputType.numberWithOptions(decimal: true),
                          decoration: const InputDecoration(labelText: 'Amount ৳'),
                        ),
                      ),
                      const SizedBox(width: 12),
                      Expanded(
                        child: TextField(
                          controller: _label,
                          textCapitalization: TextCapitalization.sentences,
                          decoration: const InputDecoration(labelText: 'What for'),
                        ),
                      ),
                    ]),
                    const SizedBox(height: 12),
                    Row(children: [
                      Expanded(
                        child: FilledButton(
                            style: FilledButton.styleFrom(backgroundColor: teal),
                            onPressed: () => _money(true),
                            child: const Text('+ Income')),
                      ),
                      const SizedBox(width: 12),
                      Expanded(
                        child: FilledButton(
                            style: FilledButton.styleFrom(backgroundColor: terracotta),
                            onPressed: () => _money(false),
                            child: const Text('− Expense')),
                      ),
                    ]),
                  ]),
                ),
              ),
              for (final t in _recent)
                Card(
                  child: ListTile(
                    title: Text((t['label'] as String).isEmpty ? '—' : t['label'] as String),
                    subtitle: Text(stamp(t['created_at'] as String)),
                    trailing: Text(
                      '${(t['amount'] as num) > 0 ? '+' : ''}${taka(t['amount'] as num)}',
                      style: TextStyle(
                          color: (t['amount'] as num) > 0 ? teal : terracotta, fontWeight: FontWeight.bold),
                    ),
                    onLongPress: () => _deleteMoney(t),
                  ),
                ),
              if (_recent.isNotEmpty)
                const Padding(
                  padding: EdgeInsets.only(top: 8),
                  child: Text('Hold a transaction to delete it.', style: TextStyle(color: inkSoft, fontSize: 12)),
                ),
            ]),
      );
}
