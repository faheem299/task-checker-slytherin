import 'package:flutter/material.dart';
import 'package:supabase_flutter/supabase_flutter.dart';

import 'store.dart';
import 'sync.dart';
import 'theme.dart';

/// Supabase: only for signing in and out. All data goes through [store].
SupabaseClient get db => Supabase.instance.client;

/// The phone's own copy of the data (works offline) and its sync to Supabase.
late final Store store;
late final SyncEngine sync;

/// Bumped when the app comes back to the foreground, so open pages reload.
final appResumed = ValueNotifier<int>(0);

/// Adds points the way the desktop does (sent to Supabase when online, counted once).
Future<void> award(int points) => store.award(points);

void toast(BuildContext context, String message) => ScaffoldMessenger.of(context)
  ..hideCurrentSnackBar()
  ..showSnackBar(SnackBar(content: Text(message)));

/// Runs a write. On failure it says so and returns false, so the caller keeps what was typed.
Future<bool> save(BuildContext context, Future<void> Function() action, {String? done}) async {
  try {
    await action();
    if (done != null && context.mounted) toast(context, done);
    return true;
  } catch (e) {
    if (context.mounted) toast(context, 'Not saved.\n$e');
    return false;
  }
}

Future<String?> askText(BuildContext context, String title, {bool number = false}) {
  final c = TextEditingController();
  return showDialog<String>(
    context: context,
    builder: (ctx) => AlertDialog(
      title: Text(title),
      content: TextField(
        controller: c,
        autofocus: true,
        keyboardType: number ? TextInputType.number : TextInputType.text,
        textCapitalization: TextCapitalization.sentences,
        onSubmitted: (v) => Navigator.pop(ctx, v.trim()),
      ),
      actions: [
        TextButton(onPressed: () => Navigator.pop(ctx), child: const Text('Cancel')),
        FilledButton(onPressed: () => Navigator.pop(ctx, c.text.trim()), child: const Text('OK')),
      ],
    ),
  );
}

Future<bool> confirm(BuildContext context, String question) async =>
    await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        content: Text(question),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Cancel')),
          FilledButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('Yes')),
        ],
      ),
    ) ??
    false;

Widget heading(String text, {Widget? trailing}) => Padding(
      padding: const EdgeInsets.only(top: 16, bottom: 4),
      child: Row(children: [
        Expanded(
          child: Text(text,
              style: const TextStyle(fontSize: 16, fontWeight: FontWeight.bold, color: terracotta)),
        ),
        ?trailing,
      ]),
    );

/// Shared loading, pull-to-refresh and reload-on-resume for every page.
abstract class LoadState<T extends StatefulWidget> extends State<T> {
  bool _loading = true;
  String? _error;

  /// Loads data into fields; [reload] redraws afterwards.
  Future<void> fetch();

  Future<void> reload() async {
    try {
      await fetch();
      _error = null;
    } catch (e) {
      _error = 'Couldn\'t load — pull down to try again.\n\n$e';
    }
    if (mounted) setState(() => _loading = false);
  }

  @override
  void initState() {
    super.initState();
    appResumed.addListener(reload);
    sync.downloads.addListener(reload); // fresh data from Supabase
    reload();
  }

  @override
  void dispose() {
    appResumed.removeListener(reload);
    sync.downloads.removeListener(reload);
    super.dispose();
  }

  Widget list(List<Widget> Function() children) => RefreshIndicator(
        onRefresh: () async {
          await sync.run();
          await reload();
        },
        child: ValueListenableBuilder(
          valueListenable: sync.status,
          builder: (_, status, _) => ListView(
            physics: const AlwaysScrollableScrollPhysics(),
            padding: const EdgeInsets.fromLTRB(16, 8, 16, 96),
            children: _loading
                ? const [Padding(padding: EdgeInsets.all(48), child: Center(child: CircularProgressIndicator()))]
                : _error != null
                    ? [Padding(padding: const EdgeInsets.all(24), child: Text(_error!))]
                    : !status.downloaded
                        ? [
                            Padding(
                              padding: const EdgeInsets.all(24),
                              child: Text(status.offline
                                  ? 'Connect to the internet once to download your data. After that the app works offline.'
                                  : 'Downloading your data…'),
                            )
                          ]
                        : children(),
          ),
        ),
      );
}

/// App-bar note: nothing when everything is sent; "Offline · 3 waiting" while
/// changes are queued; "Sync error" (tap for details) if Supabase refused one.
class SyncBadge extends StatelessWidget {
  const SyncBadge({super.key});

  @override
  Widget build(BuildContext context) => ValueListenableBuilder(
        valueListenable: sync.status,
        builder: (context, s, _) {
          final String text;
          if (s.error != null) {
            text = 'Sync error';
          } else if (s.waiting > 0) {
            text = '${s.offline ? 'Offline · ' : ''}${s.waiting} waiting';
          } else if (s.offline) {
            text = 'Offline';
          } else {
            return const SizedBox.shrink();
          }
          return TextButton.icon(
            onPressed: () async {
              if (s.error != null) {
                await showDialog<void>(
                  context: context,
                  builder: (ctx) => AlertDialog(
                    title: const Text('Supabase refused a change'),
                    content: Text('It stays on this phone and will be tried again.\n\n${s.error}'),
                    actions: [TextButton(onPressed: () => Navigator.pop(ctx), child: const Text('OK'))],
                  ),
                );
              }
              await sync.run();
            },
            icon: Icon(s.error != null ? Icons.error_outline : Icons.cloud_off,
                size: 18, color: s.error != null ? terracotta : inkSoft),
            label: Text(text, style: TextStyle(color: s.error != null ? terracotta : inkSoft, fontSize: 13)),
          );
        },
      );
}
