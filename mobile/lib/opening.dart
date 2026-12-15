import 'dart:async';

import 'package:flutter/material.dart';

import 'theme.dart';

const openingLine = 'Every move has a cost.\nThink about the future cost before doing anything.';

/// Black screen that types [openingLine], holds it, then fades into [child]. Tap skips.
class Opening extends StatefulWidget {
  const Opening({super.key, required this.child});

  final Widget child;

  @override
  State<Opening> createState() => _OpeningState();
}

class _OpeningState extends State<Opening> {
  var _typed = 0;
  var _done = false;
  Timer? _timer;

  @override
  void initState() {
    super.initState();
    _timer = Timer.periodic(const Duration(milliseconds: 40), (t) {
      if (_typed < openingLine.length) return setState(() => _typed++);
      t.cancel();
      _timer = Timer(const Duration(milliseconds: 1500), _finish);
    });
  }

  void _finish() {
    _timer?.cancel();
    if (mounted) setState(() => _done = true);
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final typed = MediaQuery.disableAnimationsOf(context) ? openingLine.length : _typed;
    const style = TextStyle(fontSize: 22, height: 1.5, color: cream);
    return AnimatedSwitcher(
      duration: const Duration(milliseconds: 600),
      child: _done
          ? widget.child
          : GestureDetector(
              key: const ValueKey('opening'),
              onTap: _finish,
              child: Scaffold(
                backgroundColor: Colors.black,
                body: Center(
                  child: Padding(
                    padding: const EdgeInsets.all(32),
                    // whole line laid out from the start (rest transparent) so words don't jump while typing
                    child: Text.rich(
                      TextSpan(style: style, children: [
                        TextSpan(text: openingLine.substring(0, typed)),
                        TextSpan(
                            text: openingLine.substring(typed),
                            style: const TextStyle(color: Colors.transparent)),
                      ]),
                      textAlign: TextAlign.center,
                    ),
                  ),
                ),
              ),
            ),
    );
  }
}
