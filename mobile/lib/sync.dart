// Sends the outbox to Supabase (oldest first) and then downloads fresh copies of
// every table. Design: docs/superpowers/specs/2026-12-17-offline-phone-design.md
import 'dart:async';
import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:sqflite/sqflite.dart';
import 'package:supabase_flutter/supabase_flutter.dart';

import 'store.dart';

/// The server said no (e.g. permission). Kept apart from "no internet".
class Rejected implements Exception {
  Rejected(this.message);
  final String message;
  @override
  String toString() => message;
}

/// What the sync engine needs from the server. Supabase in the app, a fake in tests.
abstract class Remote {
  /// Inserts once per client_id (a retry returns the same row); returns the server id.
  Future<int> insert(String table, Map<String, Object?> row);
  Future<void> update(String table, int id, Map<String, Object?> values);
  Future<void> delete(String table, int id);
  Future<void> rpc(String fn, Map<String, Object?> params);

  /// Every row of a table.
  Future<List<Map<String, Object?>>> fetch(String table, String columns);
}

class SupabaseRemote implements Remote {
  SupabaseClient get _db => Supabase.instance.client;

  Future<T> _guard<T>(Future<T> Function() call) async {
    try {
      return await call();
    } on PostgrestException catch (e) {
      throw Rejected(e.message);
    }
  }

  @override
  Future<int> insert(String table, Map<String, Object?> row) => _guard(() async {
        await _db.from(table).upsert(row, onConflict: 'client_id', ignoreDuplicates: true);
        final r = await _db.from(table).select('id').eq('client_id', row['client_id']!).single();
        return r['id'] as int;
      });

  @override
  Future<void> update(String table, int id, Map<String, Object?> values) =>
      _guard(() => _db.from(table).update(values).eq('id', id));

  @override
  Future<void> delete(String table, int id) => _guard(() => _db.from(table).delete().eq('id', id));

  @override
  Future<void> rpc(String fn, Map<String, Object?> params) => _guard(() => _db.rpc(fn, params: params));

  @override
  Future<List<Map<String, Object?>>> fetch(String table, String columns) => _guard(() async {
        final out = <Map<String, Object?>>[];
        final order = columns.split(',').first;
        for (var from = 0;; from += 1000) {
          // the API returns at most 1000 rows per request
          final page = await _db.from(table).select(columns).order(order).range(from, from + 999);
          out.addAll(page);
          if (page.length < 1000) return out;
        }
      });
}

@immutable
class SyncStatus {
  const SyncStatus({this.waiting = 0, this.offline = false, this.error, this.downloaded = true});
  final int waiting; // changes not sent yet
  final bool offline; // last try couldn't reach the server
  final String? error; // the server rejected a change (it stays queued)
  final bool downloaded; // false until the first full download on this phone
}

class SyncEngine {
  SyncEngine(this.store, this.remote);

  final Store store;
  final Remote remote;
  final status = ValueNotifier(const SyncStatus());

  /// Bumped after fresh data was downloaded, so open pages re-read.
  final downloads = ValueNotifier(0);

  bool _running = false, _again = false;
  Timer? _timer;

  /// Retries every 30 s while something is waiting or nothing was downloaded yet.
  Future<void> start() async {
    // show what's on the phone right away, before the first try reaches the server
    status.value = SyncStatus(waiting: await store.waiting(), downloaded: await store.downloaded());
    _timer ??= Timer.periodic(const Duration(seconds: 30), (_) {
      final s = status.value;
      if (s.waiting > 0 || !s.downloaded) run();
    });
    await run();
  }

  void stop() {
    _timer?.cancel();
    _timer = null; // so start() after signing back in makes a new one
  }

  /// One sync at a time; a request while running runs once more afterwards.
  Future<void> run() async {
    if (_running) {
      _again = true;
      return;
    }
    _running = true;
    try {
      do {
        _again = false;
        await _once();
      } while (_again);
    } finally {
      _running = false;
    }
  }

  Future<void> _once() async {
    String? error;
    var offline = false;
    try {
      await _push();
      await _pull();
    } on Rejected catch (e) {
      error = e.message;
    } catch (_) {
      offline = true; // no internet / server unreachable: try again later
    }
    status.value = SyncStatus(
        waiting: await store.waiting(), offline: offline, error: error, downloaded: await store.downloaded());
  }

  Future<void> _push() async {
    while (true) {
      final next = await store.db.query('outbox', orderBy: 'seq', limit: 1);
      if (next.isEmpty) return;
      final op = next.first;
      await _send(op);
      await store.db.delete('outbox', where: 'seq = ?', whereArgs: [op['seq']]);
    }
  }

  Future<void> _send(Map<String, Object?> op) async {
    final opId = op['op_id'] as String, tbl = op['tbl'] as String?, rowId = op['row_id'] as int?;
    final p = jsonDecode(op['payload'] as String) as Map<String, Object?>;
    switch (op['type']) {
      case 'insert':
        final realId = await remote.insert(tbl!, p);
        // swap the temporary id for the real one, here and in later queued changes
        await store.db.transaction((t) async {
          await t.update(tbl, {'id': realId}, where: 'id = ?', whereArgs: [rowId]);
          await t.update('outbox', {'row_id': realId}, where: 'tbl = ? AND row_id = ?', whereArgs: [tbl, rowId]);
        });
      case 'delete':
        await remote.delete(tbl!, rowId!);
      case 'set':
        await remote.update(tbl!, rowId!, p);
      case 'finish_task' || 'tick_plan':
        await remote.rpc(op['type'] as String,
            {'p_op_id': opId, 'p_id': rowId, 'p_points': p['points'], 'p_day': p['day']});
      case 'award':
        await remote.rpc('award_points_once', {'p_op_id': opId, 'p_amount': p['points'], 'p_day': p['day']});
      case 'ibadah_add':
        await remote.rpc('add_ibadah_progress_once',
            {'p_op_id': opId, 'p_ibadah_id': p['ibadah_id'], 'p_day': p['day'], 'p_amount': p['amount']});
      default:
        throw Rejected('Unknown change type ${op['type']}');
    }
  }

  /// Replaces the local copy with the server's. Only with nothing waiting, so
  /// nothing made on the phone can be overwritten.
  Future<void> _pull() async {
    if (await store.waiting() > 0) return;
    final fresh = {for (final e in tableColumns.entries) e.key: await remote.fetch(e.key, e.value)};
    final replaced = await store.db.transaction((t) async {
      final waiting = Sqflite.firstIntValue(await t.rawQuery('SELECT COUNT(*) FROM outbox')) ?? 0;
      if (waiting > 0) return false; // a change was made during the download: send it first
      for (final e in fresh.entries) {
        await t.delete(e.key);
        final batch = t.batch();
        for (final row in e.value) {
          batch.insert(e.key, row);
        }
        await batch.commit(noResult: true);
      }
      await t.insert('meta', {'key': 'downloaded', 'value': '1'}, conflictAlgorithm: ConflictAlgorithm.replace);
      return true;
    });
    if (replaced) {
      downloads.value++;
    } else {
      _again = true;
    }
  }
}
