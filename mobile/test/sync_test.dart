import 'package:flutter_test/flutter_test.dart';
import 'package:overlay/store.dart';
import 'package:overlay/sync.dart';
import 'package:sqflite_common_ffi/sqflite_ffi.dart';

/// Stands in for Supabase, with the same rules as backend/offline_sync.sql.
class FakeServer implements Remote {
  final tables = <String, List<Map<String, Object?>>>{for (final t in tableColumns.keys) t: []};
  final applied = <String>{};
  var nextId = 100;
  var online = true;
  var dropNextReply = false; // do the work, then fail like a lost connection
  String? reject; // fail every call with "server said no"

  FakeServer() {
    tables['score']!.add({'id': 1, 'total': 0});
    tables['ibadah_definitions']!.add({'id': 2, 'name': 'Darud', 'target': 30, 'points': 10});
  }

  int get total => tables['score']!.first['total'] as int;

  Future<T> _call<T>(T Function() work) async {
    if (!online) throw Exception('no internet');
    if (reject != null) throw Rejected(reject!);
    final r = work();
    if (dropNextReply) {
      dropNextReply = false;
      throw Exception('reply lost');
    }
    return r;
  }

  Map<String, Object?>? _row(String t, int id) => tables[t]!.where((r) => r['id'] == id).firstOrNull;

  void _award(int n) => tables['score']!.first['total'] = total + n;

  @override
  Future<int> insert(String table, Map<String, Object?> row) => _call(() {
        final same = tables[table]!.where((r) => r['client_id'] == row['client_id']).firstOrNull;
        if (same != null) return same['id'] as int;
        final id = nextId++;
        tables[table]!.add({...row, 'id': id});
        return id;
      });

  @override
  Future<void> update(String table, int id, Map<String, Object?> values) =>
      _call(() => _row(table, id)?.addAll(values));

  @override
  Future<void> delete(String table, int id) => _call(() => tables[table]!.removeWhere((r) => r['id'] == id));

  @override
  Future<void> rpc(String fn, Map<String, Object?> p) => _call(() {
        if (!applied.add(p['p_op_id'] as String)) return;
        switch (fn) {
          case 'award_points_once':
            _award(p['p_amount'] as int);
          case 'finish_task' || 'tick_plan':
            final row = _row(fn == 'finish_task' ? 'tasks' : 'planner_items', p['p_id'] as int);
            final col = fn == 'finish_task' ? 'completed' : 'done';
            if (row != null && row[col] == 0) {
              row[col] = 1;
              _award(p['p_points'] as int);
            }
          case 'add_ibadah_progress_once':
            final prog = tables['ibadah_progress']!;
            final cur = prog.where((r) => r['ibadah_id'] == p['p_ibadah_id'] && r['day'] == p['p_day']).firstOrNull;
            final before = (cur?['progress'] as int?) ?? 0;
            final after = (before + (p['p_amount'] as int)).clamp(0, 30);
            if (cur == null) {
              prog.add({'ibadah_id': p['p_ibadah_id'], 'day': p['p_day'], 'progress': after});
            } else {
              cur['progress'] = after;
            }
            if (before < 30 && after >= 30) _award(10);
        }
      });

  @override
  Future<List<Map<String, Object?>>> fetch(String table, String columns) => _call(() => [
        for (final r in tables[table]!) {for (final c in columns.split(',')) c: r[c]}
      ]);
}

late Store store;
late FakeServer server;
late SyncEngine sync;

Future<int> localTotal() async => (await store.rows('SELECT total FROM score')).first['total'] as int;

Map<String, Object?> task(String title) =>
    {'title': title, 'priority': 1, 'completed': 0, 'kind': 'shallow', 'plan_day': null};

