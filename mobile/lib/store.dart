// The phone's own copy of the data, and the queue (outbox) of changes waiting
// to be sent to Supabase. Every page reads and writes here, so the app works
// offline; sync.dart sends the outbox and downloads fresh data.
// Design: docs/superpowers/specs/2026-12-17-offline-phone-design.md
import 'dart:convert';
import 'dart:math';

import 'package:sqflite/sqflite.dart';

import 'rules.dart';

/// Local tables: same names and columns as Supabase (only what the phone uses).
const tableColumns = <String, String>{
  'tasks': 'id,title,priority,completed,duration_mins,started_at,kind,plan_day,client_id',
  'planner_items': 'id,day_date,content,done,created_at,client_id',
  'diary_entries': 'id,title,body,created_at,client_id',
  'thoughts': 'id,content,created_at,client_id',
  'money_log': 'id,amount,label,created_at,client_id',
  'book_pages_log': 'id,day,pages,logged_at,client_id',
  'work_log': 'id,day,minutes,logged_at,client_id',
  'ibadah_definitions': 'id,name,target,points',
  'ibadah_progress': 'ibadah_id,day,progress',
  'score': 'id,total',
};

const _ddl = [
  '''CREATE TABLE tasks (id INTEGER PRIMARY KEY, title TEXT NOT NULL, priority INTEGER NOT NULL DEFAULT 2,
     completed INTEGER NOT NULL DEFAULT 0, duration_mins INTEGER, started_at TEXT,
     kind TEXT NOT NULL DEFAULT 'shallow', plan_day TEXT, client_id TEXT)''',
  '''CREATE TABLE planner_items (id INTEGER PRIMARY KEY, day_date TEXT NOT NULL, content TEXT NOT NULL,
     done INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL, client_id TEXT)''',
  '''CREATE TABLE diary_entries (id INTEGER PRIMARY KEY, title TEXT NOT NULL DEFAULT '', body TEXT NOT NULL,
     created_at TEXT NOT NULL, client_id TEXT)''',
  'CREATE TABLE thoughts (id INTEGER PRIMARY KEY, content TEXT NOT NULL, created_at TEXT NOT NULL, client_id TEXT)',
  '''CREATE TABLE money_log (id INTEGER PRIMARY KEY, amount REAL NOT NULL, label TEXT NOT NULL DEFAULT '',
     created_at TEXT NOT NULL, client_id TEXT)''',
  'CREATE TABLE book_pages_log (id INTEGER PRIMARY KEY, day TEXT NOT NULL, pages INTEGER NOT NULL, logged_at TEXT NOT NULL, client_id TEXT)',
  'CREATE TABLE work_log (id INTEGER PRIMARY KEY, day TEXT NOT NULL, minutes INTEGER NOT NULL, logged_at TEXT NOT NULL, client_id TEXT)',
  'CREATE TABLE ibadah_definitions (id INTEGER PRIMARY KEY, name TEXT NOT NULL, target INTEGER NOT NULL, points INTEGER NOT NULL)',
  '''CREATE TABLE ibadah_progress (ibadah_id INTEGER NOT NULL, day TEXT NOT NULL, progress INTEGER NOT NULL DEFAULT 0,
     PRIMARY KEY (ibadah_id, day))''',
  'CREATE TABLE score (id INTEGER PRIMARY KEY, total INTEGER NOT NULL DEFAULT 0)',
  "INSERT INTO score (id, total) VALUES (1, 0)",
  // type: insert | delete | set | finish_task | tick_plan | award | ibadah_add
  '''CREATE TABLE outbox (seq INTEGER PRIMARY KEY AUTOINCREMENT, op_id TEXT NOT NULL, type TEXT NOT NULL,
     tbl TEXT, row_id INTEGER, payload TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL)''',
  'CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT)', // 'downloaded' = '1' after the first download
];

final _rng = Random.secure();

/// Random 128-bit id for an op (and the client_id of a row made on the phone).
String newOpId() => [for (var i = 0; i < 16; i++) _rng.nextInt(256).toRadixString(16).padLeft(2, '0')].join();

class Store {
  Store(this.db);

  final Database db;

  /// Called after every local change (main.dart: start a sync).
  void Function() onChange = () {};

  static Future<Store> open(DatabaseFactory factory, String path) async => Store(await factory.openDatabase(path,
      options: OpenDatabaseOptions(
          version: 1,
          onCreate: (db, _) async {
            for (final sql in _ddl) {
              await db.execute(sql);
            }
          })));

