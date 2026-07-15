"""Persistență în SQLite: istoric congestie, alerte."""

import sqlite3
import time
from pathlib import Path
from models import Alerta


class BazaDeDate:
    def __init__(self, cale: str = "trafic.db"):
        self.cale = cale
        self.conn = sqlite3.connect(self.cale)
        self._creeaza_tabele()

    def _creeaza_tabele(self):
        cur = self.conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS masuratori (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp REAL,
                drum_id TEXT,
                drum_nume TEXT,
                congestie REAL,
                viteza_kmh REAL
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS alerte (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp REAL,
                nivel TEXT,
                drum_id TEXT,
                mesaj TEXT
            )
        """)
        self.conn.commit()

    def salveaza_masuratori(self, drumuri, timestamp: float | None = None):
        ts = timestamp or time.time()
        cur = self.conn.cursor()
        cur.executemany(
            "INSERT INTO masuratori (timestamp, drum_id, drum_nume, congestie, viteza_kmh) "
            "VALUES (?, ?, ?, ?, ?)",
            [(ts, d.id, d.nume, d.congestie, d.viteza_medie_kmh) for d in drumuri]
        )
        self.conn.commit()

    def salveaza_alerta(self, alerta: Alerta):
        cur = self.conn.cursor()
        cur.execute(
            "INSERT INTO alerte (timestamp, nivel, drum_id, mesaj) VALUES (?, ?, ?, ?)",
            (alerta.timestamp, alerta.nivel, alerta.drum_id, alerta.mesaj)
        )
        self.conn.commit()

    def numar_masuratori(self) -> int:
        cur = self.conn.cursor()
        return cur.execute("SELECT COUNT(*) FROM masuratori").fetchone()[0]

    def numar_alerte(self) -> int:
        cur = self.conn.cursor()
        return cur.execute("SELECT COUNT(*) FROM alerte").fetchone()[0]

    def congestie_medie_pe_drum(self):
        cur = self.conn.cursor()
        return cur.execute("""
            SELECT drum_nume, AVG(congestie) as medie, MAX(congestie) as maxim
            FROM masuratori GROUP BY drum_id ORDER BY medie DESC
        """).fetchall()

    def serie_congestie_medie_globala(self):
        cur = self.conn.cursor()
        return cur.execute("""
            SELECT timestamp, AVG(congestie) FROM masuratori
            GROUP BY timestamp ORDER BY timestamp ASC
        """).fetchall()

    def ultimele_alerte(self, n: int = 10):
        cur = self.conn.cursor()
        return cur.execute(
            "SELECT timestamp, nivel, mesaj FROM alerte ORDER BY timestamp DESC LIMIT ?", (n,)
        ).fetchall()

    def inchide(self):
        self.conn.close()
