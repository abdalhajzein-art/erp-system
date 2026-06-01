# core/turbo_engine.py

from extensions import db

class TurboEngine:
    def __init__(self):
        self.engine = db.engine
        self.dialect = self.engine.dialect.name

    def _placeholder(self):
        return "?" if self.dialect == "sqlite" else "%s"

    def insert_many(self, table_name, rows):
        if not rows:
            return 0

        cols = sorted(rows[0].keys())
        ph = self._placeholder()

        cols_sql = ", ".join(cols)
        values_sql = ", ".join([ph for _ in cols])

        sql = f"INSERT INTO {table_name} ({cols_sql}) VALUES ({values_sql})"

        params = [[row.get(c) for c in cols] for row in rows]

        conn = self.engine.raw_connection()
        try:
            cur = conn.cursor()
            cur.executemany(sql, params)
            conn.commit()
        finally:
            cur.close()
            conn.close()

        return len(rows)

    def insert_one(self, table_name, row):
        return self.insert_many(table_name, [row])


# ❌ لا تنشئ TurboEngine هنا
# turbo_engine = TurboEngine()

# ✔ اتركه None
turbo_engine = None