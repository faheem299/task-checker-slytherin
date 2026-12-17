// Deep/shallow task bits shared by the Today and Planner tabs.
import 'package:flutter/material.dart';

import 'data.dart';
import 'rules.dart';
import 'theme.dart';

/// Marks [task] done, with its points (on the phone now; on Supabase once,
/// and not at all if the desktop already finished it).
Future<void> finishTask(Map<String, dynamic> task) =>
    store.finishTask(task['id'] as int, taskPoints(task['kind'] as String, task['priority'] as int));

const priorityNames = {1: 'High', 2: 'Medium', 3: 'Low'};
const priorityColors = {1: terracotta, 2: mustard, 3: teal};

/// Date picker, then time picker. Null if either is cancelled.
Future<DateTime?> _pickDateTime(BuildContext ctx, DateTime value) async {
  final d = await showDatePicker(
      context: ctx, initialDate: value, firstDate: DateTime(2020), lastDate: DateTime(2100));
  if (d == null || !ctx.mounted) return null;
  final t = await showTimePicker(context: ctx, initialTime: TimeOfDay.fromDateTime(value));
  return t == null ? null : DateTime(d.year, d.month, d.day, t.hour, t.minute);
}

/// Asks for a new deep or shallow task; returns the row to insert, or null.
/// From the planner, [day] is the planned day: the task joins the daily list then
/// (a deep task on its start day).
Future<Map<String, dynamic>?> askTask(BuildContext context, String kind, {DateTime? day}) async {
  final deep = kind == 'deep';
  final title = TextEditingController();
  var priority = 2;
  var start = defaultStart(DateTime.now(), day);
  var finish = start.add(const Duration(hours: 1));
  final added = await showDialog<bool>(
    context: context,
    builder: (ctx) => StatefulBuilder(builder: (ctx, setDialog) {
      final valid = !deep || finish.isAfter(start);
      Widget when(String label, DateTime value, void Function(DateTime) set) => ListTile(
            contentPadding: EdgeInsets.zero,
            title: Text(label),
            trailing: Text(stamp(value.toIso8601String())),
            onTap: () async {
              final picked = await _pickDateTime(ctx, value);
              if (picked != null) setDialog(() => set(picked));
            },
          );
      return AlertDialog(
        title: Text('${deep ? 'Deep' : 'Shallow'} work${day == null ? '' : ' for ${dayLabel(day)}'}'),
        content: Column(mainAxisSize: MainAxisSize.min, children: [
          TextField(controller: title, autofocus: true, textCapitalization: TextCapitalization.sentences),
          const SizedBox(height: 16),
          SegmentedButton<int>(
            segments: [for (final e in priorityNames.entries) ButtonSegment(value: e.key, label: Text(e.value))],
            selected: {priority},
            onSelectionChanged: (s) => setDialog(() => priority = s.first),
          ),
          if (deep) ...[
            const SizedBox(height: 8),
            when('Start', start, (v) => start = v),
            when('Finish', finish, (v) => finish = v),
            if (!valid) const Text('Finish must be after start', style: TextStyle(color: terracotta)),
          ],
        ]),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Cancel')),
          FilledButton(onPressed: valid ? () => Navigator.pop(ctx, true) : null, child: const Text('Add')),
        ],
      );
    }),
  );
  if (added != true || title.text.trim().isEmpty) return null;
  return {
    'title': title.text.trim(),
    'priority': priority,
    'kind': kind,
    if (deep) 'started_at': start.toIso8601String(),
    if (deep) 'duration_mins': finish.difference(start).inMinutes,
    if (day != null) 'plan_day': isoDay(deep ? start : day),
  };
}
