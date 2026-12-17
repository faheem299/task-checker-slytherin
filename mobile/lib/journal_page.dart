import 'package:flutter/material.dart';

import 'data.dart';
import 'rules.dart';
import 'theme.dart';

/// Diary (permanent, earns points) and thoughts (deletable, no points).
class JournalPage extends StatelessWidget {
  const JournalPage({super.key});

  @override
  Widget build(BuildContext context) => DefaultTabController(
        length: 2,
        child: Scaffold(
          appBar: AppBar(
            title: const Text('Journal'),
            actions: const [SyncBadge()],
            bottom: const TabBar(tabs: [Tab(text: 'Diary'), Tab(text: 'Thoughts')]),
          ),
          body: const TabBarView(children: [_Diary(), _Thoughts()]),
        ),
      );
}

class _Diary extends StatefulWidget {
  const _Diary();

  @override
  State<_Diary> createState() => _DiaryState();
}

class _DiaryState extends LoadState<_Diary> {
  List<Map<String, dynamic>> _entries = [];

  @override
  Future<void> fetch() async {
    _entries = await store.rows('SELECT * FROM diary_entries ORDER BY created_at DESC');
  }

  Future<void> _write() async {
    final saved = await Navigator.push<bool>(context, MaterialPageRoute(builder: (_) => const _Compose()));
    if (saved == true) reload();
  }

  @override
  Widget build(BuildContext context) => Scaffold(
        floatingActionButton: FloatingActionButton.extended(
            onPressed: _write, icon: const Icon(Icons.edit), label: const Text('Write')),
        body: list(() => [
              if (_entries.isEmpty) const Text('No entries yet.', style: TextStyle(color: inkSoft)),
              for (final e in _entries)
                Card(
                  child: ListTile(
                    title: Text((e['title'] as String).isEmpty ? stamp(e['created_at'] as String) : e['title'] as String),
                    subtitle: Text('${stamp(e['created_at'] as String)}\n${e['body']}',
                        maxLines: 3, overflow: TextOverflow.ellipsis),
                    onTap: () => Navigator.push(
                        context,
                        MaterialPageRoute(
                          builder: (_) => Scaffold(
                            appBar: AppBar(title: Text(stamp(e['created_at'] as String))),
                            body: SingleChildScrollView(
                              padding: const EdgeInsets.all(20),
                              child: SelectableText('${e['title']}\n\n${e['body']}'.trim(),
                                  style: const TextStyle(fontSize: 16, height: 1.5)),
                            ),
                          ),
                        )),
                  ),
                ),
            ]),
      );
}

class _Compose extends StatefulWidget {
  const _Compose();

  @override
  State<_Compose> createState() => _ComposeState();
}

class _ComposeState extends State<_Compose> {
  final _title = TextEditingController(), _body = TextEditingController();
  bool _busy = false;

  Future<void> _save() async {
    final body = _body.text.trim();
    if (body.isEmpty) return toast(context, 'Write something first.');
    setState(() => _busy = true);
    final pts = diaryPoints(body);
    final ok = await save(context, () async {
      await store.add('diary_entries', {'title': _title.text.trim(), 'body': body, 'created_at': nowIso()});
      await award(pts);
    }, done: 'Saved  +$pts pts');
    if (!mounted) return;
    setState(() => _busy = false);
    if (ok) Navigator.pop(context, true); // on failure the text stays here
  }

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(title: const Text('New entry'), actions: [
          ListenableBuilder(
            listenable: _body,
            builder: (_, _) => Center(child: Text('+${diaryPoints(_body.text)} pts  ')),
          ),
          IconButton(onPressed: _busy ? null : _save, icon: const Icon(Icons.check), tooltip: 'Save'),
        ]),
        body: Padding(
          padding: const EdgeInsets.all(16),
          child: Column(children: [
            TextField(
              controller: _title,
              textCapitalization: TextCapitalization.sentences,
              decoration: const InputDecoration(hintText: 'Title (optional)'),
            ),
            Expanded(
              child: TextField(
                controller: _body,
                autofocus: true,
                maxLines: null,
                expands: true,
                textAlignVertical: TextAlignVertical.top,
                textCapitalization: TextCapitalization.sentences,
                decoration: const InputDecoration(hintText: 'Dear diary…', border: InputBorder.none),
              ),
            ),
          ]),
        ),
      );
}

class _Thoughts extends StatefulWidget {
  const _Thoughts();

  @override
  State<_Thoughts> createState() => _ThoughtsState();
}

class _ThoughtsState extends LoadState<_Thoughts> {
  List<Map<String, dynamic>> _thoughts = [];
  final _input = TextEditingController();

  @override
  Future<void> fetch() async {
    _thoughts = await store.rows('SELECT * FROM thoughts ORDER BY created_at DESC');
  }

  Future<void> _add() async {
    final text = _input.text.trim();
    if (text.isEmpty) return;
    if (await save(context, () => store.add('thoughts', {'content': text, 'created_at': nowIso()}))) {
      _input.clear();
      reload();
    }
  }

  Future<void> _delete(Map<String, dynamic> t) async {
    if (await save(context, () => store.remove('thoughts', t['id'] as int))) reload();
  }

  @override
  Widget build(BuildContext context) => list(() => [
        Row(children: [
          Expanded(
            child: TextField(
              controller: _input,
              textCapitalization: TextCapitalization.sentences,
              decoration: const InputDecoration(hintText: 'A thought or something coming up…'),
              onSubmitted: (_) => _add(),
            ),
          ),
          IconButton(onPressed: _add, icon: const Icon(Icons.send, color: teal), tooltip: 'Add'),
        ]),
        const SizedBox(height: 8),
        for (final t in _thoughts)
          Card(
            child: ListTile(
              title: Text(t['content'] as String),
              subtitle: Text(stamp(t['created_at'] as String)),
              trailing: IconButton(
                  onPressed: () => _delete(t), icon: const Icon(Icons.close, color: inkSoft), tooltip: 'Delete'),
            ),
          ),
      ]);
}