void main() {
  sqfliteFfiInit();

  setUp(() async {
    await databaseFactoryFfi.deleteDatabase(inMemoryDatabasePath);
    store = await Store.open(databaseFactoryFfi, inMemoryDatabasePath);
    server = FakeServer();
    sync = SyncEngine(store, server);
    await sync.run(); // first download
  });

  test('made offline: works on the phone now, reaches the server later, points once', () async {
    server.online = false;
    final id = await store.add('tasks', task('offline task'));
    expect(id, lessThan(0));
    expect(await store.finishTask(id, 40), isTrue);
    expect(await localTotal(), 40); // points show at once
    await sync.run();
    expect(sync.status.value.offline, isTrue);
    expect(sync.status.value.waiting, 2);

    server.online = true;
    await sync.run();
    expect(server.tables['tasks']!.single['completed'], 1);
    expect(server.total, 40);
    final local = (await store.rows('SELECT id, completed FROM tasks')).single;
    expect(local['id'], server.tables['tasks']!.single['id']); // temporary id swapped
    expect(sync.status.value.waiting, 0);
    expect(await localTotal(), 40);
  });

  test('a send whose reply was lost is not applied twice', () async {
    server.dropNextReply = true; // the insert lands, the reply doesn't
    await store.add('thoughts', {'content': 'x', 'created_at': '2026-12-17T10:00:00'});
    await sync.run();
    await store.award(50);
    server.dropNextReply = true; // the award lands, the reply doesn't
    await sync.run();
    await sync.run();
    expect(server.tables['thoughts']!.length, 1);
    expect(server.total, 50);
    expect(sync.status.value.waiting, 0);
  });

  test('finished on the desktop first: the phone\'s finish adds nothing', () async {
    server.tables['tasks']!.add({...task('both'), 'id': 7, 'client_id': null});
    await sync.run();
    server.online = false;
    expect(await store.finishTask(7, 40), isTrue);
    expect(await localTotal(), 40);
    server.tables['tasks']!.single['completed'] = 1; // desktop finished it meanwhile
    server.online = true;
    await sync.run();
    expect(server.total, 0);
    expect(await localTotal(), 0); // corrected by the download
  });

  test('deleted after being made offline: nothing left on the server', () async {
    server.online = false;
    final id = await store.add('money_log', {'amount': -50.0, 'label': 'tea', 'created_at': '2026-12-17T10:00:00'});
    await store.remove('money_log', id);
    server.online = true;
    await sync.run();
    expect(server.tables['money_log'], isEmpty);
    expect(await store.rows('SELECT * FROM money_log'), isEmpty);
  });

  test('a rejected change stays queued and nothing local is overwritten', () async {
    server.reject = 'permission denied';
    await store.add('thoughts', {'content': 'keep me', 'created_at': '2026-12-17T10:00:00'});
    await sync.run();
    expect(sync.status.value.error, 'permission denied');
    expect(sync.status.value.waiting, 1);
    expect((await store.rows('SELECT content FROM thoughts')).single['content'], 'keep me');
    server.reject = null;
    await sync.run();
    expect(sync.status.value.error, isNull);
    expect(server.tables['thoughts']!.single['content'], 'keep me');
  });

  test('ibadah counts up to the target and awards once, on the phone and the server', () async {
    server.online = false;
    expect(await store.addIbadah(2, 25), 25);
    expect(await store.addIbadah(2, 25), 30); // capped
    expect(await store.addIbadah(2, 5), 30);
    expect(await localTotal(), 10);
    server.online = true;
    await sync.run();
    expect(server.tables['ibadah_progress']!.single['progress'], 30);
    expect(server.total, 10);
    expect(await localTotal(), 10);
  });

  test('nothing downloaded yet shows as not downloaded', () async {
    await databaseFactoryFfi.deleteDatabase(inMemoryDatabasePath);
    store = await Store.open(databaseFactoryFfi, inMemoryDatabasePath);
    server.online = false;
    sync = SyncEngine(store, server);
    await sync.run();
    expect(sync.status.value.downloaded, isFalse);
  });
}
