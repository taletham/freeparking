import psycopg2
from api.mock_client import MockClient


class PostgresClient(MockClient):

    def __init__(self, database_url):
        self.database_url = database_url

        # Load the existing demo data first
        super().__init__()

        # Create the database table and load parking lots
        with psycopg2.connect(self.database_url) as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS parking_lots (
                        id INTEGER PRIMARY KEY,
                        name TEXT NOT NULL,
                        x INTEGER NOT NULL,
                        y INTEGER NOT NULL,
                        width INTEGER NOT NULL,
                        height INTEGER NOT NULL,
                        available INTEGER NOT NULL,
                        total INTEGER NOT NULL
                    )
                """)

                for lot in self.lots:
                    cur.execute("""
                        INSERT INTO parking_lots
                        (id, name, x, y, width, height, available, total)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (id) DO NOTHING
                    """, (
                        lot["id"], lot["name"], lot["x"],
                        lot["y"], lot["width"], lot["height"],
                        lot["available"], lot["total"]
                    ))

                cur.execute("""
                    SELECT id, name, x, y, width, height, available, total
                    FROM parking_lots ORDER BY id
                """)

                rows = cur.fetchall()

                self.lots = [
                    {
                        "id": r[0], "name": r[1],
                        "x": r[2], "y": r[3],
                        "width": r[4], "height": r[5],
                        "available": r[6], "total": r[7]
                    }
                    for r in rows
                ]

    def save_lot(self, lot_id):
        lot = self._find_lot(lot_id)

        with psycopg2.connect(self.database_url) as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    UPDATE parking_lots
                    SET available = %s
                    WHERE id = %s
                """, (lot["available"], lot_id))

    def check_in(self, lot_id):
        result = super().check_in(lot_id)
        self.save_lot(lot_id)
        return result

    def update_lot_availability(self, lot_id, available):
        result = super().update_lot_availability(lot_id, available)
        self.save_lot(lot_id)
        return result
