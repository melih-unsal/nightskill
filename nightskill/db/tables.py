"""Database schema (SQLAlchemy Core). PostgreSQL with the pgvector extension."""

from __future__ import annotations

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB

from nightskill.config import get_settings

EMBED_DIM = get_settings().embedding_dim

metadata = MetaData()
J = JSON().with_variant(JSONB(), "postgresql")


def _ts(name: str) -> Column:
    return Column(name, DateTime(timezone=True), server_default=func.now(), nullable=False)


runs = Table(
    "runs",
    metadata,
    Column("id", String(32), primary_key=True),
    Column("app", String(64), nullable=False, index=True),
    Column("goal", Text, nullable=False, default=""),
    Column("status", String(16), nullable=False, default="pending"),
    Column("pause_reason", Text),
    Column("budget_usd", Float, nullable=False),
    Column("cost_usd", Float, nullable=False, default=0.0),
    Column("settings", J, nullable=False, default=dict),
    Column("summary", J, nullable=False, default=dict),
    Column("error", Text),
    Column("plan_version", Integer, nullable=False, default=0),
    _ts("created_at"),
    Column("updated_at", DateTime(timezone=True), server_default=func.now(), onupdate=func.now()),
)

task_groups = Table(
    "task_groups",
    metadata,
    Column("id", String(48), primary_key=True),
    Column("run_id", String(32), ForeignKey("runs.id", ondelete="CASCADE"), index=True),
    Column("key", String(8), nullable=False),
    Column("title", Text, nullable=False),
    Column("objective", Text, nullable=False),
    Column("tools", J, nullable=False, default=list),
    Column("budget", J, nullable=False, default=dict),
    Column("depends_on", J, nullable=False, default=list),
    Column("targets", J, nullable=False, default=list),  # app todo items handed to this group
    Column("status", String(16), nullable=False, default="pending"),
    Column("agent_id", String(64)),
    Column("slot", String(32)),
    Column("steps", Integer, nullable=False, default=0),
    Column("cost_usd", Float, nullable=False, default=0.0),
    Column("result", J, nullable=False, default=dict),
    Column("plan_version", Integer, nullable=False, default=1),
    _ts("created_at"),
    Column("updated_at", DateTime(timezone=True), server_default=func.now(), onupdate=func.now()),
)

events = Table(
    "events",
    metadata,
    Column("id", BigInteger, primary_key=True, autoincrement=True),
    Column("run_id", String(32), index=True),
    Column("ts", DateTime(timezone=True), server_default=func.now()),
    Column("type", String(32), nullable=False),
    Column("agent_id", String(64)),
    Column("group_id", String(48)),
    Column("payload", J, nullable=False, default=dict),
)

cost_entries = Table(
    "cost_entries",
    metadata,
    Column("id", BigInteger, primary_key=True, autoincrement=True),
    Column("run_id", String(32), index=True),
    _ts("ts"),
    Column("role", String(32), nullable=False),
    Column("agent_id", String(64)),
    Column("group_id", String(48)),
    Column("alias", String(32), nullable=False),
    Column("provider", String(32), nullable=False),
    Column("model_id", String(96), nullable=False),
    Column("input_tokens", Integer, nullable=False, default=0),
    Column("output_tokens", Integer, nullable=False, default=0),
    Column("cache_read_tokens", Integer, nullable=False, default=0),
    Column("cache_write_tokens", Integer, nullable=False, default=0),
    Column("cost_usd", Float, nullable=False, default=0.0),
    Column("latency_ms", Integer, nullable=False, default=0),
    Column("trace_id", String(64)),
    Column("trace_url", Text),
    Column("vision", Boolean, nullable=False, default=False),
)

memory_l3 = Table(
    "memory_l3",
    metadata,
    Column("id", BigInteger, primary_key=True, autoincrement=True),
    Column("run_id", String(32), index=True),
    Column("app", String(64), index=True),
    Column("agent_id", String(64)),
    Column("group_id", String(48)),
    Column("step", Integer),
    Column("kind", String(24), nullable=False),  # observation | action | result | note | skill | error
    Column("text", Text, nullable=False),
    Column("data", J, nullable=False, default=dict),
    Column("state_hash", String(32)),
    Column("screenshot", Text),
    Column("snapshot", Text),
    Column("consolidated", Boolean, nullable=False, default=False, index=True),
    _ts("ts"),
)

