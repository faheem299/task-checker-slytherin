# Desktop + phone setup

The overlay and the Android app share one Supabase database.

## 1. Create the database (once)

1. Make a free project at supabase.com. Pick the region closest to you, and keep the database password somewhere safe.
2. **Create your login:** go to Authentication → Users → *Add user* → *Create new user*. Enter your email and a password, and tick *Auto Confirm*.
   The **first** user in this list owns all the data; any later account sees nothing.
3. Turn off sign-ups: go to Authentication → Sign In / Providers and switch off *Allow new users to sign up*.

## 2. Desktop

1. In the dashboard, click **Connect**, choose the **Direct (Connection string)** tile, set the method to **Session pooler**, and copy the string.
   Put your database password in it, then paste it as one line into `db_url.txt` in this folder. That file is git-ignored.
   If the password contains `@ # / ? %`, either reset it (Project Settings → Database) to letters and numbers only, or URL-encode those characters.
2. Quit the overlay (Ctrl+Q), then copy your existing data up. This runs once:
   ```
   python backend/setup_supabase.py
   ```
   It only reads `tasks.db`, which stays where it is as a backup and is no longer used.
3. Start the overlay as usual with `overlay.bat`.

## 3. Phone

1. Copy `mobile/supabase.example.json` to `mobile/supabase.json`, which is also git-ignored. Fill it in from Project Settings → API Keys (the project URL and the **publishable** key).
2. Build and install:
   ```
   cd mobile
   flutter build apk --dart-define-from-file=supabase.json
   ```
   Copy `mobile/build/app/outputs/flutter-apk/app-release.apk` to the phone and open it. Or plug the phone in with USB debugging on and run `flutter install`.
3. Sign in with the email and password from step 1.2.

## Good to know

- Both apps need internet. The desktop shows phone changes at its next one-minute refresh, or when you open a popup. The phone reloads when you switch tabs, pull down, or come back to the app.
- If the desktop is offline, it shows a "Not saved" message rather than crashing. At login it keeps trying to connect for up to 5 minutes.
- If you add a new table to the desktop later, paste `backend/supabase_security.sql` into the Supabase SQL editor and run it, so the phone can use the new table.
- Free Supabase projects pause after about a week with no use. If yours pauses, press *Restore* in the dashboard.
