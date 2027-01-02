"""Conversation-scoped text journals and the local SQLite library."""

from contextlib import closing, contextmanager
from dataclasses import dataclass, replace
import os
from pathlib import Path
import re
import secrets
import sqlite3
import unicodedata

from diagnostics import safe_text


FACT = re.compile(
    r"^(?:(?:actually|correction|remember(?: that)?)[,:]?\s+)?my "
    r"(?P<subject>\w+(?: \w+){0,3}?) (?:is|are) \S", re.I)


class MemoryFailure(RuntimeError):
    """A storage operation failed before the in-memory change could be accepted."""


def memory_path():
    override = os.getenv("KEAL_MEMORY_DIR")
    if override:
        return Path(override) / "conversations.sqlite3"
    local = Path(os.getenv("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    return local / "KEAL" / "conversations.sqlite3"


def valid_name(value):
    name = unicodedata.normalize("NFC", value.strip())
    if not 1 <= len(name) <= 80 or not name.isprintable():
        raise ValueError("Use a name of 1 to 80 printable characters.")
    if safe_text(name) != name:
        raise ValueError("Choose a name without credentials or encoded data.")
    return name


@dataclass(frozen=True)
class Turn:
    number: int
    revision: int
    question: str
    kind: str
    status: str = "pending"
    answer: str | None = None
    prior_questions: tuple[str, ...] = ()
    research: str | None = None


class Library:
    """Open a short transaction per operation. Never hold a lock during inference."""

    def __init__(self, path=None):
        self.path = Path(path) if path is not None else memory_path()

    @contextmanager
    def transaction(self):
        try:
            self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            with closing(sqlite3.connect(self.path, timeout=2)) as db:
                db.row_factory = sqlite3.Row
                db.execute("PRAGMA foreign_keys = ON")
                db.execute("PRAGMA secure_delete = ON")
                with db:
                    db.execute("BEGIN IMMEDIATE")
                    version = db.execute("PRAGMA user_version").fetchone()[0]
                    if version == 0:
                        if db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table'").fetchone():
                            raise MemoryFailure("Unrecognized conversation database. Check the storage location.")
                        self._create_tables(db)
                    elif version != 1:
                        raise MemoryFailure(f"Unsupported conversation database version {version}.")
                    yield db
        except (sqlite3.Error, OSError) as exc:
            raise MemoryFailure(f"Local memory unavailable ({getattr(exc, 'sqlite_errorname', type(exc).__name__)}). "
                                "Check storage and retry.") from exc

    @staticmethod
    def _create_tables(db):
        db.execute("""
            CREATE TABLE conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                name_key TEXT UNIQUE NOT NULL,
                opening TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            )""")
        db.execute("""
            CREATE TABLE turns (
                conversation INTEGER NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
                number INTEGER NOT NULL CHECK(number > 0),
                revision INTEGER NOT NULL CHECK(revision > 0),
                question TEXT NOT NULL,
                kind TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN
                    ('pending','waiting','speaking','completed','interrupted','failed','superseded','declined')),
                answer TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY(conversation, number, revision)
            )""")
        db.execute("PRAGMA user_version = 1")

    @staticmethod
    def _check_name(db, name, exclude=0):
        key = " ".join(name.casefold().split())
        if db.execute("SELECT 1 FROM conversations WHERE name_key = ? AND id != ?", (key, exclude)).fetchone():
            raise ValueError("That name is taken. Use /list and /resume ID, or choose another name.")
        return key

    def create(self, value):
        name = valid_name(value)
        journal = Journal()
        with self.transaction() as db:
            key = self._check_name(db, name)
            identifier = db.execute("INSERT INTO conversations(name,name_key,opening) VALUES(?,?,?)",
                                    (name, key, journal.opening)).lastrowid
        journal.library, journal.id, journal.name = self, identifier, name
        return journal

    def catalog(self):
        with self.transaction() as db:
            return db.execute("""
                SELECT c.id, c.name, c.opening, c.updated_at, COALESCE(MAX(t.number),0) AS requests
                FROM conversations c LEFT JOIN turns t ON t.conversation = c.id
                GROUP BY c.id ORDER BY c.id""").fetchall()

    def resume(self, identifier):
        journal = Journal()
        with self.transaction() as db:
            row = db.execute("SELECT name FROM conversations WHERE id = ?", (identifier,)).fetchone()
            if row is None:
                raise ValueError("Unknown conversation. Check /list.")
            # Claim this opening before recovery. Late workers must match this new ID to publish.
            db.execute("UPDATE conversations SET opening = ? WHERE id = ?", (journal.opening, identifier))
            db.execute("""UPDATE turns SET status = 'interrupted', updated_at = CURRENT_TIMESTAMP
                          WHERE conversation = ? AND status IN ('pending','waiting','speaking')""", (identifier,))
            rows = db.execute("""
                SELECT number,revision,question,kind,status,answer FROM turns
                WHERE conversation = ? ORDER BY number,revision""", (identifier,))
            superseded = []
            for record in rows:
                if record["number"] != len(journal.turns) + 1 or record["revision"] != len(superseded) + 1:
                    raise MemoryFailure("The saved conversation has an inconsistent turn sequence.")
                if record["status"] == "superseded":
                    superseded.append(record["question"])
                else:
                    journal.turns.append(Turn(**record, prior_questions=tuple(superseded)))
                    superseded.clear()
            if superseded:
                raise MemoryFailure("The saved conversation has an inconsistent turn sequence.")
            if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='research'").fetchone():
                for item in db.execute("SELECT number,revision,payload FROM research WHERE conversation=?",
                                       (identifier,)):
                    index = item["number"] - 1
                    turn = journal.turns[index]
                    if turn.status == "completed" and turn.revision == item["revision"]:
                        journal.turns[index] = replace(turn, research=item["payload"])
        journal.library, journal.id, journal.name = self, identifier, row["name"]
        return journal

    @staticmethod
    def _claim_write(db, journal):
        changed = db.execute("""UPDATE conversations SET updated_at = CURRENT_TIMESTAMP
                                WHERE id = ? AND opening = ?""", (journal.id, journal.opening))
        if not changed.rowcount:
            raise MemoryFailure("Conversation reopened elsewhere or deleted. Use /list and /resume ID.")

    def rename(self, journal, value):
        name = valid_name(value)
        with self.transaction() as db:
            self._claim_write(db, journal)
            key = self._check_name(db, name, journal.id)
            db.execute("UPDATE conversations SET name = ?, name_key = ? WHERE id = ?", (name, key, journal.id))
        journal.name = name

    def delete(self, selected):
        with self.transaction() as db:
            deleted = db.execute("DELETE FROM conversations WHERE id = ? AND opening = ? AND name = ?",
                                 (selected["id"], selected["opening"], selected["name"]))
            if not deleted.rowcount:
                raise MemoryFailure("Conversation changed during confirmation. Check /list and try again.")

    def save(self, journal, entry, previous):
        with self.transaction() as db:
            self._claim_write(db, journal)
            if previous:
                revising = previous.revision != entry.revision
                status = "superseded" if revising else entry.status
                updated = db.execute("""
                    UPDATE turns SET status = ?, answer = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE conversation = ? AND number = ? AND revision = ? AND status = ?""",
                    (status, previous.answer if revising else entry.answer, journal.id, previous.number,
                     previous.revision, previous.status))
                if not updated.rowcount:
                    raise MemoryFailure("Turn changed while saving. Resume the conversation to reload.")
                if entry.status == "completed" and entry.research:
                    # Optional extension for existing v1 databases. Commit the answer
                    # and its evidence atomically, never a waiting grant or voice draft.
                    db.execute("""CREATE TABLE IF NOT EXISTS research (
                        conversation INTEGER, number INTEGER, revision INTEGER, payload TEXT NOT NULL,
                        PRIMARY KEY (conversation,number,revision),
                        FOREIGN KEY (conversation,number,revision) REFERENCES turns ON DELETE CASCADE)""")
                    db.execute("INSERT INTO research VALUES(?,?,?,?)",
                               (journal.id, entry.number, entry.revision, entry.research))
                if not revising:
                    return
            db.execute("""INSERT INTO turns(conversation,number,revision,question,kind,status)
                          VALUES (?,?,?,?,?,?)""", (journal.id, entry.number, entry.revision,
                                                    entry.question, entry.kind, entry.status))


class Journal:
    """The current revision of every submitted request, scoped to one opening."""

    def __init__(self):
        self.opening = secrets.token_hex(12)
        self.library = None
        self.id = None
        self.name = "Temporary"
        self.turns = []

    def submit(self, question, kind, *, revise=False):
        prior = self.turns[-1] if self.turns else None
        if prior and prior.status in {"pending", "waiting", "speaking"}:
            raise MemoryFailure("An unfinished request is still open. Use /resume ID to recover it.")
        if revise and prior and prior.status == "interrupted" and prior.kind == kind == "request":
            entry = Turn(prior.number, prior.revision + 1, safe_text(question), kind,
                         prior_questions=(*prior.prior_questions, prior.question))
            if self.library:
                self.library.save(self, entry, prior)
            self.turns[-1] = entry
        else:
            entry = Turn(len(self.turns) + 1, 1, safe_text(question), kind)
            if self.library:
                self.library.save(self, entry, None)
            self.turns.append(entry)
        return entry

    def update(self, entry, status, answer=None, *, research=None):
        # Identity prevents a late result from overwriting a newer revision or a terminal state.
        if not self.turns or self.turns[-1] is not entry:
            raise MemoryFailure("Stale turn. The newer conversation state was preserved.")
        if entry.status not in {"pending", "waiting", "speaking"}:
            raise MemoryFailure("That request has already finished.")
        if entry.kind == "history" and answer:
            # The journal already contains the source rows. Storing the formatted
            # transcript recursively would double its size with every request.
            answer = f"Returned {entry.number - 1} earlier requests."
        changed = replace(entry, status=status, answer=safe_text(answer) if answer is not None else None,
                          research=research if status == "completed" else None)
        if self.library:
            self.library.save(self, changed, entry)
        self.turns[-1] = changed
        return changed

    def recent(self, query=""):
        """Keep six topical exchanges and prioritize the latest matching user fact."""
        selected = []
        fact = None
        query = query.casefold()
        for item in reversed(self.turns):
            if item.kind != "request" or item.status not in ("completed", "interrupted", "failed"):
                continue
            if "my " in query:
                match = FACT.match(item.question)
                if match:
                    subject = match["subject"].casefold().removesuffix(" name")
                    if re.search(r"\bmy " + re.escape(subject) + r"\b", query):
                        if fact is None:
                            fact = item
                        continue
            if len(selected) < 6:
                selected.append(item)
            if len(selected) == 6 and (fact or "my " not in query):
                break
        if fact:
            # Keep the relevant fact without changing the order of the conversation.
            return sorted([fact, *selected[:5]], key=lambda item: item.number)
        return list(reversed(selected))

    def history_text(self, before=None):
        lines = []
        for t in self.turns[:before]:
            for revision, question in enumerate(t.prior_questions, 1):
                lines.append(f"#{t.number}.{revision} [superseded] You: {question}")
            lines.append(f"#{t.number}.{t.revision} [{t.status}] You: {t.question}")
            if t.answer:
                lines.append(f"  Assistant: {t.answer}")
        return "\n".join(lines) or "No earlier requests in this conversation."

    def recall(self, entry):
        count = entry.number - 1
        if entry.kind == "session_name":
            return (f"This conversation is called {self.name}." if self.id else
                    "This is a temporary conversation."), []
        if entry.kind == "project_name":
            for turn in reversed(self.turns[:count]):
                match = re.fullmatch(
                    r"(?:(?:actually|remember|correction)[,:]?\s+)?(?:my|this|the) project(?: name)? "
                    r"is (?:called |named )?([^.!?\n]{1,80})[.!]?", turn.question, re.I)
                if match and turn.kind == "request" and not re.search(r"\band\b", match[1], re.I):
                    return f"The project is named {match[1]}.", [turn.number]
            return "I couldn't find a project name in this conversation. What did you call it?", []
        if entry.kind == "count":
            noun = "request" if count == 1 else "requests"
            return f"You submitted {count} earlier {noun} in this conversation.", list(range(1, count + 1))
        if entry.kind == "history":
            return self.history_text(count), list(range(1, count + 1))
        if not count:
            return "There are no earlier requests in this conversation.", []
        prior = self.turns[0 if entry.kind == "first" else count - 1]
        return f'Your {entry.kind} question was "{prior.question}"', [prior.number]


def recall_kind(text):
    """Match direct requests for this conversation, excluding embedded or quoted instructions."""
    query = re.sub(r"[,.!?]+", " ", text.casefold().replace("’", "'"))
    query = " ".join(query.split())
    query = re.sub(r"^(?:(?:ok|okay|then|so|please|no|now|can you|could you|tell me) )+", "", query)
    name = re.fullmatch(r"(?:hello )?(?:what is |what's )?(?:the name of )?(?:this|my|the) "
                        r"(project|session|conversation|chat)(?: called| named| name|'s name)?", query)
    if name and ("name" in query or "called" in query):
        return "project_name" if name[1] == "project" else "session_name"
    if re.fullmatch(r"(?:use |show |run )?(?:slash history|/history)(?: and show me whatever it tells you)?", query):
        return "history"
    if re.fullmatch(r"(?:show|list|read)(?: me)? (?:my|our|the|this) (?:conversation |chat )?history", query):
        return "history"
    if re.fullmatch(r"(?:how many (?:previous |prior )?(?:questions|requests) "
                    r"(?:(?:have i|did i|i have|i've) (?:asked|ask|made|submitted)(?: you)?|"
                    r"have been asked)|(?:count|number of) (?:my )?(?:previous |prior )?(?:questions|requests))"
                    r"(?: in (?:this|our) (?:session|conversation|chat)| so far| before this| till now)*", query):
        return "count"
    match = re.fullmatch(
        r"(?:(?:what (?:was|is)|what's|repeat|recall|remind me of) (?:my |the )?(?:very )?"
        r"(first|last|previous) (?:question|request|message)(?: (?:that )?i asked(?: you)?)?|"
        r"what did i ask(?: you)? (first|last|previously|before this|just before this|before|at the start))"
        r"(?: in (?:this|our) (?:session|conversation|chat))?", query)
    if match:
        return "first" if (match[1] or match[2]) in {"first", "at the start"} else "previous"
    return None