memory_l2 = Table(
    "memory_l2",
    metadata,
    Column("id", BigInteger, primary_key=True, autoincrement=True),
    Column("app", String(64), index=True),  # the app it was learned in (older rows: NULL, adopted on start)
    Column("kind", String(24), nullable=False),  # fact | procedure | state | warning | ui_pattern
    Column("title", Text, nullable=False, default=""),
    Column("text", Text, nullable=False),
    Column("confidence", Float, nullable=False, default=0.5),
    Column("support", Integer, nullable=False, default=1),  # how many consolidations produced it
    Column("use_count", Integer, nullable=False, default=0),  # times loaded into an L1
    Column("confirm_count", Integer, nullable=False, default=0),  # times re-observed or verified
    Column("runs", J, nullable=False, default=list),
    Column("apps", J, nullable=False, default=list),
    Column("tags", J, nullable=False, default=list),
    Column("embedding", Vector(EMBED_DIM)),
    Column("mirror_path", Text),
    Column("status", String(16), nullable=False, default="active"),  # active | merged | superseded
    _ts("created_at"),
    Column("updated_at", DateTime(timezone=True), server_default=func.now(), onupdate=func.now()),
)

memory_l2_sources = Table(
    "memory_l2_sources",
    metadata,
    Column("l2_id", BigInteger, ForeignKey("memory_l2.id", ondelete="CASCADE"), primary_key=True),
    Column("l3_id", BigInteger, ForeignKey("memory_l3.id", ondelete="CASCADE"), primary_key=True),
)

# One distilled page per app and screen (memory/pages.py): what the L2 items learned there add up to.
memory_pages = Table(
    "memory_pages",
    metadata,
    Column("app", String(64), primary_key=True),
    Column("topic", String(160), primary_key=True),  # the screen, normalised (pages.topic_of)
    Column("aliases", J, nullable=False, default=list),  # other names of the same screen (another open document)
    Column("title", Text, nullable=False, default=""),
    Column("summary", Text, nullable=False, default=""),
    Column("body", Text, nullable=False, default=""),
    Column("sources", J, nullable=False, default=list),  # L2 ids the page cites
    Column("seen", J, nullable=False, default=list),  # L2 ids it was written from: only others are news
    Column("version", Integer, nullable=False, default=1),
    _ts("created_at"),
    Column("updated_at", DateTime(timezone=True), server_default=func.now(), onupdate=func.now()),
)

memory_l0 = Table(
    "memory_l0",
    metadata,
    Column("id", BigInteger, primary_key=True, autoincrement=True),
    Column("text", Text, nullable=False),
    Column("scope", String(64), nullable=False, default="cross_app"),
    Column("status", String(16), nullable=False, default="candidate"),  # candidate | approved | rejected | demoted
    Column("confidence", Float, nullable=False, default=0.5),
    Column("occurrences", Integer, nullable=False, default=0),
    Column("source_l2", J, nullable=False, default=list),
    Column("approved_by", String(16)),  # auto | user | seed
    Column("note", Text),
    _ts("created_at"),
    Column("updated_at", DateTime(timezone=True), server_default=func.now(), onupdate=func.now()),
)

app_states = Table(
    "app_states",
    metadata,
    Column("app", String(64), primary_key=True),
    Column("hash", String(32), primary_key=True),
    Column("name", Text, nullable=False, default=""),
    Column("description", Text, nullable=False, default=""),
    Column("window", Text, nullable=False, default=""),
    Column("elements", J, nullable=False, default=list),
    Column("structure", J, nullable=False, default=dict),  # what the hash was made of (web: to find near copies)
    Column("priorities", J, nullable=False, default=list),
    Column("visits", Integer, nullable=False, default=1),
    Column("screenshot", Text),
    Column("dead_end", Boolean, nullable=False, default=False),
    Column("first_run", String(32)),
    _ts("created_at"),
)

