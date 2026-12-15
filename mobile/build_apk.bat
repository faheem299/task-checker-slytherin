@echo off
rem Builds the release APK with the Supabase keys and saves it as newday.apk
cd /d "%~dp0"
call flutter build apk --dart-define-from-file=supabase.json || exit /b 1
copy /y build\app\outputs\flutter-apk\app-release.apk build\app\outputs\flutter-apk\newday.apk >nul
echo.
echo Ready: %cd%\build\app\outputs\flutter-apk\newday.apk