  Future<List<Map<String, Object?>>> rows(String sql, [List<Object?>? args]) => db.rawQuery(sql, args);

  Future<int> waiting() async => Sqflite.firstIntValue(await db.rawQuery('SELECT COUNT(*) FROM outbox')) ?? 0;

  Future<bool> downloaded() async =>
      (await db.query('meta', where: "key = 'downloaded'")).isNotEmpty;

  Future<void> _queue(DatabaseExecutor x, String type,
      {String? tbl, int? rowId, Map<String, Object?> payload = const {}, String? opId}) =>
      x.insert('outbox', {
        'op_id': opId ?? newOpId(),
        'type': type,
        'tbl': tbl,
        'row_id': rowId,
        'payload': jsonEncode(payload),
        'created_at': nowIso(),
      });

  Future<void> _bump(DatabaseExecutor x, int points) =>
      x.rawUpdate('UPDATE score SET total = total + ? WHERE id = 1', [points]);

  Future<T> _change<T>(Future<T> Function(Transaction t) body) async {
    final r = await db.transaction(body);
    onChange();
    return r;
  }

  /// Adds a row made on the phone. It gets a temporary negative id until sent.
  Future<int> add(String table, Map<String, Object?> row) => _change((t) async {
        final low = Sqflite.firstIntValue(await t.rawQuery('SELECT MIN(id) FROM $table')) ?? 0;
        final id = min(low, 0) - 1;
        final opId = newOpId();
        final payload = {...row, 'client_id': opId};
        await t.insert(table, {...payload, 'id': id});
        await _queue(t, 'insert', tbl: table, rowId: id, payload: payload, opId: opId);
        return id;
      });

  Future<void> remove(String table, int id) => _change((t) async {
        await t.delete(table, where: 'id = ?', whereArgs: [id]);
        await _queue(t, 'delete', tbl: table, rowId: id);
      });

  Future<void> set(String table, int id, Map<String, Object?> values) => _change((t) async {
        await t.update(table, values, where: 'id = ?', whereArgs: [id]);
        await _queue(t, 'set', tbl: table, rowId: id, payload: values);
      });

  /// Points on the phone now; sent later, counted once.
  Future<void> award(int points) => _change((t) async {
        if (points <= 0) return;
        await _bump(t, points);
        await _queue(t, 'award', payload: {'points': points, 'day': isoDay(DateTime.now())});
      });

  /// Finishes a task (points once). False if it was already finished.
  Future<bool> finishTask(int id, int points) => _flip('tasks', 'completed', 'finish_task', id, points);

  /// Ticks a plan (+points once). False if it was already ticked.
  Future<bool> tickPlan(int id, int points) => _flip('planner_items', 'done', 'tick_plan', id, points);

  Future<bool> _flip(String table, String col, String type, int id, int points) => _change((t) async {
        final n = await t.rawUpdate('UPDATE $table SET $col = 1 WHERE id = ? AND $col = 0', [id]);
        if (n == 0) return false;
        await _bump(t, points);
        await _queue(t, type, tbl: table, rowId: id, payload: {'points': points, 'day': isoDay(DateTime.now())});
        return true;
      });

  /// Adds zikr count, capped at the target; the item's points on first reaching it
  /// (the server applies the same rule when this is sent). Returns the new count.
  Future<int> addIbadah(int ibadahId, int amount) => _change((t) async {
        final day = isoDay(DateTime.now());
        final def = (await t.query('ibadah_definitions', where: 'id = ?', whereArgs: [ibadahId])).first;
        final target = def['target'] as int;
        final before = Sqflite.firstIntValue(await t.rawQuery(
                'SELECT progress FROM ibadah_progress WHERE ibadah_id = ? AND day = ?', [ibadahId, day])) ??
            0;
        final after = min<int>(before + max(amount, 0), target);
        await t.insert('ibadah_progress', {'ibadah_id': ibadahId, 'day': day, 'progress': after},
            conflictAlgorithm: ConflictAlgorithm.replace);
        if (before < target && after >= target) await _bump(t, def['points'] as int);
        await _queue(t, 'ibadah_add', payload: {'ibadah_id': ibadahId, 'day': day, 'amount': amount});
        return after;
      });

  /// Sign-out: forget everything, including unsent changes.
  Future<void> clear() async {
    await db.transaction((t) async {
      for (final table in [...tableColumns.keys, 'outbox', 'meta']) {
        await t.delete(table);
      }
      await t.insert('score', {'id': 1, 'total': 0});
    });
  }
}
