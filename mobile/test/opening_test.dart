import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:overlay/opening.dart';

void main() {
  testWidgets('opening types the line, then shows the app', (tester) async {
    await tester.pumpWidget(const MaterialApp(home: Opening(child: Text('app'))));
    expect(find.text('app'), findsNothing);
    for (var i = 0; i < 70; i++) {
      await tester.pump(const Duration(milliseconds: 100)); // 3s typing + 1.5s hold + fade
    }
    expect(find.text('app'), findsOneWidget);
    expect(find.byKey(const ValueKey('opening')), findsNothing);
  });

  testWidgets('tap skips the opening', (tester) async {
    await tester.pumpWidget(const MaterialApp(home: Opening(child: Text('app'))));
    await tester.tap(find.byKey(const ValueKey('opening')));
    await tester.pumpAndSettle();
    expect(find.text('app'), findsOneWidget);
  });
}
