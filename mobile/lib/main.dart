import 'package:flutter/material.dart';
import 'package:path/path.dart' show join;
import 'package:sqflite/sqflite.dart' show databaseFactory, getDatabasesPath;
import 'package:supabase_flutter/supabase_flutter.dart';

import 'data.dart';
import 'journal_page.dart';
import 'log_page.dart';
import 'opening.dart';
import 'planner_page.dart';
import 'store.dart';
import 'sync.dart';
import 'theme.dart';
import 'today_page.dart';

// Passed at build time: --dart-define-from-file=supabase.json (see SETUP.md)
const _url = String.fromEnvironment('SUPABASE_URL');
const _key = String.fromEnvironment('SUPABASE_PUBLISHABLE_KEY');

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  if (_url.isNotEmpty) {
    await Supabase.initialize(url: _url, publishableKey: _key);
    store = await Store.open(databaseFactory, join(await getDatabasesPath(), 'newday.db'));
    sync = SyncEngine(store, SupabaseRemote());
    store.onChange = sync.run; // send each change as soon as it's made (if online)
  }
  runApp(const OverlayApp());
}

class OverlayApp extends StatelessWidget {
  const OverlayApp({super.key});

  @override
  Widget build(BuildContext context) => MaterialApp(
        title: 'New day',
        theme: appTheme,
        home: Opening(
          child: _url.isEmpty
              ? const Scaffold(
                  body: Center(
                    child: Padding(
                      padding: EdgeInsets.all(24),
                      child: Text('This build has no Supabase keys.\n'
                          'Build with --dart-define-from-file=supabase.json (see SETUP.md).'),
                    ),
                  ),
                )
              : StreamBuilder<AuthState>(
                  stream: db.auth.onAuthStateChange,
                  builder: (_, _) => db.auth.currentSession == null ? const LoginPage() : const HomeShell(),
                ),
        ),
      );
}

class LoginPage extends StatefulWidget {
  const LoginPage({super.key});

  @override
  State<LoginPage> createState() => _LoginPageState();
}

class _LoginPageState extends State<LoginPage> {
  final _email = TextEditingController(), _password = TextEditingController();
  String? _error;
  bool _busy = false;

  Future<void> _signIn() async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await db.auth.signInWithPassword(email: _email.text.trim(), password: _password.text);
    } on AuthException catch (e) {
      _error = e.message;
    } catch (_) {
      _error = 'Couldn\'t connect — check your internet.';
    }
    if (mounted) setState(() => _busy = false);
  }

  @override
  Widget build(BuildContext context) => Scaffold(
        body: SafeArea(
          child: ListView(padding: const EdgeInsets.all(24), children: [
            const SizedBox(height: 48),
            const Text('Sign in', style: TextStyle(fontSize: 28, fontWeight: FontWeight.bold, color: slate)),
            const SizedBox(height: 24),
            TextField(
              controller: _email,
              keyboardType: TextInputType.emailAddress,
              autofillHints: const [AutofillHints.email],
              decoration: const InputDecoration(labelText: 'Email'),
            ),
            TextField(
              controller: _password,
              obscureText: true,
              autofillHints: const [AutofillHints.password],
              decoration: const InputDecoration(labelText: 'Password'),
              onSubmitted: (_) => _signIn(),
            ),
            if (_error != null)
              Padding(
                padding: const EdgeInsets.only(top: 12),
                child: Text(_error!, style: const TextStyle(color: terracotta)),
              ),
            const SizedBox(height: 24),
            FilledButton(onPressed: _busy ? null : _signIn, child: const Text('Sign in')),
          ]),
        ),
      );
}

class HomeShell extends StatefulWidget {
  const HomeShell({super.key});

  @override
  State<HomeShell> createState() => _HomeShellState();
}

class _HomeShellState extends State<HomeShell> with WidgetsBindingObserver {
  int _tab = 0;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    sync.start(); // first download / send anything waiting, then retry every 30 s
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    sync.stop();
    super.dispose();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed) {
      appResumed.value++;
      sync.run(); // send what's waiting, pick up desktop changes
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
        body: const [TodayPage(), LogPage(), PlannerPage(), JournalPage()][_tab],
        bottomNavigationBar: NavigationBar(
          selectedIndex: _tab,
          onDestinationSelected: (i) => setState(() => _tab = i),
          destinations: const [
            NavigationDestination(icon: Icon(Icons.today), label: 'Today'),
            NavigationDestination(icon: Icon(Icons.account_balance_wallet_outlined), label: 'Log'),
            NavigationDestination(icon: Icon(Icons.calendar_view_week), label: 'Planner'),
            NavigationDestination(icon: Icon(Icons.menu_book_outlined), label: 'Journal'),
          ],
        ),
      );
}
