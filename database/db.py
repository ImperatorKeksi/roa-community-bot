"""
=============================================================================
PROJEKT:        Republic of Aurek Community (ROA) Discord Bot
DATEI:          database/db.py
BESCHREIBUNG:   Asynchrones SQLite-Datenbankmodul (aiosqlite) mit WAL-Modus.
                Ermöglicht 100% In-Discord-Konfiguration ohne manuelle
                Dateimanipulation. Verwaltet Server-Einstellungen,
                Ranglisten-Rotator, Einheiten-Roster, Enterprise-Tickets,
                temporäre Voice-Channels, Zahlenspiel und Geburtstage.

SERVER:         Republic of Aurek Community (Star Wars GAR Roleplay)
ENTWICKLER:     Imperator Keksi
DISCORD-ID:     660922908427812885
GITHUB-REPO:    https://github.com/ImperatorKeksi/roa-community-bot
LIZENZ:         Open-Source (MIT)
=============================================================================
"""

import os
import aiosqlite
import logging
from typing import Optional, Dict, Any, List

logger = logging.getLogger("roa.database")

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "roa_community.db")


class Database:
    def __init__(self, db_path: str = DB_PATH):
        self.db_path = db_path
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)

    async def init(self):
        """Initialisiert alle benötigten Tabellen in der SQLite-Datenbank mit optimierten Performance-Pragmas"""
        async with aiosqlite.connect(self.db_path) as db:
            # IT-Systemelektroniker Performance- & Stabilitätsoptimierungen:
            await db.execute("PRAGMA journal_mode=WAL;")       # Write-Ahead Logging für parallele Lese-/Schreibzugriffe
            await db.execute("PRAGMA synchronous=NORMAL;")     # Reduziert Disk-I/O Wartezeiten ohne Datenverlustrisiko
            await db.execute("PRAGMA busy_timeout=5000;")      # Verhindert 'Database is locked' Timeouts bei parallelen Zugriffen
            await db.execute("PRAGMA foreign_keys=ON;")        # Referentielle Integrität sicherstellen
            
            # 1. Gilden-Einstellungen (Willkommen, Abschied, Tickets, Voice, Zahlenspiel, Geburtstage)
            await db.execute("""
                CREATE TABLE IF NOT EXISTS guild_settings (
                    guild_id INTEGER PRIMARY KEY,
                    welcome_channel_id INTEGER,
                    welcome_message TEXT,
                    welcome_enabled INTEGER DEFAULT 0,
                    leave_channel_id INTEGER,
                    leave_message TEXT,
                    leave_enabled INTEGER DEFAULT 0,
                    ticket_category_id INTEGER,
                    ticket_logs_channel_id INTEGER,
                    ticket_ratings_channel_id INTEGER,
                    ticket_support_role_id INTEGER,
                    ticket_role_support INTEGER,
                    ticket_role_team INTEGER,
                    ticket_role_bauteam INTEGER,
                    ticket_role_eventteam INTEGER,
                    ticket_role_skin INTEGER,
                    voice_hub_channel_id INTEGER,
                    voice_category_id INTEGER,
                    counting_channel_id INTEGER,
                    counting_current INTEGER DEFAULT 0,
                    counting_last_user_id INTEGER DEFAULT 0,
                    counting_highscore INTEGER DEFAULT 0,
                    birthday_channel_id INTEGER,
                    birthday_role_id INTEGER,
                    birthday_message_id INTEGER,
                    github_url TEXT,
                    server_logs_channel_id INTEGER
                )
            """)

            # 1b. Schema-Migration falls Spalten in bestehender DB fehlen
            columns_to_add = [
                ("ticket_role_support", "INTEGER"),
                ("ticket_role_team", "INTEGER"),
                ("ticket_role_bauteam", "INTEGER"),
                ("ticket_role_eventteam", "INTEGER"),
                ("ticket_role_skin", "INTEGER"),
                ("ticket_role_einheit", "INTEGER"),
                ("birthday_channel_id", "INTEGER"),
                ("birthday_role_id", "INTEGER"),
                ("birthday_message_id", "INTEGER"),
                ("github_url", "TEXT"),
                ("skin_template_url", "TEXT"),
                ("server_logs_channel_id", "INTEGER"),
                ("ticket_transcripts_channel_id", "INTEGER"),
                ("bot_trapping_channel_id", "INTEGER"),
                ("warteraum_channel_id", "INTEGER"),
                ("warteraum_volume", "REAL")
            ]
            for col_name, col_type in columns_to_add:
                try:
                    await db.execute(f"ALTER TABLE guild_settings ADD COLUMN {col_name} {col_type}")
                except Exception:
                    pass  # Spalte existiert bereits

            # 7. Geburtstage der Spieler
            await db.execute("""
                CREATE TABLE IF NOT EXISTS birthdays (
                    user_id INTEGER NOT NULL,
                    guild_id INTEGER NOT NULL,
                    day INTEGER NOT NULL,
                    month INTEGER NOT NULL,
                    year INTEGER,
                    last_congratulated_year INTEGER DEFAULT 0,
                    PRIMARY KEY (user_id, guild_id)
                )
            """)

            # Performance-Indizes für Geburtstage
            await db.execute("CREATE INDEX IF NOT EXISTS idx_birthdays_today ON birthdays (day, month);")
            await db.execute("CREATE INDEX IF NOT EXISTS idx_birthdays_lookup ON birthdays (guild_id, month, day);")

            # 2. Ranglisten-Embed Einstellungen (3-Minuten-Rotation)
            await db.execute("""
                CREATE TABLE IF NOT EXISTS rangliste_settings (
                    guild_id INTEGER PRIMARY KEY,
                    channel_id INTEGER,
                    message_id INTEGER,
                    current_index INTEGER DEFAULT 0,
                    is_paused INTEGER DEFAULT 0,
                    pause_reason TEXT,
                    pinned_faction TEXT,
                    last_switch_timestamp INTEGER DEFAULT 0
                )
            """)

            # 3. Einheiten-Verwaltung (/einheitsetzen)
            await db.execute("""
                CREATE TABLE IF NOT EXISTS unit_members (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    guild_id INTEGER NOT NULL,
                    unit_name TEXT NOT NULL,
                    position TEXT NOT NULL,
                    discord_user_id INTEGER NOT NULL,
                    discord_user_name TEXT,
                    ic_name TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(guild_id, unit_name, discord_user_id)
                )
            """)

            # 3b. Einheiten-Status-Slots (Aktueller Stand der Einheiten: Besetzt, Frei, Gesperrt, Testzeit)
            await db.execute("""
                CREATE TABLE IF NOT EXISTS unit_slots (
                    guild_id INTEGER NOT NULL,
                    unit_name TEXT NOT NULL,
                    position TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'Frei',
                    discord_user_id INTEGER,
                    discord_user_name TEXT,
                    ic_name TEXT,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (guild_id, unit_name, position)
                )
            """)

            # 4. Automatische Live-Roster-Embeds für Einheiten
            await db.execute("""
                CREATE TABLE IF NOT EXISTS unit_rosters (
                    guild_id INTEGER NOT NULL,
                    channel_id INTEGER NOT NULL,
                    message_id INTEGER NOT NULL,
                    unit_name TEXT NOT NULL,
                    PRIMARY KEY (guild_id, channel_id, unit_name)
                )
            """)

            # 5. Tickets
            await db.execute("""
                CREATE TABLE IF NOT EXISTS tickets (
                    channel_id INTEGER PRIMARY KEY,
                    guild_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    ticket_type TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    claimed_by_id INTEGER,
                    status TEXT DEFAULT 'open',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            await db.execute("CREATE INDEX IF NOT EXISTS idx_tickets_user_status ON tickets (guild_id, user_id, status);")

            # 6. Temporäre Voice-Kanäle
            await db.execute("""
                CREATE TABLE IF NOT EXISTS temp_voice_channels (
                    channel_id INTEGER PRIMARY KEY,
                    guild_id INTEGER NOT NULL,
                    owner_id INTEGER NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # 6b. Custom Skin Ticket Konfiguration
            await db.execute("""
                CREATE TABLE IF NOT EXISTS ticket_skin_config (
                    channel_id INTEGER PRIMARY KEY,
                    model TEXT,
                    attachments TEXT,
                    delivered INTEGER DEFAULT 0,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # 7. Entbannungsanträge & Bans
            await db.execute("""
                CREATE TABLE IF NOT EXISTS ban_appeals (
                    user_id INTEGER PRIMARY KEY,
                    guild_id INTEGER,
                    ban_reason TEXT,
                    banned_by_id INTEGER,
                    banned_by_name TEXT,
                    banned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    appeal_submitted INTEGER DEFAULT 0,
                    appeal_at TIMESTAMP,
                    ingame_name TEXT,
                    appeal_notes TEXT
                )
            """)

            await db.commit()
            logger.info("Datenbank erfolgreich initialisiert (%s)", self.db_path)

    # ==========================
    # GUILD SETTINGS
    # ==========================
    async def get_settings(self, guild_id: int) -> Dict[str, Any]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute("SELECT * FROM guild_settings WHERE guild_id = ?", (guild_id,))
            row = await cursor.fetchone()
            if row:
                return dict(row)
            
            # Standard anlegen falls noch nicht vorhanden
            await db.execute("INSERT OR IGNORE INTO guild_settings (guild_id) VALUES (?)", (guild_id,))
            await db.commit()
            cursor = await db.execute("SELECT * FROM guild_settings WHERE guild_id = ?", (guild_id,))
            new_row = await cursor.fetchone()
            return dict(new_row) if new_row else {}

    async def update_settings(self, guild_id: int, **kwargs):
        if not kwargs:
            return
        keys = list(kwargs.keys())
        values = list(kwargs.values())
        set_clause = ", ".join(f"{k} = ?" for k in keys)
        
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("INSERT OR IGNORE INTO guild_settings (guild_id) VALUES (?)", (guild_id,))
            await db.execute(f"UPDATE guild_settings SET {set_clause} WHERE guild_id = ?", values + [guild_id])
            await db.commit()

    # ==========================
    # RANGLISTE ROTATOR
    # ==========================
    async def get_rangliste_settings(self, guild_id: int) -> Optional[Dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute("SELECT * FROM rangliste_settings WHERE guild_id = ?", (guild_id,))
            row = await cursor.fetchone()
            return dict(row) if row else None

    async def set_rangliste_settings(self, guild_id: int, channel_id: int, message_id: int):
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                INSERT INTO rangliste_settings (guild_id, channel_id, message_id, current_index, is_paused)
                VALUES (?, ?, ?, 0, 0)
                ON CONFLICT(guild_id) DO UPDATE SET
                    channel_id = excluded.channel_id,
                    message_id = excluded.message_id
            """, (guild_id, channel_id, message_id))
            await db.commit()

    async def update_rangliste(self, guild_id: int, **kwargs):
        if not kwargs:
            return
        keys = list(kwargs.keys())
        values = list(kwargs.values())
        set_clause = ", ".join(f"{k} = ?" for k in keys)
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(f"UPDATE rangliste_settings SET {set_clause} WHERE guild_id = ?", values + [guild_id])
            await db.commit()

    async def get_all_active_ranglisten(self) -> List[Dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute("SELECT * FROM rangliste_settings WHERE channel_id IS NOT NULL AND message_id IS NOT NULL")
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]

    # ==========================
    # EINHEITEN SYSTEM
    # ==========================
    async def set_unit_member(self, guild_id: int, unit_name: str, position: str, user_id: int, user_name: str, ic_name: str):
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                INSERT INTO unit_members (guild_id, unit_name, position, discord_user_id, discord_user_name, ic_name)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(guild_id, unit_name, discord_user_id) DO UPDATE SET
                    position = excluded.position,
                    discord_user_name = excluded.discord_user_name,
                    ic_name = excluded.ic_name
            """, (guild_id, unit_name, position, user_id, user_name, ic_name))
            await db.commit()

    async def remove_unit_member(self, guild_id: int, unit_name: str, user_id: int) -> bool:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("DELETE FROM unit_members WHERE guild_id = ? AND unit_name = ? AND discord_user_id = ?", 
                                     (guild_id, unit_name, user_id))
            await db.commit()
            return cursor.rowcount > 0

    async def get_unit_members(self, guild_id: int, unit_name: Optional[str] = None) -> List[Dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            if unit_name:
                cursor = await db.execute("""
                    SELECT * FROM unit_members 
                    WHERE guild_id = ? AND LOWER(unit_name) = LOWER(?)
                    ORDER BY CASE 
                        WHEN position LIKE '%Leitung%' AND position NOT LIKE '%Stellv%' THEN 1
                        WHEN position LIKE '%Stellv%' THEN 2
                        ELSE 3
                    END, ic_name ASC
                """, (guild_id, unit_name))
            else:
                cursor = await db.execute("""
                    SELECT * FROM unit_members 
                    WHERE guild_id = ?
                    ORDER BY unit_name ASC, CASE 
                        WHEN position LIKE '%Leitung%' AND position NOT LIKE '%Stellv%' THEN 1
                        WHEN position LIKE '%Stellv%' THEN 2
                        ELSE 3
                    END, ic_name ASC
                """, (guild_id,))
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]

    async def get_all_units(self, guild_id: int) -> List[str]:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("SELECT DISTINCT unit_name FROM unit_members WHERE guild_id = ? ORDER BY unit_name ASC", (guild_id,))
            rows = await cursor.fetchall()
            return [r[0] for r in rows]

    async def register_unit_roster_message(self, guild_id: int, channel_id: int, message_id: int, unit_name: str):
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                INSERT INTO unit_rosters (guild_id, channel_id, message_id, unit_name)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(guild_id, channel_id, unit_name) DO UPDATE SET
                    message_id = excluded.message_id
            """, (guild_id, channel_id, message_id, unit_name))
            await db.commit()

    async def set_unit_slot(self, guild_id: int, unit_name: str, position: str, status: str, 
                            user_id: Optional[int] = None, user_name: Optional[str] = None, ic_name: Optional[str] = None):
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                INSERT INTO unit_slots (guild_id, unit_name, position, status, discord_user_id, discord_user_name, ic_name, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(guild_id, unit_name, position) DO UPDATE SET
                    status = excluded.status,
                    discord_user_id = excluded.discord_user_id,
                    discord_user_name = excluded.discord_user_name,
                    ic_name = excluded.ic_name,
                    updated_at = CURRENT_TIMESTAMP
            """, (guild_id, unit_name, position, status, user_id, user_name, ic_name))
            await db.commit()

    async def get_unit_slots(self, guild_id: int, unit_name: Optional[str] = None) -> List[Dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            if unit_name:
                cursor = await db.execute("SELECT * FROM unit_slots WHERE guild_id = ? AND LOWER(unit_name) = LOWER(?)", (guild_id, unit_name))
            else:
                cursor = await db.execute("SELECT * FROM unit_slots WHERE guild_id = ?", (guild_id,))
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]

    async def reset_unit_slot(self, guild_id: int, unit_name: str, position: str) -> bool:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("""
                INSERT INTO unit_slots (guild_id, unit_name, position, status, discord_user_id, discord_user_name, ic_name, updated_at)
                VALUES (?, ?, ?, 'Frei', NULL, NULL, NULL, CURRENT_TIMESTAMP)
                ON CONFLICT(guild_id, unit_name, position) DO UPDATE SET
                    status = 'Frei',
                    discord_user_id = NULL,
                    discord_user_name = NULL,
                    ic_name = NULL,
                    updated_at = CURRENT_TIMESTAMP
            """, (guild_id, unit_name, position))
            await db.commit()
            return cursor.rowcount > 0

    async def get_unit_rosters(self, guild_id: int, unit_name: Optional[str] = None) -> List[Dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            if unit_name:
                cursor = await db.execute("SELECT * FROM unit_rosters WHERE guild_id = ? AND (unit_name = ? OR unit_name = 'ALL')", 
                                         (guild_id, unit_name))
            else:
                cursor = await db.execute("SELECT * FROM unit_rosters WHERE guild_id = ?", (guild_id,))
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]

    # ==========================
    # TICKETS
    # ==========================
    async def create_ticket(self, channel_id: int, guild_id: int, user_id: int, ticket_type: str, reason: str):
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                INSERT INTO tickets (channel_id, guild_id, user_id, ticket_type, reason, status)
                VALUES (?, ?, ?, ?, ?, 'open')
            """, (channel_id, guild_id, user_id, ticket_type, reason))
            await db.commit()

    async def get_ticket(self, channel_id: int) -> Optional[Dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute("SELECT * FROM tickets WHERE channel_id = ?", (channel_id,))
            row = await cursor.fetchone()
            return dict(row) if row else None

    async def update_ticket(self, channel_id: int, **kwargs):
        if not kwargs:
            return
        keys = list(kwargs.keys())
        values = list(kwargs.values())
        set_clause = ", ".join(f"{k} = ?" for k in keys)
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(f"UPDATE tickets SET {set_clause} WHERE channel_id = ?", values + [channel_id])
            await db.commit()

    async def delete_ticket(self, channel_id: int):
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("DELETE FROM tickets WHERE channel_id = ?", (channel_id,))
            await db.execute("DELETE FROM ticket_skin_config WHERE channel_id = ?", (channel_id,))
            await db.commit()

    # ==========================
    # TICKET SKIN CONFIG
    # ==========================
    async def set_skin_config(self, channel_id: int, model: Optional[str] = None, attachments: Optional[str] = None, delivered: Optional[int] = None):
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                INSERT INTO ticket_skin_config (channel_id, model, attachments, delivered)
                VALUES (?, ?, ?, COALESCE(?, 0))
                ON CONFLICT(channel_id) DO UPDATE SET
                    model = COALESCE(?, model),
                    attachments = COALESCE(?, attachments),
                    delivered = COALESCE(?, delivered),
                    updated_at = CURRENT_TIMESTAMP
            """, (channel_id, model, attachments, delivered, model, attachments, delivered))
            await db.commit()

    async def get_skin_config(self, channel_id: int) -> Dict[str, Any]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute("SELECT * FROM ticket_skin_config WHERE channel_id = ?", (channel_id,))
            row = await cursor.fetchone()
            return dict(row) if row else {}

    # ==========================
    # BAN APPEALS / ENTBANNUNG
    # ==========================
    async def save_ban_record(self, user_id: int, guild_id: int, ban_reason: Optional[str] = None, banned_by_id: Optional[int] = None, banned_by_name: Optional[str] = None):
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                INSERT INTO ban_appeals (user_id, guild_id, ban_reason, banned_by_id, banned_by_name)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    guild_id = excluded.guild_id,
                    ban_reason = excluded.ban_reason,
                    banned_by_id = excluded.banned_by_id,
                    banned_by_name = excluded.banned_by_name,
                    banned_at = CURRENT_TIMESTAMP
            """, (user_id, guild_id, ban_reason, banned_by_id, banned_by_name))
            await db.commit()

    async def get_ban_record(self, user_id: int) -> Optional[Dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute("SELECT * FROM ban_appeals WHERE user_id = ?", (user_id,))
            row = await cursor.fetchone()
            return dict(row) if row else None

    async def set_appeal_submitted(self, user_id: int, ingame_name: str, notes: str):
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                UPDATE ban_appeals
                SET appeal_submitted = 1,
                    appeal_at = CURRENT_TIMESTAMP,
                    ingame_name = ?,
                    appeal_notes = ?
                WHERE user_id = ?
            """, (ingame_name, notes, user_id))
            await db.commit()

    # ==========================
    # TEMP VOICE CHANNELS
    # ==========================
    async def add_temp_voice(self, channel_id: int, guild_id: int, owner_id: int):
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("INSERT INTO temp_voice_channels (channel_id, guild_id, owner_id) VALUES (?, ?, ?)",
                             (channel_id, guild_id, owner_id))
            await db.commit()

    async def get_temp_voice(self, channel_id: int) -> Optional[Dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute("SELECT * FROM temp_voice_channels WHERE channel_id = ?", (channel_id,))
            row = await cursor.fetchone()
            return dict(row) if row else None

    async def remove_temp_voice(self, channel_id: int):
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("DELETE FROM temp_voice_channels WHERE channel_id = ?", (channel_id,))
            await db.commit()

    async def get_all_temp_voices(self) -> List[Dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute("SELECT * FROM temp_voice_channels")
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]

    # ==========================
    # GEBURTSTAGE
    # ==========================
    async def set_birthday(self, user_id: int, guild_id: int, day: int, month: int, year: Optional[int] = None):
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                INSERT INTO birthdays (user_id, guild_id, day, month, year)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(user_id, guild_id) DO UPDATE SET
                    day = excluded.day,
                    month = excluded.month,
                    year = excluded.year
            """, (user_id, guild_id, day, month, year))
            await db.commit()

    async def delete_birthday(self, user_id: int, guild_id: int) -> bool:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("DELETE FROM birthdays WHERE user_id = ? AND guild_id = ?", (user_id, guild_id))
            await db.commit()
            return cursor.rowcount > 0

    async def get_birthday(self, user_id: int, guild_id: int) -> Optional[Dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute("SELECT * FROM birthdays WHERE user_id = ? AND guild_id = ?", (user_id, guild_id))
            row = await cursor.fetchone()
            return dict(row) if row else None

    async def get_all_birthdays(self, guild_id: int) -> List[Dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute("""
                SELECT * FROM birthdays 
                WHERE guild_id = ?
                ORDER BY month ASC, day ASC
            """, (guild_id,))
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]

    async def get_today_birthdays(self, day: int, month: int) -> List[Dict[str, Any]]:
        import calendar
        from datetime import date
        current_year = date.today().year
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            if month == 2 and day == 28 and not calendar.isleap(current_year):
                cursor = await db.execute("""
                    SELECT * FROM birthdays 
                    WHERE (day = 28 AND month = 2) OR (day = 29 AND month = 2)
                """)
            else:
                cursor = await db.execute("""
                    SELECT * FROM birthdays 
                    WHERE day = ? AND month = ?
                """, (day, month))
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]

    async def set_birthday_congratulated(self, user_id: int, guild_id: int, year: int):
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("UPDATE birthdays SET last_congratulated_year = ? WHERE user_id = ? AND guild_id = ?",
                             (year, user_id, guild_id))
            await db.commit()

    async def get_user_tickets(self, guild_id: int, user_id: int) -> List[Dict[str, Any]]:
        """Gibt alle aktiven Tickets eines Users zurück"""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                "SELECT * FROM tickets WHERE guild_id = ? AND user_id = ? AND status != 'closed'",
                (guild_id, user_id)
            )
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]

    async def count_open_tickets(self, guild_id: int, user_id: int) -> int:
        """Zählt die aktiven Tickets eines Users"""
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "SELECT COUNT(*) FROM tickets WHERE guild_id = ? AND user_id = ? AND status != 'closed'",
                (guild_id, user_id)
            )
            row = await cursor.fetchone()
            return row[0] if row else 0

    async def create_backup(self, target_path: str):
        """Erstellt ein atomares, konsistentes Backup via SQLite VACUUM INTO"""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(f"VACUUM INTO '{target_path}'")