app_edges = Table(
    "app_edges",
    metadata,
    Column("id", BigInteger, primary_key=True, autoincrement=True),
    Column("app", String(64), nullable=False, index=True),
    Column("from_hash", String(32), nullable=False),
    Column("to_hash", String(32), nullable=False),
    Column("action_key", Text, nullable=False),
    Column("action", J, nullable=False),
    Column("description", Text, nullable=False, default=""),
    Column("effect", J, nullable=False, default=dict),
    Column("dangerous", Boolean, nullable=False, default=False),
    Column("count", Integer, nullable=False, default=1),
    Column("last_run", String(32)),
    _ts("created_at"),
)
Index("ix_app_edges_unique", app_edges.c.app, app_edges.c.from_hash, app_edges.c.action_key, unique=True)

# The app's todo list: every menu, tab and button some agent saw, kept across groups and runs.
# An item is done once an edge clicks it (see agents/todo.py); `tries` counts the task groups
# that were sent to it and came back without clicking it, so unreachable items are dropped.
app_todo = Table(
    "app_todo",
    metadata,
    Column("app", String(64), primary_key=True),
    Column("key", Text, primary_key=True),  # role|name
    Column("h", String(32), nullable=False),  # a screen where the item was seen
    Column("describe", Text, nullable=False, default=""),
    Column("window", Text, nullable=False, default=""),
    Column("prio", Integer, nullable=False, default=3),
    Column("tries", Integer, nullable=False, default=0),
    Column("first_run", String(32)),
    Column("route", J, nullable=False, default=list),  # a menu entry's labels from the menu bar (agents/todo.py)
    _ts("created_at"),
)

# What the app can do, one row per path of the app graph (see agents/catalog.py): the language model read
# the path and said what a user could do with it and with which arguments, or that it does nothing worth a
# tool. A capability that repeats an earlier one (by embedding similarity, then by the model) points to it.
app_capabilities = Table(
    "app_capabilities",
    metadata,
    Column("id", BigInteger, primary_key=True, autoincrement=True),
    Column("app", String(64), nullable=False, index=True),
    Column("key", Text, nullable=False),  # the path's last action (role|name or key|keys): one row per path
    Column("verdict", String(16), nullable=False, default="capability"),  # capability | duplicate | nothing
    Column("title", Text, nullable=False, default=""),
    Column("description", Text, nullable=False, default=""),
    Column("params", J, nullable=False, default=list),  # [{name, type, description, example, options}]
    Column("path", J, nullable=False, default=list),  # the recorded steps from the first screen: [{op, role, name, ...}]
    Column("screen", Text, nullable=False, default=""),  # the window the path ends in
    Column("controls", J, nullable=False, default=list),  # controls of the screen the path opens (fields, options)
    Column("effect", Text, nullable=False, default=""),
    Column("duplicate_of", BigInteger),
    Column("tries", Integer, nullable=False, default=0),  # task groups sent to do it end to end
    Column("tool", String(96)),  # the verified tool built from it
    # The model read the title again next to the cleaned route and said it fits (or fixed it).
    Column("checked", Boolean, nullable=False, default=False),
    Column("embedding", Vector(EMBED_DIM)),
    Column("run_id", String(32)),
    _ts("created_at"),
)
Index("ix_app_capabilities_key", app_capabilities.c.app, app_capabilities.c.key, unique=True)

skills = Table(
    "skills",
    metadata,
    Column("id", BigInteger, primary_key=True, autoincrement=True),
    Column("app", String(64), nullable=False, index=True),
    Column("name", String(96), nullable=False),
    Column("description", Text, nullable=False, default=""),
    Column("spec", J, nullable=False, default=dict),
    Column("status", String(16), nullable=False, default="candidate"),  # candidate | verified | failed | retired
    Column("reason", Text),
    Column("run_id", String(32)),
    Column("source_l2", J, nullable=False, default=list),
    _ts("created_at"),
    Column("updated_at", DateTime(timezone=True), server_default=func.now(), onupdate=func.now()),
)
Index("ix_skills_app_name", skills.c.app, skills.c.name, unique=True)
