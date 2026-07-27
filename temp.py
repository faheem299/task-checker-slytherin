import sqlite3
from datetime import date

conn = sqlite3.connect('tasks.db')

# Reset today's progress for all ibadah items
today = date.today().isoformat()
conn.execute("DELETE FROM ibadah_progress WHERE day = ?;", (today,))
conn.commit()
conn.close()
print('Zikr progress reset for today.')