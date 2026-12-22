import asyncio
import base64
import codecs
import hashlib
import html as _html_mod
import importlib
import inspect
import io
import json
import logging
import math
import os
import platform
import random
import re
import shutil
import site
import string
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
import uuid
from contextvars import ContextVar
from datetime import datetime
from typing import Any, Dict, List, Optional, Set, Tuple

def _ensure_ptb_installed() -> None:
    script_dir = os.path.dirname(os.path.abspath(__file__))
    local_deps = os.path.join(script_dir, "_pydeps")
    fallback_deps = os.path.join(tempfile.gettempdir(), "mental_lite_pydeps")

    def _refresh_paths() -> None:
        candidates: List[str] = [local_deps, fallback_deps]
        try:
            user_site = site.getusersitepackages()
            if isinstance(user_site, str):
                candidates.append(user_site)
        except Exception:
            pass
        for p in candidates:
            if p and os.path.isdir(p) and p not in sys.path:
                sys.path.insert(0, p)
        importlib.invalidate_caches()

    def _can_import_ptb() -> bool:
        _refresh_paths()
        for k in list(sys.modules.keys()):
            if k == "telegram" or k.startswith("telegram."):
                sys.modules.pop(k, None)
        try:
            from telegram import ChatPermissions as _CP, Update as _U
            from telegram.ext import Application as _App
            from telegram.request import HTTPXRequest as _Req
            return True
        except Exception:
            return False

    if _can_import_ptb():
        return

    if sys.version_info >= (3, 13):
        pkg = "python-telegram-bot>=21.7"
    elif sys.version_info >= (3, 9):
        pkg = "python-telegram-bot>=20.7"
    else:
        pkg = "python-telegram-bot>=20.0,<21.0"

    print(f"[SETUP] Installing {pkg}...", flush=True)

    target_dir = local_deps
    try:
        os.makedirs(target_dir, exist_ok=True)
    except Exception:
        target_dir = fallback_deps
        try:
            os.makedirs(target_dir, exist_ok=True)
        except Exception:
            target_dir = ""

    pip_cmds: List[List[str]] = [
        [sys.executable, "-m", "pip", "install", "--no-cache-dir", "--upgrade", "--no-warn-script-location", pkg],
        [sys.executable, "-m", "pip", "install", "--no-cache-dir", "--break-system-packages", "--upgrade", "--no-warn-script-location", pkg],
        [sys.executable, "-m", "pip", "install", "--no-cache-dir", "--user", "--break-system-packages", "--upgrade", "--no-warn-script-location", pkg],
        [sys.executable, "-m", "pip", "install", "--no-cache-dir", "--user", "--upgrade", "--no-warn-script-location", pkg],
    ]
    if target_dir:
        pip_cmds.append(
            [sys.executable, "-m", "pip", "install", "--no-cache-dir", "--target", target_dir, "--upgrade", "--no-warn-script-location", pkg]
        )
        for pip_bin in (shutil.which("pip3"), shutil.which("pip")):
            if pip_bin:
                pip_cmds.append(
                    [pip_bin, "install", "--no-cache-dir", "--target", target_dir, "--upgrade", "--no-warn-script-location", pkg]
                )

    last_err = ""
    for cmd in pip_cmds:
        try:
            res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=180)
            if res.returncode == 0 and _can_import_ptb():
                print("[SETUP] python-telegram-bot installed successfully!", flush=True)
                return
            if res.stderr:
                last_err = res.stderr.strip().splitlines()[-1]
        except Exception as e:
            last_err = str(e)
            continue

    try:
        subprocess.run([sys.executable, "-m", "ensurepip", "--upgrade"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90)
        if target_dir:
            res = subprocess.run(
                [sys.executable, "-m", "pip", "install", "--no-cache-dir", "--target", target_dir, "--upgrade", "--no-warn-script-location", pkg],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=180,
            )
            if _can_import_ptb():
                print("[SETUP] python-telegram-bot installed successfully!", flush=True)
                return
            if res.stderr:
                last_err = res.stderr.strip().splitlines()[-1]
    except Exception as e:
        last_err = str(e)

    if last_err:
        print(f"[SETUP] Auto-install note: {last_err}", flush=True)

_ensure_ptb_installed()

from telegram import ChatPermissions, Update
try:
    from telegram import ReactionTypeEmoji
except ImportError:
    ReactionTypeEmoji = None
from telegram.error import BadRequest, Forbidden, NetworkError, RetryAfter, TimedOut
from telegram.ext import (
    Application,
    ChatMemberHandler,
    ContextTypes,
    MessageHandler,
    filters,
)
from telegram.request import HTTPXRequest

# config
OWNER_ID: int = int(os.environ.get("OWNER_ID", "9033774370") or "8710933652")

_EXTRA_OWNERS_RAW: str = os.environ.get("OWNER_IDS", "")

DEFAULT_BOT_TOKENS: List[str] = [
"9094603024:AAE66V2c3Qv8142yt5eJHtFPOkJYfY9dGa0",

"9297183514:AAElPLxUS5BNN4nPSofawa8dBjTFpEWavzU",

"9090258799:AAEWWp1SEa2P0OFJfxaZ8NzyQ5a-kEXVUf4",

"8252444136:AAE-lBAFhtQtZE-5buYlcncRctCW317PATk",

"9101742037:AAEfdNf3gOW5fnVzlfKuBjqhLbBhtEd2CcA",

"9146043695:AAEJ6ovLPwcOGm4laH9BqJsS2MTqA2JVpFY",

"9148123314:AAGMlRyhQu_yINjcqH4zJRNNpOTWxBu1KpE",

"8714671027:AAEwicFx7LsVpVk3wa7AGMi8kF1pD1gJSPs",

"9156549214:AAFrqoo_UZCi1KwX3XclFYhFWC5JEOE5jnY",

"9132266048:AAH9jdHOLQmnT6S1HsXzDYv4uhVjdQu0fPo",
]

logging.basicConfig(
    format="%(asctime)s - %(levelname)s - %(message)s",
    level=logging.WARNING,
)
logging.getLogger("httpx").setLevel(logging.CRITICAL)
logging.getLogger("telegram").setLevel(logging.CRITICAL)
logger = logging.getLogger("mental_lite_v2")

GROUPS_FILE = "groups.json"
SUDO_FILE = "sudo_users.json"
PFP_FILE = "pfp_store.json"
HOSTED_BOTS_FILE = "hosted_bots.json"
MAX_HOSTED_BOTS_PER_USER = 1
_BOT_TOKEN_RE = re.compile(r"^\d{5,}:[A-Za-z0-9_-]{20,}$")

_BOT_START_TS = time.time()

def get_uptime() -> str:
    elapsed = max(0, int(time.time() - _BOT_START_TS))
    days, rem = divmod(elapsed, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, seconds = divmod(rem, 60)
    if days > 0:
        return f"{days}d {hours}h {minutes}m {seconds}s"
    return f"{hours}h {minutes}m {seconds}s"

def _build_owner_ids() -> Set[int]:
    ids: Set[int] = set()
    if OWNER_ID > 0:
        ids.add(OWNER_ID)
    for part in _EXTRA_OWNERS_RAW.split(","):
        p = part.strip()
        if p.isdigit() and int(p) > 0:
            ids.add(int(p))
    return ids

OWNER_IDS: Set[int] = _build_owner_ids()

def _load_json(path: str, default: Any) -> Any:
    try:
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception:
        pass
    return default

def _save_json(path: str, data: Any) -> None:
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    except Exception:
        pass

def get_bot_tokens() -> List[str]:
    tokens: List[str] = []
    env_multi = os.environ.get("BOT_TOKENS", "").strip()
    env_single = os.environ.get("BOT_TOKEN", "").strip()
    if env_multi:
        tokens.extend(t.strip() for t in env_multi.replace("\n", ",").split(",") if t.strip())
    elif env_single:
        tokens.append(env_single)

    for i in range(1, 21):
        tk = os.environ.get(f"BOT_TOKEN_{i}", "").strip()
        if tk:
            tokens.append(tk)

    if not tokens:
        tokens.extend(t.strip() for t in DEFAULT_BOT_TOKENS if t.strip() and "YOUR_BOT_TOKEN" not in t)

    seen: Set[str] = set()
    out: List[str] = []
    for t in tokens:
        if t not in seen:
            seen.add(t)
            out.append(t)
    return out

known_chats: Set[int] = {int(x) for x in _load_json(GROUPS_FILE, []) if isinstance(x, int) or str(x).lstrip("-").isdigit()}
SUDO_USERS: Set[int] = {int(x) for x in _load_json(SUDO_FILE, []) if str(x).isdigit()} | OWNER_IDS
pfp_store: Dict[str, List[str]] = _load_json(PFP_FILE, {})
_hosted_bots_store: Dict[str, Dict[str, Any]] = _load_json(HOSTED_BOTS_FILE, {})
if not isinstance(_hosted_bots_store, dict):
    _hosted_bots_store = {}

all_bot_instances: List[Any] = []
all_apps: List[Any] = []
_hosted_bot_apps: Dict[int, Any] = {}
_main_bot_ids: Set[int] = set()
_running_tokens: Dict[int, str] = {}
_current_actor_id: ContextVar[Optional[int]] = ContextVar("_current_actor_id", default=None)
_bot_host_lock: Optional[asyncio.Lock] = None

def _get_bot_host_lock() -> asyncio.Lock:
    global _bot_host_lock
    if _bot_host_lock is None:
        _bot_host_lock = asyncio.Lock()
    return _bot_host_lock
chat_bots: Dict[int, Set[int]] = {}
_seen_updates: Set[tuple] = set()
_chat_message_handled: Set[tuple] = set()

_lite_threads: Dict[int, int] = {}

_lite_bot_cooldown: Dict[int, float] = {}
_lite_bot_window: Dict[int, List[float]] = {}
_lite_chat_pace: Dict[int, float] = {}
_lite_chat_cooldown: Dict[int, float] = {}
_LITE_PER_BOT_SOFT_MIN = 0.0
_LITE_PER_BOT_MAX_PER_MIN = 9999
_LITE_CALL_TIMEOUT = 2.5
_NC_LANES_PER_BOT = 3

_channel_recent_posts: Dict[int, List[int]] = {}
_channel_username_map: Dict[str, int] = {}
_fwd_chat_stats: Dict[int, Dict[str, Any]] = {}
_pending_fwd_channel: Dict[Tuple[int, int], float] = {}
_FWD_CALL_TIMEOUT = 8.0

_TG_PUBLIC_POST_RE = re.compile(r"^(?:https?://)?(?:t\.me|telegram\.me)/([A-Za-z0-9_]{4,})/(\d+)/?$")
_TG_PRIVATE_POST_RE = re.compile(r"^(?:https?://)?(?:t\.me|telegram\.me)/c/(\d+)/(\d+)/?$")
_TG_CHANNEL_URL_RE = re.compile(r"^(?:https?://)?(?:t\.me|telegram\.me)/([A-Za-z0-9_]{4,})/?$")

def _is_owner(user_id: Optional[int]) -> bool:
    return user_id is not None and user_id in OWNER_IDS

def is_admin(user_id: Optional[int]) -> bool:
    return user_id is not None and (user_id in OWNER_IDS or user_id in SUDO_USERS)

def is_bot_authorized(user_id: Optional[int], bot: Any) -> bool:
    if user_id is None:
        return False
    if is_admin(user_id):
        return True
    bid = getattr(bot, "id", None) if bot is not None else None
    if bid is None:
        return False
    meta = _hosted_bots_store.get(str(bid))
    return bool(meta and int(meta.get("host_uid", 0) or 0) == user_id)

def _get_user_hosted_bots(user_id: int) -> List[Tuple[str, Dict[str, Any]]]:
    return [
        (bid_s, meta)
        for bid_s, meta in _hosted_bots_store.items()
        if isinstance(meta, dict) and int(meta.get("host_uid", 0) or 0) == user_id
    ]

def save_groups() -> None:
    _save_json(GROUPS_FILE, sorted(known_chats))

def save_sudo() -> None:
    _save_json(SUDO_FILE, sorted(SUDO_USERS - OWNER_IDS))

def save_pfp_store() -> None:
    _save_json(PFP_FILE, pfp_store)

def save_hosted_bots() -> None:
    _save_json(HOSTED_BOTS_FILE, _hosted_bots_store)

def register_bot_in_chat(chat_id: int, bot: Any) -> None:
    bid = getattr(bot, "id", None)
    if bid is None:
        return
    chat_bots.setdefault(chat_id, set()).add(bid)

def _lite_get_bot_pool(chat_id: int, fallback_bot: Any) -> List[Any]:
    pool: List[Any] = []
    seen_ids: Set[int] = set()
    active_ids = chat_bots.get(chat_id, set())

    for b in all_bot_instances:
        bid = getattr(b, "id", id(b))
        if b and bid in active_ids and bid not in seen_ids:
            seen_ids.add(bid)
            pool.append(b)
    for b in all_bot_instances:
        bid = getattr(b, "id", id(b))
        if b and bid not in seen_ids:
            seen_ids.add(bid)
            pool.append(b)
    if fallback_bot:
        bid = getattr(fallback_bot, "id", id(fallback_bot))
        if bid not in seen_ids:
            pool.append(fallback_bot)
    return pool

class TaskController:
    def __init__(self) -> None:
        self.tasks: Dict[str, asyncio.Task] = {}
        self.events: Dict[str, asyncio.Event] = {}

    def _key(self, chat_id: int, task_type: str) -> str:
        return f"{chat_id}_{task_type}"

    async def start_task(self, chat_id: int, task_type: str, coro_factory) -> None:
        await self.stop_task(chat_id, task_type)
        key = self._key(chat_id, task_type)
        stop_event = asyncio.Event()
        self.events[key] = stop_event

        async def _wrapped():
            try:
                await coro_factory(stop_event)
            except asyncio.CancelledError:
                pass
            except Exception as exc:
                logger.error("Task %s error: %s", key, exc)
            finally:
                self.tasks.pop(key, None)
                self.events.pop(key, None)

        self.tasks[key] = asyncio.create_task(_wrapped())

    async def stop_task(self, chat_id: int, task_type: str) -> bool:
        key = self._key(chat_id, task_type)
        stopped = False
        if key in self.events:
            self.events[key].set()
            stopped = True
        if key in self.tasks:
            task = self.tasks.pop(key)
            if not task.done():
                task.cancel()
                try:
                    await asyncio.wait_for(task, timeout=2.5)
                except Exception:
                    pass
            stopped = True
        self.events.pop(key, None)
        return stopped

    async def stop_all_for_chat(self, chat_id: int) -> int:
        prefix = f"{chat_id}_"
        keys = [k for k in list(self.tasks.keys()) + list(self.events.keys()) if k.startswith(prefix)]
        task_types = {k.split("_", 1)[1] for k in keys}
        count = 0
        for t in task_types:
            if await self.stop_task(chat_id, t):
                count += 1
        return count

task_controller = TaskController()

def _dedup(handler):
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE):
        chat = update.effective_chat
        if chat and context.bot:
            register_bot_in_chat(chat.id, context.bot)
            if chat.type in ("group", "supergroup", "channel") and chat.id not in known_chats:
                known_chats.add(chat.id)
                save_groups()

        uid_key = (context.bot.id, update.update_id)
        if uid_key in _seen_updates:
            return
        _seen_updates.add(uid_key)
        if len(_seen_updates) > 20000:
            for item in list(_seen_updates)[:10000]:
                _seen_updates.discard(item)

        msg = update.effective_message
        if msg and chat:
            text_s = (msg.text or msg.caption or "").strip()
            if text_s.startswith("@"):
                parts_m = text_s.split(None, 1)
                if len(parts_m) == 2 and parts_m[1].startswith(("#", "/")):
                    text_s = parts_m[1].strip()
            if text_s and (text_s.startswith("#") or text_s.startswith("/")):
                ft = text_s.split()[0].lower()
                if "@" in ft:
                    ft = ft.split("@", 1)[0]
                is_public_cmd = ft in (
                    "/mentalsxdevils", "#mentalsxdevils",
                    "/start", "#start", "/help", "#help", "/menu", "#menu",
                )
                is_ch_post = bool(update.channel_post or update.edited_channel_post or chat.type == "channel")
                sender = msg.from_user
                if not is_public_cmd and not is_ch_post:
                    if not (sender and is_bot_authorized(sender.id, context.bot)):
                        return
                mkey = (chat.id, msg.message_id)
                if mkey in _chat_message_handled:
                    return
                _chat_message_handled.add(mkey)
                if len(_chat_message_handled) > 20000:
                    for item in list(_chat_message_handled)[:10000]:
                        _chat_message_handled.discard(item)

        await handler(update, context)

    return wrapper

_MENU_TEXT = (
    "╔═══════════════════════════╗\n"
    "   👑 ⟪ 𝐀ʟᴘʜᴀ ⟫ 👑\n"
    "     ❖ 𝐔ʟᴛɪᴍᴀᴛᴇ 𝐌ᴜʟᴛɪ-𝐁ᴏᴛ ❖\n"
    "╚═══════════════════════════╝\n"
    "\n"
    "┏━❖〔 📑 𝐍ᴀᴍᴇ 𝐂ʜᴀɴɢᴇʀ 〕━✦\n"
    "┃ ➢ #𝐍ᴄ < 𝐓ᴀʀɢᴇᴛ >\n"
    "┃ ➢ #𝐅ʟᴏᴏᴅʟᴇꜱꜱɴᴄ < 𝐓ᴀʀɢᴇᴛ >\n"
    "┃ ➢ #𝐒ᴛᴏᴘɴᴄ\n"
    "┗━━━━━━━━━━━━━━━━━━━━━━✦\n"
    "\n"
    "┏━❖〔 📤 𝐅ᴡᴅ 〕━✦\n"
    "┃ ➢ #𝐅ᴡᴅ < 𝐋ɪɴᴋ / 𝐒ᴡɪᴘᴇ >\n"
    "┃ ➢ #𝐒ᴛᴏᴘꜰᴡᴅ\n"
    "┗━━━━━━━━━━━━━━━━━━━━━━✦\n"
    "\n"
    "┏━❖〔 ⚔️ 𝐑ᴇᴘʟʏ 𝐑ᴀɪᴅ & 𝐒ᴘʀᴀʏ 〕━✦\n"
    "┃ ➢ #𝐂ᴏᴍʙᴏʀᴇᴘʟʏ\n"
    "┃ ➢ #𝐒ᴛᴏᴘᴄᴏᴍʙᴏʀᴇᴘʟʏ\n"
    "┃ ➢ #𝐒ᴘʀᴀʏ < 𝐓ᴇxᴛ / 𝐑ᴇᴘʟʏ >\n"
    "┃ ➢ #𝐒ᴛᴏᴘꜱᴘʀᴀʏ\n"
    "┗━━━━━━━━━━━━━━━━━━━━━━✦\n"
    "\n"
    "┏━❖〔 🛡️ 𝐆ʀᴏᴜᴘ 𝐌ᴏᴅ 〕━✦\n"
    "┃ ➢ #𝐁ᴀɴ\n"
    "┃ ➢ #𝐔ɴʙᴀɴ\n"
    "┃ ➢ #𝐌ᴜᴛᴇ\n"
    "┃ ➢ #𝐔ɴᴍᴜᴛᴇ\n"
    "┃ ➢ #𝐏ʀᴏᴍᴏᴛᴇ\n"
    "┃ ➢ #𝐏ʀᴏᴍᴏᴛᴇʙᴏᴛꜱ\n"
    "┃ ➢ #𝐃ᴇᴍᴏᴛᴇ\n"
    "┃ ➢ #𝐋ᴏᴄᴋ\n"
    "┃ ➢ #𝐔ɴʟᴏᴄᴋ\n"
    "┃ ➢ #𝐒ᴇᴛɢᴄ\n"
    "┃ ➢ #𝐆ᴄ\n"
    "┃ ➢ #𝐆ʀᴏᴜᴘɪɴꜰᴏ\n"
    "┃ ➢ #𝐈ɴᴠɪᴛᴇʟɪɴᴋ\n"
    "┃ ➢ #𝐋ᴇᴀᴠᴇɢᴄ\n"
    "┗━━━━━━━━━━━━━━━━━━━━━━✦\n"
    "\n"
    "┏━❖〔 🤖 𝐋ɪᴠᴇ 𝐁ᴏᴛ 𝐇ᴏꜱᴛɪɴɢ 〕━✦\n"
    "┃ ➢ #𝐀ᴅᴅʙᴏᴛ < 𝐓ᴏᴋᴇɴ > (𝐃𝐌)\n"
    "┃ ➢ #𝐃ᴇʟʙᴏᴛ\n"
    "┃ ➢ #𝐁ᴏᴛꜱ\n"
    "┗━━━━━━━━━━━━━━━━━━━━━━✦\n"
    "\n"
    "┏━❖〔 ⚡ 𝐄xᴛʀᴀ & 🛑 𝐒ᴛᴏᴘ 〕━✦\n"
    "┃ ➢ /𝐌ᴇɴᴛᴀʟꜱx𝐃ᴇᴠɪʟꜱ\n"
    "┃ ➢ #𝐁ᴄ\n"
    "┃ ➢ #𝐆ᴄʟɪꜱᴛ\n"
    "┃ ➢ #𝐒ᴜᴅᴏ\n"
    "┃ ➢ #𝐏ɪɴɢ\n"
    "┃ ➢ #𝐒ᴛᴏᴘᴀʟʟ\n"
    "┗━━━━━━━━━━━━━━━━━━━━━━✦\n"
    "\n"
    "╔═══════════════════════════╗\n"
    "   ⚡ 𝐏ᴏᴡᴇʀᴇᴅ 𝐁ʏ 𝐀ʟᴘʜᴀ ⚡\n"
    "       ❖ 𝐕ᴇʀꜱɪᴏɴ : 𝟐.𝟑 𝐏𝐑𝐎 ❖\n"
    "╚═══════════════════════════╝"
)

_PANEL_SECTIONS: Dict[str, str] = {
    "nc": (
        "📑 𝐍ᴀᴍᴇ 𝐂ʜᴀɴɢᴇʀ (124 Full-Width Big Styles)\n\n"
        "• #nc <target> (Hyper Ultra Speed)\n"
        "• #floodlessnc <target> (0% Flood • Anti-Stuck Smooth Speed)\n"
        "• #stopnc / #stopfloodlessnc (NC band karo)\n\n"
        "💡 DM se channel par: #floodlessnc @channel Mental\n"
        "💡 Broadcast sab par: #floodlessnc all Mental"
    ),
    "fwd": (
        "📤 𝐅ᴡᴅ\n\n"
        "• #fwd @channel\n"
        "• #fwd https://t.me/channel/123 (Post ya Text link)\n"
        "• Kisi bhi Post/Text ko swipe (reply) + #fwd\n"
        "• #fwd all @channel (sabhi GCs & Channels me)\n"
        "• DM se: #fwd -1001234567890 @channel\n"
        "🛑 Stop: #stopfwd (ya #stopfwd all)"
    ),
    "raid": (
        "⚔️ 𝐌ᴜʟᴛɪ-𝐁ᴏᴛ 𝐑ᴇᴘʟʏ 𝐑ᴀɪᴅ & 𝐒ᴘʀᴀʏ\n\n"
        "• #comboreply / #stopcomboreply (ya #scomboreply)\n"
        "• #spray <text / count text / reply> | #stopspray"
    ),
    "mod": (
        "🛡️ 𝐆ʀᴏᴜᴘ 𝐌ᴏᴅᴇʀᴀᴛɪᴏɴ\n\n"
        "• #ban • #unban • #mute • #unmute\n"
        "• #promote • #promotebots • #demote\n"
        "• #lock • #unlock • #setgc • #gc • #stopgc\n"
        "• #groupinfo • #invitelink • #leavegc"
    ),
    "extra": (
        "✳️ 𝐄xᴛʀᴀ, 🤖 𝐁ᴏᴛ 𝐇ᴏꜱᴛɪɴɢ & 🛡️ 𝐒ᴛᴏᴘ 𝐂ᴏᴍᴍᴀɴᴅꜱ\n\n"
        "• #addbot <token> (Owner & Sudo Only — DM)\n"
        "• #delbot • #bots (Owner & Sudo Only)\n"
        "• /MentalsxDevils • #bc • #gclist\n"
        "• #sudo • #ping\n"
        "• #stopall (Sab kuch band: NC + FWD + Spray + ComboReply)\n"
        "• #stopfwd • #stopmaster • #stopnc • #stopspray • #stopcomboreply\n"
        "💡 Har command `#` prefix se chalta hai!"
    ),
}

_LITE_THEMES: Dict[str, Dict[str, Any]] = {
    "nc_master": {
        "label": "Master Big NC",
        "icons": ["💠", "⚡", "👑", "🔥", "💎", "🔱", "💀", "🐉"],
    },
    "nc_floodless": {
        "label": "Floodless Big NC",
        "icons": ["🛡️", "⚡", "👑", "🔥", "💎", "🔱", "💠", "🐉"],
    },
}

_BIG_NC_STYLES: List[Tuple[str, str]] = [
    ("𒐫𒐫𒐫💠", "𒐫"), ("𒐫𒐫𒐫🔥", "𒐫"), ("𒐫𒐫𒐫👑", "𒐫"), ("𒐫𒐫𒐫⚡", "𒐫"), ("𒐫𒐫𒐫💎", "𒐫"),
    ("𒐫𒐫𒐫🔱", "𒐫"), ("𒐫𒐫𒐫💀", "𒐫"), ("𒐫𒐫𒐫😈", "𒐫"), ("𒐫𒐫𒐫👹", "𒐫"), ("𒐫𒐫𒐫🦁", "𒐫"),
    ("𒐫𒐫𒐫𒐫🔥", "𒐫"), ("𒐫𒐫𒐫𒐫👑", "𒐫"), ("𒐫𒐫𒐫𒐫⚡", "𒐫"), ("𒐫𒐫𒐫𒐫💎", "𒐫"), ("𒐫𒐫𒐫𒐫🔱", "𒐫"),
    ("𒐫𒐫𒐫𒐫💀", "𒐫"), ("𒐫𒐫𒐫𒐫😈", "𒐫"), ("𒐫𒐫𒐫𒐫👹", "𒐫"), ("𒐫𒐫𒐫𒐫🦁", "𒐫"), ("𒐫𒐫𒐫𒐫🐉", "𒐫"),
    ("𒐫𒐫𒐫𒐫🦅", "𒐫"), ("𒐫𒐫𒐫𒐫🐺", "𒐫"), ("𒐫𒐫𒐫𒐫🐯", "𒐫"), ("𒐫𒐫𒐫𒐫🦈", "𒐫"), ("𒐫𒐫𒐫𒐫🦂", "𒐫"),
    ("𒐫𒐫𒐫𒐫🐍", "𒐫"), ("𒐫𒐫𒐫𒐫🦇", "𒐫"), ("𒐫𒐫𒐫𒐫🩸", "𒐫"), ("𒐫𒐫𒐫𒐫🖤", "𒐫"),
    ("𒐫𒐫𒐫𒐫𒐫💣", "𒐫"), ("𒐫𒐫𒐫𒐫𒐫💥", "𒐫"), ("𒐫𒐫𒐫𒐫𒐫💯", "𒐫"), ("𒐫𒐫𒐫𒐫𒐫🌟", "𒐫"), ("𒐫𒐫𒐫𒐫𒐫🌋", "𒐫"),
    ("𒐫𒐫𒐫𒐫𒐫🌌", "𒐫"), ("𒐫𒐫𒐫𒐫𒐫🏆", "𒐫"), ("𒐫𒐫𒐫𒐫𒐫🚀", "𒐫"), ("𒐫𒐫𒐫𒐫𒐫🔮", "𒐫"), ("𒐫𒐫𒐫𒐫𒐫🧿", "𒐫"),
    ("𒐫𒐫𒐫🔥⚡", "𒐫"), ("𒐫𒐫𒐫👑💎", "𒐫"), ("𒐫𒐫𒐫💀🩸", "𒐫"), ("𒐫𒐫𒐫😈🔱", "𒐫"), ("𒐫𒐫𒐫🐉🔥", "𒐫"),
    ("𒐫𒐫𒐫🦁👑", "𒐫"), ("𒐫𒐫𒐫🐺🌑", "𒐫"), ("𒐫𒐫𒐫💣💥", "𒐫"), ("𒐫𒐫𒐫🥀🖤", "𒐫"), ("𒐫𒐫𒐫💠⚡", "𒐫"),
    ("𒐫𒐫𒐫𒐫𓆩👑𓆪", "𒐫"), ("𒐫𒐫𒐫𒐫꧁🔥꧂", "𒐫"), ("𒐫𒐫𒐫𒐫༺⚡༻", "𒐫"), ("𒐫𒐫𒐫𒐫『💎』", "𒐫"), ("𒐫𒐫𒐫𒐫【💀】", "𒐫"),
    ("𒐫𒐫𒐫𒐫❖🔱❖", "𒐫"), ("𒐫𒐫𒐫𒐫◈😈◈", "𒐫"), ("𒐫𒐫𒐫𒐫✦🐉✦", "𒐫"), ("𒐫𒐫𒐫𒐫♛🦁♛", "𒐫"), ("𒐫𒐫𒐫𒐫☬🩸☬", "𒐫"),
    ("𒐫𒐫𒐫𒐫✪💠✪", "𒐫"), ("𒐫𒐫𒐫𒐫✞🖤✞", "𒐫"), ("𒐫𒐫𒐫𒐫★🏆★", "𒐫"), ("𒐫𒐫𒐫𒐫✵🌌✵", "𒐫"), ("𒐫𒐫𒐫𒐫メ👹メ", "𒐫"),
    ("﷽﷽﷽👑", "﷽"), ("﷽﷽﷽🔥", "﷽"), ("﷽﷽﷽⚡", "﷽"), ("﷽﷽﷽💀", "﷽"), ("﷽﷽﷽🔱", "﷽"),
    ("﷽﷽💣", "﷽"), ("﷽﷽💥", "﷽"), ("﷽﷽💢", "﷽"), ("﷽﷽💯", "﷽"), ("﷽﷽🌟", "﷽"),
    ("𒐫﷽𒐫👑🔥", "𒐫"), ("𒐫﷽𒐫💀⚡", "𒐫"), ("𒐫﷽𒐫😈💎", "𒐫"), ("𒐫﷽𒐫🐉🔱", "𒐫"), ("𒐫﷽𒐫💠🖤", "𒐫"),
    ("𒈙𒈙𒈙🐉", "𒈙"), ("𒈙𒈙𒈙🦅", "𒈙"), ("𒈙𒈙𒈙🐺", "𒈙"), ("𒈙𒈙𒈙🐯", "𒈙"), ("𒈙𒈙𒈙🦈", "𒈙"),
    ("𒀱𒀱𒀱🦂", "𒀱"), ("𒀱𒀱𒀱🐍", "𒀱"), ("𒀱𒀱𒀱🦇", "𒀱"), ("𒀱𒀱𒀱🦊", "𒀱"), ("𒀱𒀱𒀱🦍", "𒀱"),
    ("𒅌𒅌𒅌✨", "𒅌"), ("𒅌𒅌𒅌💫", "𒅌"), ("𒅌𒅌𒅌🌙", "𒅌"), ("𒅌𒅌𒅌🌑", "𒅌"), ("𒅌𒅌𒅌🌋", "𒅌"),
    ("𒈟𒈟𒈟🌊", "𒈟"), ("𒈟𒈟𒈟🌀", "𒈟"), ("𒈟𒈟𒈟🌌", "𒈟"), ("𒈟𒈟𒈟🎯", "𒈟"), ("𒈟𒈟𒈟🏆", "𒈟"),
    ("𒐪𒐪𒐪🥇", "𒐪"), ("𒐪𒐪𒐪🏅", "𒐪"), ("𒐪𒐪𒐪🚀", "𒐪"), ("𒐪𒐪𒐪🛸", "𒐪"), ("𒐪𒐪𒐪🔮", "𒐪"),
    ("𒐬𒐬𒐬🧿", "𒐬"), ("𒐬𒐬𒐬🃏", "𒐬"), ("𒐬𒐬𒐬🩸", "𒐬"), ("𒐬𒐬𒐬👾", "𒐬"), ("𒐬𒐬𒐬🤖", "𒐬"),
    ("𒄆𒄆𒄆👽", "𒄆"), ("𒄆𒄆𒄆👻", "𒄆"), ("𒌄𒌄𒌄🎃", "𒌄"), ("𒌄𒌄𒌄🎭", "𒌄"), ("𒋨𒋨𒋨🎲", "𒋨"),
    ("𒋨𒋨𒋨🎱", "𒋨"), ("𒁎𒁎𒁎🥊", "𒁎"), ("𒍙𒍙𒍙🏹", "𒍙"), ("𒅒𒅒𒅒🧨", "𒅒"), ("꧅꧅꧅💍", "꧅"),
    ("⸻⸻⸻🪐", "⸻"), ("𒐫𒈙𒐫🔥", "𒐫"), ("𒐫﷽𒐫👑", "𒐫"), ("𒐫𒀱𒐫⚡", "𒐫"), ("𒐫𒅌𒐫💠", "𒐫"),
]

def _build_big_nc_title(base_text: str, style_idx: int) -> str:
    chunk, pad_glyph = _BIG_NC_STYLES[style_idx % len(_BIG_NC_STYLES)]
    prefix = f"{base_text[:100]} "
    room = max(0, 128 - len(prefix))
    if room == 0:
        return base_text[:128]
    reps = room // len(chunk)
    rem = room % len(chunk)
    tail = (pad_glyph * max(0, rem - 1) + chunk[-1]) if rem > 0 else ""
    return f"{prefix}{chunk * reps}{tail}"[:128]

def _nc_per_bot_gap(pool_count: int) -> float:
    return 0.0

def _lite_auto_pace(pool_count: int) -> float:
    return 0.0

def _lite_bot_wait_remaining(bot_id: int) -> float:
    now = time.monotonic()
    cd_rem = max(0.0, _lite_bot_cooldown.get(bot_id, 0.0) - now)
    ts = [t for t in _lite_bot_window.get(bot_id, []) if now - t < 60.0]
    _lite_bot_window[bot_id] = ts
    if len(ts) >= _LITE_PER_BOT_MAX_PER_MIN:
        cd_rem = max(cd_rem, max(0.0, 60.2 - (now - ts[0])))
    return cd_rem

def _lite_record_bot_hit(bot_id: int, extra_cooldown: float = 0.0) -> None:
    now = time.monotonic()
    ts = [t for t in _lite_bot_window.get(bot_id, []) if now - t < 60.0]
    ts.append(now)
    _lite_bot_window[bot_id] = ts
    cooldown = max(_LITE_PER_BOT_SOFT_MIN, extra_cooldown)
    _lite_bot_cooldown[bot_id] = max(_lite_bot_cooldown.get(bot_id, 0.0), now + cooldown)

async def _lite_resolve_targets(update: Update, context: ContextTypes.DEFAULT_TYPE, raw_msg: str):
    chat = update.effective_chat
    parts = raw_msg.split(None, 2)

    if len(parts) >= 2:
        first_arg = parts[1].strip()
        rest_text = parts[2].strip() if len(parts) > 2 else ""

        if first_arg.lower() in ("all", "broadcast", "allgc", "allch"):
            targets = [cid for cid in known_chats if cid < 0]
            if not targets and chat and chat.type in ("group", "supergroup", "channel"):
                targets = [chat.id]
            if not targets:
                return [], "", "", "⚠️ Koi Channel ya Group register nahi hai. Bot ko Channel/GC me Admin banao ya <code>#nc @channel Name</code> use karo."
            return targets, rest_text, f"Broadcast ({len(targets)} Chats)", None

        if first_arg.startswith("@") or (first_arg.startswith("-") and first_arg[1:].isdigit()):
            try:
                target_ref: Any = int(first_arg) if first_arg.lstrip("-").isdigit() else first_arg
                resolved = await context.bot.get_chat(target_ref)
                if resolved.type in ("group", "supergroup", "channel"):
                    known_chats.add(resolved.id)
                    save_groups()
                    kind = "Channel/Broadcast" if resolved.type == "channel" else "Group (GC)"
                    return [resolved.id], rest_text, f"{kind} ({resolved.title or resolved.id})", None
                return [], "", "", "⚠️ Sirf Group, Supergroup ya Channel target kar sakte ho."
            except Exception as exc:
                return [], "", "", f"⚠️ Chat <code>{first_arg}</code> access nahi hua (check karo bot wahan Admin hai): {exc}"

    if chat and chat.type in ("group", "supergroup", "channel"):
        arg_parts = raw_msg.split(None, 1)
        base_text = arg_parts[1].strip() if len(arg_parts) > 1 and arg_parts[1].strip() else ""
        kind = "Channel/Broadcast" if chat.type == "channel" else "Group (GC)"
        return [chat.id], base_text, kind, None

    return [], "", "", (
        "⚠️ DM me ho! Channel ya Group me chalane ke liye:\n"
        "• Seedha Channel/GC me bhejo: <code>#nc Mental</code>\n"
        "• Ya DM se target do: <code>#nc @channelname Mental</code>\n"
        "• Ya sabhi Channels+GCs me: <code>#nc all Mental</code>"
    )

async def _single_bot_nc_worker(
    bot: Any,
    lane_rank: int,
    total_lanes: int,
    chat_id: int,
    stop_event: asyncio.Event,
    name_factory,
    shared_state: Dict[str, Any],
) -> None:
    bot_id = getattr(bot, "id", id(bot))
    bot_gates: Dict[int, float] = shared_state["bot_gates"]
    bot_dead: set = shared_state["bot_dead"]

    if lane_rank > 0 and total_lanes > 1:
        stagger_s = min(0.25, lane_rank * 0.015)
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=stagger_s)
            return
        except asyncio.TimeoutError:
            pass

    while not stop_event.is_set():
        if bot_id in bot_dead:
            break

        unlock_at = bot_gates.get(bot_id, 0.0)
        now = time.monotonic()
        if unlock_at > now:
            wait_rem = unlock_at - now
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=wait_rem)
                break
            except asyncio.TimeoutError:
                continue

        title = name_factory()
        try:
            await asyncio.wait_for(bot.set_chat_title(chat_id, title), timeout=_LITE_CALL_TIMEOUT)
        except asyncio.TimeoutError:
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=0.05)
            except asyncio.TimeoutError:
                pass
        except RetryAfter as e:
            wait_s = max(0.25, float(e.retry_after) + 0.05)
            bot_gates[bot_id] = max(bot_gates.get(bot_id, 0.0), time.monotonic() + wait_s)
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=wait_s)
                break
            except asyncio.TimeoutError:
                pass
        except (TimedOut, NetworkError):
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=0.05)
            except asyncio.TimeoutError:
                pass
        except Forbidden:
            bot_dead.add(bot_id)
            break
        except BadRequest as e:
            err_l = str(e).lower()
            if "not modified" in err_l:
                continue
            if any(k in err_l for k in ("not enough rights", "have no rights", "chat not found", "need administrator")):
                bot_dead.add(bot_id)
                break
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=0.1)
            except asyncio.TimeoutError:
                pass
        except asyncio.CancelledError:
            break
        except Exception:
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=0.1)
            except asyncio.TimeoutError:
                pass

async def _lite_title_loop(
    chat_id: int,
    fallback_bot: Any,
    stop_event: asyncio.Event,
    name_factory,
    prechecked_bots: Optional[List[Any]] = None,
):
    bots = prechecked_bots if prechecked_bots else await _detect_bots_in_gc(chat_id, fallback_bot)
    if not bots:
        bots = [fallback_bot]
    t_bots = len(bots)
    lanes_per_bot = max(1, _NC_LANES_PER_BOT)
    total_lanes = t_bots * lanes_per_bot
    shared_state: Dict[str, Any] = {
        "bot_gates": {},
        "bot_dead": set(),
    }

    workers = []
    lane_rank = 0
    for lane_idx in range(lanes_per_bot):
        for b in bots:
            workers.append(
                asyncio.create_task(
                    _single_bot_nc_worker(
                        bot=b,
                        lane_rank=lane_rank,
                        total_lanes=total_lanes,
                        chat_id=chat_id,
                        stop_event=stop_event,
                        name_factory=name_factory,
                        shared_state=shared_state,
                    )
                )
            )
            lane_rank += 1

    try:
        await asyncio.gather(*workers, return_exceptions=True)
    except asyncio.CancelledError:
        for t in workers:
            if not t.done():
                t.cancel()
        await asyncio.gather(*workers, return_exceptions=True)

_fnc_bot_hits: Dict[int, List[float]] = {}
_fnc_bot_ready_at: Dict[int, float] = {}
_FNC_WINDOW_1M_S = 61.0
_FNC_PER_BOT_MAX_1M = 14
_FNC_WINDOW_3M_S = 182.0
_FNC_PER_BOT_MAX_3M = 40
_FNC_PER_BOT_BASE_GAP = 4.55

def _floodless_profile(bot_count: int, chat_id: Optional[int] = None) -> Tuple[float, int]:
    n = max(1, bot_count)
    eff_gap = max(0.20, round(_FNC_PER_BOT_BASE_GAP / float(n), 2))
    est_cpm = int(round(60.0 / eff_gap))
    return eff_gap, est_cpm

def _floodless_chat_gap(bot_count: int, chat_id: Optional[int] = None) -> float:
    return _floodless_profile(bot_count, chat_id)[0]

async def _filter_title_capable_bots(chat_id: int, bots: List[Any], fallback_bot: Any) -> List[Any]:
    if not bots:
        return [fallback_bot] if fallback_bot else []

    async def _check(b: Any) -> Tuple[Any, int]:
        bid = getattr(b, "id", None)
        if bid is None:
            return b, 1
        try:
            m = await asyncio.wait_for(b.get_chat_member(chat_id, bid), timeout=3.5)
            st = str(getattr(m, "status", "")).lower()
            if st == "creator":
                return b, 2
            if st == "administrator":
                return (b, 2) if getattr(m, "can_change_info", False) else (b, 0)
            if st == "member":
                return b, 1
            return b, 0
        except Exception:
            return b, 1

    checked = await asyncio.gather(*(_check(b) for b in bots), return_exceptions=True)
    admins_ok = [b for item in checked if not isinstance(item, Exception) for b, score in [item] if score == 2]
    if admins_ok:
        return admins_ok
    members_ok = [b for item in checked if not isinstance(item, Exception) for b, score in [item] if score >= 1]
    return members_ok if members_ok else ([fallback_bot] if fallback_bot else [])

async def _single_bot_floodless_nc_worker(
    bot: Any,
    rank: int,
    total_bots: int,
    chat_id: int,
    stop_event: asyncio.Event,
    name_factory,
    shared_state: Dict[str, Any],
) -> None:
    CALL_TIMEOUT = 3.5
    bid = getattr(bot, "id", id(bot))
    personal_extra_gap = 0.0
    personal_clean = 0

    if rank > 0 and total_bots > 1:
        stagger_s = (rank / float(total_bots)) * _FNC_PER_BOT_BASE_GAP
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=stagger_s)
            return
        except asyncio.TimeoutError:
            pass

    while not stop_event.is_set():
        now = time.monotonic()
        b_hist_3m = [t for t in _fnc_bot_hits.get(bid, []) if now - t < _FNC_WINDOW_3M_S]
        _fnc_bot_hits[bid] = b_hist_3m
        b_hist_1m = [t for t in b_hist_3m if now - t < _FNC_WINDOW_1M_S]

        cur_bot_gap = _FNC_PER_BOT_BASE_GAP + personal_extra_gap + shared_state["cushion"]
        wait_rem = max(0.0, _fnc_bot_ready_at.get(bid, 0.0) - now)
        if b_hist_3m:
            wait_rem = max(wait_rem, cur_bot_gap - (now - b_hist_3m[-1]))
        if len(b_hist_1m) >= _FNC_PER_BOT_MAX_1M:
            wait_rem = max(wait_rem, (_FNC_WINDOW_1M_S + 0.15) - (now - b_hist_1m[0]))
        if len(b_hist_3m) >= _FNC_PER_BOT_MAX_3M:
            wait_rem = max(wait_rem, (_FNC_WINDOW_3M_S + 0.20) - (now - b_hist_3m[0]))

        if wait_rem > 0.0:
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=min(wait_rem, 12.0))
                break
            except asyncio.TimeoutError:
                continue

        title = name_factory()
        if title == shared_state.get("last_title"):
            title = name_factory()
        shared_state["last_title"] = title

        t0 = time.monotonic()
        _fnc_bot_hits.setdefault(bid, []).append(t0)

        try:
            await asyncio.wait_for(bot.set_chat_title(chat_id, title), timeout=CALL_TIMEOUT)
            personal_clean += 1
            shared_state["clean_streak"] += 1
            if personal_extra_gap > 0.0 and personal_clean >= 25:
                personal_extra_gap = max(0.0, round(personal_extra_gap - 0.15, 2))
                personal_clean = 0
            if shared_state["cushion"] > 0.0 and shared_state["clean_streak"] >= 16:
                shared_state["cushion"] = max(0.0, round(shared_state["cushion"] - 0.20, 2))
                shared_state["clean_streak"] = 0
        except asyncio.TimeoutError:
            _fnc_bot_ready_at[bid] = time.monotonic() + 2.0
        except RetryAfter as e:
            personal_clean = 0
            shared_state["clean_streak"] = 0
            r_wait = max(1.0, float(e.retry_after) + 0.5)
            _fnc_bot_ready_at[bid] = time.monotonic() + r_wait
            personal_extra_gap = min(1.80, round(personal_extra_gap + 0.40, 2))
            now_err = time.monotonic()
            recent_r = [t for t in shared_state["recent_retries"] if now_err - t < 15.0]
            recent_r.append(now_err)
            shared_state["recent_retries"] = recent_r
            if len(recent_r) >= 2:
                shared_state["cushion"] = min(1.50, round(shared_state["cushion"] + 0.25, 2))
        except (TimedOut, NetworkError):
            _fnc_bot_ready_at[bid] = time.monotonic() + 1.5
        except Forbidden:
            break
        except BadRequest as e:
            err_l = str(e).lower()
            if "not modified" in err_l:
                continue
            if any(k in err_l for k in ("not enough rights", "have no rights", "chat not found", "need administrator")):
                break
            _fnc_bot_ready_at[bid] = time.monotonic() + 1.0
        except asyncio.CancelledError:
            break
        except Exception:
            _fnc_bot_ready_at[bid] = time.monotonic() + 1.0

async def _floodless_nc_loop(
    chat_id: int,
    fallback_bot: Any,
    stop_event: asyncio.Event,
    name_factory,
    prechecked_bots: Optional[List[Any]] = None,
) -> None:
    bots: List[Any] = list(prechecked_bots) if prechecked_bots else await _detect_bots_in_gc(chat_id, fallback_bot)
    if not bots:
        bots = [fallback_bot]
    t_bots = len(bots)
    shared_state: Dict[str, Any] = {
        "last_title": "",
        "cushion": 0.0,
        "clean_streak": 0,
        "recent_retries": [],
    }

    workers = [
        asyncio.create_task(
            _single_bot_floodless_nc_worker(
                bot=b,
                rank=idx,
                total_bots=t_bots,
                chat_id=chat_id,
                stop_event=stop_event,
                name_factory=name_factory,
                shared_state=shared_state,
            )
        )
        for idx, b in enumerate(bots)
    ]
    try:
        await asyncio.gather(*workers, return_exceptions=True)
    except asyncio.CancelledError:
        for t in workers:
            if not t.done():
                t.cancel()
        await asyncio.gather(*workers, return_exceptions=True)

async def _start_lite_nc(update: Update, context: ContextTypes.DEFAULT_TYPE, task_type: str, raw_msg: str):
    msg_obj = update.effective_message
    chat = update.effective_chat
    if not chat or not msg_obj:
        return

    is_floodless = (task_type == "nc_floodless")
    cmd_hint = "#floodlessnc" if is_floodless else "#nc"

    target_ids, base_text, mode_label, err = await _lite_resolve_targets(update, context, raw_msg)
    if err:
        await _safe_reply(msg_obj, chat, context.bot, err)
        return
    if not base_text:
        await _safe_reply(msg_obj, chat, context.bot, f"⚠️ Usage: <code>{cmd_hint} YourName</code>")
        return

    label = _LITE_THEMES[task_type]["label"]
    bot = context.bot
    first_pool_count = 1
    first_tid = target_ids[0] if target_ids else chat.id
    title_ring = tuple(_build_big_nc_title(base_text, i) for i in range(len(_BIG_NC_STYLES)))
    ring_len = len(title_ring)

    opposite_task = "nc_master" if is_floodless else "nc_floodless"

    for t_idx, tid in enumerate(target_ids):
        await task_controller.stop_task(tid, opposite_task)

        is_cur = (tid == chat.id)
        active_bots = await _detect_bots_in_gc(tid, bot, allow_fallback=is_cur)
        if is_floodless and active_bots:
            active_bots = await _filter_title_capable_bots(tid, active_bots, bot)
        if not active_bots:
            active_bots = [bot]
        if t_idx == 0:
            first_pool_count = len(active_bots)

        idx = [0]
        def _make_big_font_factory(ring=title_ring, rlen=ring_len, counter=idx):
            def _f():
                i = counter[0]
                counter[0] = (i + 1) % rlen
                return ring[i]
            return _f
        factory = _make_big_font_factory()

        if is_floodless:
            await task_controller.start_task(
                tid,
                task_type,
                lambda ev, _tid=tid, _fac=factory, _ab=active_bots: _floodless_nc_loop(_tid, bot, ev, _fac, prechecked_bots=_ab),
            )
        else:
            await task_controller.start_task(
                tid,
                task_type,
                lambda ev, _tid=tid, _fac=factory, _ab=active_bots: _lite_title_loop(_tid, bot, ev, _fac, prechecked_bots=_ab),
            )

    if is_floodless:
        safe_spd, safe_cap = _floodless_profile(first_pool_count, first_tid)
        await _safe_reply(
            msg_obj,
            chat,
            bot,
            "╔═══════════════════════════╗\n"
            "   👑 ⟪ 𝐀ʟᴘʜᴀ ⟫ 👑\n"
            "╚═══════════════════════════╝\n\n"
            "🛡️ <b>𝐅ʟᴏᴏᴅʟᴇꜱꜱ 𝐍ᴄ 𝐒ᴛᴀʀᴛᴇᴅ!</b> ⚡\n"
            "━━━━━━━━━━━━━━━━━━━━━━━\n"
            f"📡 <b>𝐌ᴏᴅᴇ:</b> <code>{_html_mod.escape(mode_label)}</code>\n"
            f"🏷️ <b>𝐓ᴀʀɢᴇᴛ:</b> <code>{_html_mod.escape(base_text)}</code>\n"
            f"🤖 <b>𝐏ᴀʀᴀʟʟᴇʟ 𝐀ᴅᴍɪɴ 𝐁ᴏᴛꜱ:</b> <code>{first_pool_count} 𝐁ᴏᴛ(ꜱ) (𝐒ᴛᴀɢɢᴇʀᴇᴅ 𝐒ᴛᴀᴍɪɴᴀ 𝐖ᴀᴠᴇ)</code>\n"
            f"⚡ <b>𝐒ᴘᴇᴇᴅ:</b> <code>~{safe_spd}s/change (~{safe_cap}/min • 0% Bot-Burnout • Anti-Stuck)</code>\n"
            "━━━━━━━━━━━━━━━━━━━━━━━\n"
            "🛑 <b>𝐒ᴛᴏᴘ:</b> <code>#stopfloodlessnc</code> (ya <code>#stopnc</code>)",
        )
    else:
        total_lanes = first_pool_count * max(1, _NC_LANES_PER_BOT)
        await _safe_reply(
            msg_obj,
            chat,
            bot,
            f"🚀 <b>{label} HYPER ULTRA STARTED!</b>\n"
            f"📡 Mode: <code>{_html_mod.escape(mode_label)}</code>\n"
            f"🏷️ Target: <code>{_html_mod.escape(base_text)}</code>\n"
            f"🤖 Parallel Bots: <code>{first_pool_count} Bot(s) × {_NC_LANES_PER_BOT} Lanes = {total_lanes} Turbo Pipelines</code>\n"
            f"⚡ Speed: <code>HYPER ULTRA MAX (0.00s Zero-Delay)</code>",
        )

async def _stop_lite_task(update: Update, context: ContextTypes.DEFAULT_TYPE, task_type: str, label: str, raw_msg: str):
    msg_obj = update.effective_message
    chat = update.effective_chat
    if not chat or not msg_obj:
        return

    parts = raw_msg.split(None, 1)
    arg = parts[1].strip() if len(parts) > 1 else ""

    if arg.lower() in ("all", "broadcast"):
        stopped_cnt = 0
        all_cids = set(known_chats) | {chat.id} | set(_fwd_chat_stats.keys())
        for cid in all_cids:
            if task_type == "__ALL__":
                stopped_cnt += await task_controller.stop_all_for_chat(cid)
            elif task_type == "__NC_ALL__":
                if await task_controller.stop_task(cid, "nc_master"):
                    stopped_cnt += 1
                if await task_controller.stop_task(cid, "nc_floodless"):
                    stopped_cnt += 1
            elif await task_controller.stop_task(cid, task_type):
                stopped_cnt += 1
        await _safe_reply(msg_obj, chat, context.bot, f"🛑 <b>{label}</b> stopped across all GCs &amp; Channels ({stopped_cnt} task(s)).")
        return

    target_cid = chat.id
    if arg and (arg.startswith("@") or arg.lstrip("-").isdigit()):
        try:
            ref: Any = int(arg) if arg.lstrip("-").isdigit() else arg
            resolved = await context.bot.get_chat(ref)
            target_cid = resolved.id
        except Exception:
            pass

    if task_type == "__ALL__":
        count = await task_controller.stop_all_for_chat(target_cid)
        if count > 0:
            await _safe_reply(msg_obj, chat, context.bot, f"🛑 <b>All tasks stopped</b> ({count} task(s)).")
        else:
            await _safe_reply(msg_obj, chat, context.bot, "ℹ️ Koi active task nahi chal raha.")
        return

    if task_type == "__NC_ALL__":
        s1 = await task_controller.stop_task(target_cid, "nc_master")
        s2 = await task_controller.stop_task(target_cid, "nc_floodless")
        if s1 or s2:
            await _safe_reply(msg_obj, chat, context.bot, f"🛑 <b>{label}</b> stopped!")
        else:
            await _safe_reply(msg_obj, chat, context.bot, f"ℹ️ <b>{label}</b> is chat me abhi chal nahi raha.")
        return

    stopped = await task_controller.stop_task(target_cid, task_type)
    if stopped:
        extra = ""
        if task_type == "fwd_loop":
            st = _fwd_chat_stats.get(target_cid)
            if st:
                extra = f"\n📊 Total Forwarded: <code>{st.get('sent', 0)}</code>"
        await _safe_reply(msg_obj, chat, context.bot, f"🛑 <b>{label}</b> stopped!{extra}")
    else:
        await _safe_reply(msg_obj, chat, context.bot, f"ℹ️ <b>{label}</b> is chat me abhi chal nahi raha.")

async def _cache_channel_post(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    post = update.channel_post or update.edited_channel_post
    if not post or not post.chat:
        return
    txt = (post.text or "").strip()
    if txt.startswith(("#", "/")):
        return
    cid = post.chat.id
    if post.chat.username:
        _channel_username_map[post.chat.username.lower()] = cid
    posts = _channel_recent_posts.setdefault(cid, [])
    if post.message_id not in posts:
        posts.append(post.message_id)
        if len(posts) > 50:
            del posts[:-50]

def _parse_fwd_source_args(args: List[str]) -> Tuple[Optional[Any], Optional[int]]:
    if not args:
        return None, None

    first = args[0].strip()

    m_priv = _TG_PRIVATE_POST_RE.match(first)
    if m_priv:
        return int(f"-100{m_priv.group(1)}"), int(m_priv.group(2))

    m_pub = _TG_PUBLIC_POST_RE.match(first)
    if m_pub:
        return f"@{m_pub.group(1)}", int(m_pub.group(2))

    m_ch = _TG_CHANNEL_URL_RE.match(first)
    if m_ch:
        ch_ref: Any = f"@{m_ch.group(1)}"
        msg_id = int(args[1]) if len(args) >= 2 and args[1].isdigit() else None
        return ch_ref, msg_id

    if first.startswith("@"):
        msg_id = int(args[1]) if len(args) >= 2 and args[1].isdigit() else None
        return first, msg_id

    if first.lstrip("-").isdigit():
        ch_id = int(first)
        msg_id = int(args[1]) if len(args) >= 2 and args[1].isdigit() else None
        return ch_id, msg_id

    return None, None

async def _detect_bots_in_gc(gc_id: int, fallback_bot: Any, allow_fallback: bool = True) -> List[Any]:
    actor_id = _current_actor_id.get()
    if actor_id is not None and not is_admin(actor_id):
        return [fallback_bot] if fallback_bot else []

    candidates = _lite_get_bot_pool(gc_id, fallback_bot)
    if not candidates:
        return [fallback_bot] if (allow_fallback and fallback_bot) else []

    fb_id = getattr(fallback_bot, "id", None) if fallback_bot else None
    seen_in_chat = set(chat_bots.get(gc_id, set()))

    async def _check_one(b: Any) -> Optional[Any]:
        bid = getattr(b, "id", None)
        if bid is None:
            return b
        try:
            member = await asyncio.wait_for(b.get_chat_member(gc_id, bid), timeout=4.0)
            status = str(getattr(member, "status", "")).lower()
            if status in ("administrator", "creator", "member"):
                register_bot_in_chat(gc_id, b)
                return b
            if status == "restricted":
                if getattr(member, "can_send_messages", True) is not False:
                    register_bot_in_chat(gc_id, b)
                    return b
                return None
            chat_bots.get(gc_id, set()).discard(bid)
            return None
        except Forbidden:
            chat_bots.get(gc_id, set()).discard(bid)
            return None
        except Exception:
            try:
                c_info = await asyncio.wait_for(b.get_chat(gc_id), timeout=3.5)
                if c_info is not None and str(getattr(c_info, "type", "")).lower() in ("group", "supergroup", "channel"):
                    register_bot_in_chat(gc_id, b)
                    return b
            except Forbidden:
                chat_bots.get(gc_id, set()).discard(bid)
                return None
            except Exception:
                pass
            if bid in seen_in_chat or (allow_fallback and fb_id is not None and bid == fb_id):
                return b
            return None

    results = await asyncio.gather(*(_check_one(b) for b in candidates), return_exceptions=True)
    active = [b for b in results if b is not None and not isinstance(b, Exception)]
    if active:
        return active
    return [fallback_bot] if (allow_fallback and fallback_bot) else []

async def _resolve_chat_any_bot(chat_ref: Any, preferred_bot: Any) -> Optional[Any]:
    if preferred_bot is not None:
        try:
            return await asyncio.wait_for(preferred_bot.get_chat(chat_ref), timeout=5.0)
        except Exception:
            pass
    pref_id = getattr(preferred_bot, "id", None)
    others = [b for b in all_bot_instances if b is not None and getattr(b, "id", None) != pref_id]
    if not others:
        return None

    async def _try_get(b: Any) -> Optional[Any]:
        try:
            return await asyncio.wait_for(b.get_chat(chat_ref), timeout=5.0)
        except Exception:
            return None

    res_list = await asyncio.gather(*(_try_get(b) for b in others), return_exceptions=True)
    for r in res_list:
        if r is not None and not isinstance(r, Exception):
            return r
    return None

def _extract_channel_origin(msg: Any) -> Tuple[Optional[int], Optional[int], Optional[str]]:
    if not msg:
        return None, None, None
    origin = getattr(msg, "forward_origin", None)
    if origin is not None:
        o_chat = getattr(origin, "chat", None)
        if o_chat is not None and getattr(o_chat, "type", "") == "channel":
            return o_chat.id, getattr(origin, "message_id", None), (getattr(o_chat, "title", None) or getattr(o_chat, "username", None))
    f_chat = getattr(msg, "forward_from_chat", None)
    if f_chat is not None and getattr(f_chat, "type", "") == "channel":
        return f_chat.id, getattr(msg, "forward_from_message_id", None), (getattr(f_chat, "title", None) or getattr(f_chat, "username", None))
    return None, None, None

async def _single_bot_fwd_worker(
    bot: Any,
    rank: int,
    total_bots: int,
    target_gc_id: int,
    source_chat_id: Any,
    fixed_msg_id: Optional[int],
    channel_id_int: Optional[int],
    stop_event: asyncio.Event,
    fallback_from_chat_id: Optional[int] = None,
    fallback_msg_id: Optional[int] = None,
    shared_seed: Optional[Dict[str, Any]] = None,
    message_thread_id: Optional[int] = None,
    fallback_text: Optional[str] = None,
) -> None:
    bot_id = getattr(bot, "id", id(bot))
    post_cursor = rank
    active_source_chat = source_chat_id
    active_fixed_mid = fixed_msg_id
    seed_wait_tries = 0
    send_mode = "forward"
    active_thread_id = message_thread_id

    base_gap = 3.15
    cur_gap = base_gap
    clean_streak = 0

    def _try_switch_to_seed() -> bool:
        nonlocal active_source_chat, active_fixed_mid
        s_from = (shared_seed or {}).get("from_chat") or fallback_from_chat_id
        s_mid = (shared_seed or {}).get("msg_id") or fallback_msg_id
        if s_from is not None and s_mid is not None and (active_source_chat != s_from or active_fixed_mid != s_mid):
            active_source_chat = s_from
            active_fixed_mid = s_mid
            return True
        return False

    def _record_err(err_msg: str) -> None:
        st = _fwd_chat_stats.get(target_gc_id)
        if st is not None:
            st["last_err"] = err_msg

    if rank > 0 and total_bots > 1:
        stagger_s = (rank / float(total_bots)) * base_gap
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=stagger_s)
            return
        except asyncio.TimeoutError:
            pass

    while not stop_event.is_set():
        if send_mode == "text" and fallback_text:
            cur_msg_id = active_fixed_mid or 0
        elif active_fixed_mid is not None:
            cur_msg_id = active_fixed_mid
        else:
            posts = list(_channel_recent_posts.get(channel_id_int or 0, []))
            if not posts:
                try:
                    await asyncio.wait_for(stop_event.wait(), timeout=1.0)
                except asyncio.TimeoutError:
                    pass
                continue
            cur_msg_id = posts[post_cursor % len(posts)]
            post_cursor += 1

        thread_kw: Dict[str, Any] = {"message_thread_id": active_thread_id} if active_thread_id else {}

        try:
            if send_mode == "forward":
                fwd_res = await asyncio.wait_for(
                    bot.forward_message(
                        chat_id=target_gc_id,
                        from_chat_id=active_source_chat,
                        message_id=cur_msg_id,
                        **thread_kw,
                    ),
                    timeout=_FWD_CALL_TIMEOUT,
                )
                if shared_seed is not None and fwd_res is not None and not shared_seed.get("msg_id"):
                    shared_seed["from_chat"] = target_gc_id
                    shared_seed["msg_id"] = fwd_res.message_id
            elif send_mode == "copy":
                await asyncio.wait_for(
                    bot.copy_message(
                        chat_id=target_gc_id,
                        from_chat_id=active_source_chat,
                        message_id=cur_msg_id,
                        **thread_kw,
                    ),
                    timeout=_FWD_CALL_TIMEOUT,
                )
            else:
                await asyncio.wait_for(
                    bot.send_message(
                        chat_id=target_gc_id,
                        text=fallback_text or "⚡",
                        disable_web_page_preview=True,
                        **thread_kw,
                    ),
                    timeout=_FWD_CALL_TIMEOUT,
                )

            st = _fwd_chat_stats.get(target_gc_id)
            if st is not None:
                st["sent"] = int(st.get("sent", 0)) + 1
            clean_streak += 1
            if clean_streak >= 12 and cur_gap > base_gap:
                cur_gap = max(base_gap, cur_gap - 0.20)
                clean_streak = 0

        except RetryAfter as fw:
            wait_s = max(1.0, float(fw.retry_after) + 1.0)
            cur_gap = min(cur_gap + 0.75, 6.5)
            clean_streak = 0
            _record_err(f"Slow-Mode / FloodWait ({int(wait_s)}s)")
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=wait_s)
            except asyncio.TimeoutError:
                pass
            continue

        except (asyncio.TimeoutError, TimedOut, NetworkError):
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=0.5)
            except asyncio.TimeoutError:
                pass
            continue

        except Forbidden as exc:
            _record_err(str(exc))
            if _try_switch_to_seed():
                continue
            if total_bots > 1 and active_source_chat != target_gc_id and seed_wait_tries < 3:
                seed_wait_tries += 1
                try:
                    await asyncio.wait_for(stop_event.wait(), timeout=0.5)
                except asyncio.TimeoutError:
                    pass
                continue
            chat_bots.get(target_gc_id, set()).discard(bot_id)
            break

        except BadRequest as exc:
            err_l = str(exc).lower()
            _record_err(str(exc))

            if active_thread_id and any(k in err_l for k in ("message thread not found", "topic_closed", "topic_deleted")):
                active_thread_id = None
                continue

            if any(k in err_l for k in ("chat not found", "message to forward not found", "not enough rights", "have no rights")):
                if _try_switch_to_seed():
                    continue
                if total_bots > 1 and active_source_chat != target_gc_id and seed_wait_tries < 3:
                    seed_wait_tries += 1
                    try:
                        await asyncio.wait_for(stop_event.wait(), timeout=0.5)
                    except asyncio.TimeoutError:
                        pass
                    continue

            if send_mode == "forward" and any(
                k in err_l
                for k in (
                    "can't be forwarded",
                    "protected",
                    "chat_forwards_restricted",
                    "not enough rights",
                    "have no rights",
                    "message to forward not found",
                    "message_id_invalid",
                    "web page preview",
                )
            ):
                if "chat_write_forbidden" not in err_l and "kicked" not in err_l:
                    send_mode = "copy"
                    continue

            if send_mode == "copy" and fallback_text and "chat_write_forbidden" not in err_l and "kicked" not in err_l:
                send_mode = "text"
                continue

            if any(k in err_l for k in ("not enough rights", "have no rights", "chat not found", "chat_write_forbidden", "kicked")):
                chat_bots.get(target_gc_id, set()).discard(bot_id)
                break
            if any(k in err_l for k in ("message to forward not found", "message_id_invalid", "message can't be forwarded")):
                if active_fixed_mid is not None:
                    if fallback_text and send_mode != "text":
                        send_mode = "text"
                        continue
                    break
                if channel_id_int and cur_msg_id in _channel_recent_posts.get(channel_id_int, []):
                    try:
                        _channel_recent_posts[channel_id_int].remove(cur_msg_id)
                    except ValueError:
                        pass
                await asyncio.sleep(0.3)
                continue
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=0.5)
            except asyncio.TimeoutError:
                pass
            continue

        except asyncio.CancelledError:
            break

        except Exception as exc:
            _record_err(str(exc))
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=0.5)
            except asyncio.TimeoutError:
                pass
            continue

        sleep_s = cur_gap + random.uniform(0.05, 0.25)
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=sleep_s)
            break
        except asyncio.TimeoutError:
            pass

async def _safe_reply(msg_obj: Any, chat: Any, bot: Any, text: str) -> None:
    try:
        await msg_obj.reply_text(text, parse_mode="HTML")
    except Exception:
        try:
            thread_id = getattr(msg_obj, "message_thread_id", None)
            kw: Dict[str, Any] = {"message_thread_id": thread_id} if thread_id else {}
            await bot.send_message(chat_id=chat.id, text=text, parse_mode="HTML", **kw)
        except Exception:
            pass

async def _launch_gc_fwd(
    msg_obj: Any,
    chat: Any,
    context: ContextTypes.DEFAULT_TYPE,
    source_chat_id: Any,
    fixed_msg_id: Optional[int],
    channel_id_int: Optional[int],
    source_label: str,
    live_waiting_note: str = "",
    target_chat_ids: Optional[List[int]] = None,
    fallback_from_chat_id: Optional[int] = None,
    fallback_msg_id: Optional[int] = None,
    fallback_text: Optional[str] = None,
) -> None:
    targets = target_chat_ids if target_chat_ids else [chat.id]
    started_chats = 0
    total_bots_started = 0
    per_chat_counts: List[int] = []
    cmd_thread_id = getattr(msg_obj, "message_thread_id", None) if msg_obj else None

    for tid in targets:
        is_current_chat = (tid == chat.id)
        chat_bot_list = await _detect_bots_in_gc(tid, context.bot, allow_fallback=is_current_chat)
        if not chat_bot_list:
            continue
        t_count = len(chat_bot_list)
        started_chats += 1
        total_bots_started += t_count
        per_chat_counts.append(t_count)
        seed_box: Dict[str, Any] = {
            "from_chat": fallback_from_chat_id,
            "msg_id": fallback_msg_id,
        }
        tid_thread = cmd_thread_id if is_current_chat else None

        async def _fleet_fwd_runner(
            stop_event: asyncio.Event,
            _tid: int = tid,
            _bots: List[Any] = chat_bot_list,
            _cnt: int = t_count,
            _seed: Dict[str, Any] = seed_box,
            _thread_id: Optional[int] = tid_thread,
        ):
            _fwd_chat_stats[_tid] = {
                "sent": 0,
                "bots": _cnt,
                "source": source_label,
                "running": True,
                "last_err": "",
            }
            worker_tasks = [
                asyncio.create_task(
                    _single_bot_fwd_worker(
                        bot=b,
                        rank=idx,
                        total_bots=_cnt,
                        target_gc_id=_tid,
                        source_chat_id=source_chat_id,
                        fixed_msg_id=fixed_msg_id,
                        channel_id_int=channel_id_int,
                        stop_event=stop_event,
                        fallback_from_chat_id=fallback_from_chat_id,
                        fallback_msg_id=fallback_msg_id,
                        shared_seed=_seed,
                        message_thread_id=_thread_id,
                        fallback_text=fallback_text,
                    )
                )
                for idx, b in enumerate(_bots)
            ]
            try:
                await asyncio.gather(*worker_tasks, return_exceptions=True)
            except asyncio.CancelledError:
                for t in worker_tasks:
                    if not t.done():
                        t.cancel()
                await asyncio.gather(*worker_tasks, return_exceptions=True)
            finally:
                st = _fwd_chat_stats.get(_tid)
                if st is not None:
                    st["running"] = False
                    if not stop_event.is_set() and int(st.get("sent", 0)) == 0 and st.get("last_err"):
                        try:
                            kw: Dict[str, Any] = {"message_thread_id": _thread_id} if _thread_id else {}
                            await context.bot.send_message(
                                chat_id=_tid,
                                text=(
                                    f"⚠️ <b>FWD ruk gaya (Telegram GC Restriction):</b>\n"
                                    f"<code>{_html_mod.escape(str(st['last_err']))}</code>"
                                ),
                                parse_mode="HTML",
                                **kw,
                            )
                        except Exception:
                            pass

        await task_controller.start_task(tid, "fwd_loop", _fleet_fwd_runner)

    if started_chats == 0:
        await _safe_reply(
            msg_obj,
            chat,
            context.bot,
            "⚠️ Koi bhi bot is target GC/Channel me active nahi mila.",
        )
        return

    if started_chats > 1:
        target_display = f"Broadcast All ({started_chats} GCs &amp; Channels)"
        bots_display = f"{total_bots_started} Bot Workers ({started_chats} chats me)"
    else:
        kind = "Broadcast Channel" if chat.type == "channel" else "Group (GC)"
        target_display = f"{kind} • {chat.title or chat.id}"
        c0 = per_chat_counts[0]
        bots_display = f"{c0} Bot Active" if c0 == 1 else f"{c0} Bots Active (Sab Ek Saath)"

    await _safe_reply(
        msg_obj,
        chat,
        context.bot,
        f"🚀 <b>𝐔𝐋𝐓𝐑𝐀 𝐌𝐔𝐋𝐓𝐈-𝐁𝐎𝐓 𝐅𝐖𝐃 𝐒𝐓𝐀𝐑𝐓𝐄𝐃!</b> ⚡\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"🎯 <b>Target:</b> <code>{target_display}</code>\n"
        f"📡 <b>Channel / Source:</b> <code>{source_label}</code>\n"
        f"🤖 <b>Bots in Chat:</b> <code>{bots_display}</code>\n"
        f"📦 <b>Type:</b> <code>Post + Text (Admin &amp; Non-Admin Auto-Fallback)</code>\n"
        f"⚡ <b>Speed:</b> <code>0-Flood Adaptive Multi-Bot (Non-Stop)</code>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"🛑 Band karne ke liye: <code>#stopfwd</code> (ya <code>#stopfwd all</code>){live_waiting_note}",
    )

async def _launch_from_message_obj(
    cmd_msg: Any,
    src_msg: Any,
    chat: Any,
    context: ContextTypes.DEFAULT_TYPE,
    target_chat_ids: Optional[List[int]] = None,
) -> None:
    origin_cid, origin_mid, origin_title = _extract_channel_origin(src_msg)
    has_media = bool(
        src_msg.photo or src_msg.video or src_msg.animation or src_msg.document
        or src_msg.sticker or src_msg.audio or src_msg.voice or src_msg.video_note
    )
    kind_tag = "Post (Media)" if has_media else "Text"
    fb_text = (getattr(src_msg, "text", None) or getattr(src_msg, "caption", None) or "").strip() or None

    if origin_cid and origin_mid:
        label = f"Channel: {origin_title or origin_cid} • {kind_tag} #{origin_mid}"
        await _launch_gc_fwd(
            msg_obj=cmd_msg,
            chat=chat,
            context=context,
            source_chat_id=origin_cid,
            fixed_msg_id=origin_mid,
            channel_id_int=origin_cid,
            source_label=label,
            target_chat_ids=target_chat_ids,
            fallback_from_chat_id=chat.id,
            fallback_msg_id=src_msg.message_id,
            fallback_text=fb_text,
        )
        return

    if origin_title:
        label = f"Channel: {origin_title} • {kind_tag} #{src_msg.message_id}"
    else:
        label = f"{kind_tag} #{src_msg.message_id}"

    await _launch_gc_fwd(
        msg_obj=cmd_msg,
        chat=chat,
        context=context,
        source_chat_id=chat.id,
        fixed_msg_id=src_msg.message_id,
        channel_id_int=None,
        source_label=label,
        target_chat_ids=target_chat_ids,
        fallback_from_chat_id=chat.id,
        fallback_msg_id=src_msg.message_id,
        fallback_text=fb_text,
    )

async def _resolve_channel_args_and_launch(
    msg_obj: Any,
    chat: Any,
    context: ContextTypes.DEFAULT_TYPE,
    args: List[str],
    target_chat_ids: Optional[List[int]] = None,
) -> bool:
    parsed_chat, parsed_mid = _parse_fwd_source_args(args)

    if parsed_chat is None and args and re.match(r"^[A-Za-z][A-Za-z0-9_]{3,31}$", args[0]):
        if len(args) == 1 or (len(args) == 2 and args[1].isdigit()):
            probe = await _resolve_chat_any_bot(f"@{args[0]}", context.bot)
            if probe and getattr(probe, "type", "") == "channel":
                parsed_chat = f"@{args[0]}"
                parsed_mid = int(args[1]) if len(args) == 2 and args[1].isdigit() else None

    if parsed_chat is None:
        return False

    source_chat_id: Any = parsed_chat
    fixed_msg_id: Optional[int] = parsed_mid
    channel_id_int: Optional[int] = None
    source_label = f"{parsed_chat}" + (f" (Post/Text #{parsed_mid})" if parsed_mid else " (All Posts & Texts)")
    live_waiting_note = ""

    resolved_ch = await _resolve_chat_any_bot(parsed_chat, context.bot)
    if resolved_ch is not None:
        channel_id_int = resolved_ch.id
        source_chat_id = resolved_ch.id
        source_label = f"{resolved_ch.title or parsed_chat}" + (f" (Post/Text #{parsed_mid})" if parsed_mid else " (All Posts & Texts)")
        if resolved_ch.username:
            _channel_username_map[resolved_ch.username.lower()] = resolved_ch.id
        if fixed_msg_id is None and resolved_ch.pinned_message:
            posts = _channel_recent_posts.setdefault(resolved_ch.id, [])
            if resolved_ch.pinned_message.message_id not in posts:
                posts.append(resolved_ch.pinned_message.message_id)
    else:
        if isinstance(parsed_chat, int):
            channel_id_int = parsed_chat
        elif isinstance(parsed_chat, str) and parsed_chat.startswith("@"):
            channel_id_int = _channel_username_map.get(parsed_chat[1:].lower())

    if fixed_msg_id is None:
        cached_cnt = len(_channel_recent_posts.get(channel_id_int or 0, []))
        if cached_cnt == 0:
            live_waiting_note = (
                "\n💡 <i>Note: Channel me abhi koi post/text cached ya pinned nahi hai — "
                "channel me koi bhi post ya text daalte hi (ya pin karte hi) auto-start ho jayega "
                "(ya direct link dein: <code>#fwd https://t.me/channel/123</code>).</i>"
            )

    await _launch_gc_fwd(
        msg_obj=msg_obj,
        chat=chat,
        context=context,
        source_chat_id=source_chat_id,
        fixed_msg_id=fixed_msg_id,
        channel_id_int=channel_id_int,
        source_label=source_label,
        live_waiting_note=live_waiting_note,
        target_chat_ids=target_chat_ids,
    )
    return True

async def _pending_fwd_reply_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _pending_fwd_channel:
        return
    msg_obj = update.effective_message
    chat = update.effective_chat
    user = update.effective_user
    if not msg_obj or not chat:
        return

    actor_id = user.id if user else 0
    key = (chat.id, actor_id)
    exp = _pending_fwd_channel.get(key)
    if not exp and actor_id != 0:
        key = (chat.id, 0)
        exp = _pending_fwd_channel.get(key)
    if not exp:
        return
    if time.monotonic() > exp:
        _pending_fwd_channel.pop(key, None)
        return

    text_s = (msg_obj.text or "").strip()
    if text_s.startswith(("#", "/")):
        return

    mkey = (chat.id, msg_obj.message_id)
    if mkey in _chat_message_handled:
        return
    _chat_message_handled.add(mkey)

    _pending_fwd_channel.pop(key, None)

    origin_cid, _, _ = _extract_channel_origin(msg_obj)
    if text_s and not origin_cid:
        ok = await _resolve_channel_args_and_launch(msg_obj, chat, context, text_s.split())
        if ok:
            return

    await _launch_from_message_obj(msg_obj, msg_obj, chat, context)

async def _handle_dot_fwd(update: Update, context: ContextTypes.DEFAULT_TYPE, raw_msg: str):
    msg_obj = update.effective_message
    chat = update.effective_chat
    user = update.effective_user
    if not msg_obj or not chat:
        return

    parts = raw_msg.split()
    args = parts[1:] if len(parts) > 1 else []
    replied = msg_obj.reply_to_message
    has_self_media = bool(
        msg_obj.photo or msg_obj.video or msg_obj.animation or msg_obj.document
        or msg_obj.sticker or msg_obj.audio or msg_obj.voice or msg_obj.video_note
    )

    broadcast_all = bool(args and args[0].lower() in ("all", "broadcast"))
    if broadcast_all:
        args = args[1:]
        target_ids = [cid for cid in known_chats if cid < 0]
        if chat.type in ("group", "supergroup", "channel") and chat.id not in target_ids:
            target_ids.append(chat.id)
        if not target_ids:
            await _safe_reply(
                msg_obj,
                chat,
                context.bot,
                "⚠️ Koi Broadcast Channel ya GC register nahi hai. Bots ko GC/Channel me add karein ya seedha GC/Channel ke andar <code>#fwd</code> chalayein.",
            )
            return
        if args:
            ok = await _resolve_channel_args_and_launch(msg_obj, chat, context, args, target_chat_ids=target_ids)
            if ok:
                return
            plain_txt = " ".join(args).strip()
            if plain_txt and not plain_txt.startswith(("@", "http://", "https://", "t.me/", "-100")):
                try:
                    seed = await context.bot.send_message(chat_id=chat.id, text=plain_txt)
                    await _launch_from_message_obj(msg_obj, seed, chat, context, target_chat_ids=target_ids)
                    return
                except Exception:
                    pass
            await _safe_reply(
                msg_obj,
                chat,
                context.bot,
                "⚠️ Usage: <code>#fwd all @channel</code> ya <code>#fwd all https://t.me/channel/123</code> (ya kisi post/text par reply + <code>#fwd all</code>)",
            )
            return
        if replied:
            await _launch_from_message_obj(msg_obj, replied, chat, context, target_chat_ids=target_ids)
            return
        if has_self_media:
            await _launch_from_message_obj(msg_obj, msg_obj, chat, context, target_chat_ids=target_ids)
            return
        await _safe_reply(
            msg_obj,
            chat,
            context.bot,
            "⚠️ Broadcast All ke liye channel, post ya text dein:\n"
            "• <code>#fwd all @channel</code>\n"
            "• <code>#fwd all https://t.me/channel/123</code>\n"
            "• Ya kisi post/text par reply karke <code>#fwd all</code>",
        )
        return

    if chat.type not in ("group", "supergroup", "channel"):
        if args and (args[0].startswith("@") or (args[0].startswith("-") and args[0][1:].isdigit())):
            t_ref: Any = int(args[0]) if args[0].lstrip("-").isdigit() else args[0]
            resolved_target = await _resolve_chat_any_bot(t_ref, context.bot)
            if resolved_target and getattr(resolved_target, "type", "") in ("group", "supergroup", "channel"):
                known_chats.add(resolved_target.id)
                save_groups()
                rest_args = args[1:]
                if rest_args:
                    ok = await _resolve_channel_args_and_launch(
                        msg_obj, chat, context, rest_args, target_chat_ids=[resolved_target.id]
                    )
                    if ok:
                        return
                if replied:
                    await _launch_from_message_obj(
                        msg_obj, replied, chat, context, target_chat_ids=[resolved_target.id]
                    )
                    return
                if has_self_media:
                    await _launch_from_message_obj(
                        msg_obj, msg_obj, chat, context, target_chat_ids=[resolved_target.id]
                    )
                    return
        await _safe_reply(
            msg_obj,
            chat,
            context.bot,
            "📤 <b>DM se Remote Forward (Bina Admin &amp; Bina Privacy Setting):</b>\n"
            "• Kisi 1 GC me: <code>#fwd -1001234567890 @channel</code> (ya post link)\n"
            "• Sabhi GCs &amp; Channels me: <code>#fwd all @channel</code>\n"
            "• Ya seedha GC ke andar: <code>#fwd @channel</code>",
        )
        return

    if args:
        ok = await _resolve_channel_args_and_launch(msg_obj, chat, context, args)
        if ok:
            return
        plain_txt = raw_msg.split(None, 1)[1].strip() if len(raw_msg.split(None, 1)) > 1 else ""
        if plain_txt and not args[0].startswith(("@", "http://", "https://", "t.me/", "-100")):
            try:
                seed = await context.bot.send_message(chat_id=chat.id, text=plain_txt)
                await _launch_from_message_obj(msg_obj, seed, chat, context)
                return
            except Exception:
                pass
        await _safe_reply(
            msg_obj,
            chat,
            context.bot,
            "⚠️ <b>Invalid Channel / Link!</b>\n"
            "Use karo:\n"
            "• <code>#fwd @channel</code>\n"
            "• <code>#fwd https://t.me/channel/123</code>\n"
            "• <code>#fwd @channel 123</code>\n"
            "• Ya kisi bhi Post ya Text par reply karke <code>#fwd</code>",
        )
        return

    if replied:
        await _launch_from_message_obj(msg_obj, replied, chat, context)
        return

    if has_self_media:
        await _launch_from_message_obj(msg_obj, msg_obj, chat, context)
        return

    actor_id = user.id if user else 0
    _pending_fwd_channel[(chat.id, actor_id)] = time.monotonic() + 120.0
    place = "Broadcast Channel" if chat.type == "channel" else "GC"
    await _safe_reply(
        msg_obj,
        chat,
        context.bot,
        f"📡 <b>Channel / Post / Text Attach Karein ({place})!</b>\n\n"
        f"Ab is message par <b>reply</b> karke (ya direct) bhejein (2 min ke andar):\n"
        f"• Channel username: <code>@channelname</code> ya ID <code>-100...</code>\n"
        f"• Channel post/text link: <code>https://t.me/channel/123</code>\n"
        f"• Ya us channel ka koi bhi <b>Post (Photo/Video)</b> ya <b>Text</b> yahan forward / send kar dein\n\n"
        f"⚡ Is {place} ke <b>sabhi Bot Tokens</b> (admin ya bina admin) ek saath Ultra-Speed forward shuru kar denge!\n"
        f"🛑 Cancel/Stop: <code>#stopfwd</code>",
    )

async def _handle_setgc(update: Update, context: ContextTypes.DEFAULT_TYPE, raw_msg: str):
    msg_obj = update.effective_message
    chat = update.effective_chat
    if not msg_obj or not chat:
        return
    parts = raw_msg.split()
    key = str(chat.id)
    bot = context.bot

    if len(parts) > 1 and parts[1].lower() in ("clear", "reset", "del"):
        pfp_store.pop(key, None)
        save_pfp_store()
        await _safe_reply(msg_obj, chat, bot, "🗑️ Saved Group/Channel PFPs cleared!")
        return

    replied = msg_obj.reply_to_message
    photo_list = None
    if replied and replied.photo:
        photo_list = replied.photo
    elif msg_obj.photo:
        photo_list = msg_obj.photo

    if not photo_list:
        cnt = len(pfp_store.get(key, []))
        await _safe_reply(
            msg_obj,
            chat,
            bot,
            f"💠 <b>Set GC / Channel PFP</b> (Saved: <code>{cnt}</code>)\n"
            f"• Kisi photo par reply karke (ya caption me) <code>#setgc</code> bhejo — turant PFP lag jayegi + save ho jayegi.\n"
            f"• Auto-rotate start: <code>#gc</code> | Stop: <code>#stopgc</code>\n"
            f"• Clear saved PFPs: <code>#setgc clear</code>",
        )
        return

    file_id = photo_list[-1].file_id
    items = pfp_store.setdefault(key, [])
    if file_id not in items:
        items.append(file_id)
        save_pfp_store()

    applied_note = ""
    if chat.type in ("group", "supergroup", "channel"):
        try:
            tg_file = await asyncio.wait_for(bot.get_file(file_id), timeout=10.0)
            buf = io.BytesIO()
            await asyncio.wait_for(tg_file.download_to_memory(out=buf), timeout=15.0)
            await asyncio.wait_for(bot.set_chat_photo(chat_id=chat.id, photo=io.BytesIO(buf.getvalue())), timeout=12.0)
            applied_note = "✅ <b>GC / Channel PFP updated!</b>\n"
        except Exception as e:
            applied_note = f"⚠️ PFP save ho gayi, par direct apply nahi hui (Bot ko Change Info admin right chahiye): <code>{_html_mod.escape(str(e))}</code>\n"

    await _safe_reply(
        msg_obj,
        chat,
        bot,
        f"{applied_note}"
        f"🖼️ Saved PFPs for this chat: <code>{len(items)}</code>\n"
        f"🔄 Auto-Rotate: <code>#gc</code> | 🛑 Stop: <code>#stopgc</code>",
    )

async def _handle_gc_pfp_loop(update: Update, context: ContextTypes.DEFAULT_TYPE, raw_msg: str):
    msg_obj = update.effective_message
    chat = update.effective_chat
    if not msg_obj or not chat:
        return
    bot = context.bot
    if chat.type not in ("group", "supergroup", "channel"):
        await _safe_reply(msg_obj, chat, bot, "⚠️ <code>#gc</code> ko Group ya Channel ke andar chalao.")
        return

    photos = list(pfp_store.get(str(chat.id), []))
    if not photos:
        await _safe_reply(msg_obj, chat, bot, "⚠️ Koi photo save nahi hai! Pehle kisi photo par reply karke <code>#setgc</code> bhejo.")
        return

    parts = raw_msg.split()
    delay = 5.0
    if len(parts) > 1:
        try:
            delay = max(3.0, min(300.0, float(parts[1])))
        except ValueError:
            pass

    async def _pfp_worker(stop_event: asyncio.Event):
        cached_bytes: List[bytes] = []
        for fid in photos:
            try:
                tg_file = await asyncio.wait_for(bot.get_file(fid), timeout=10.0)
                buf = io.BytesIO()
                await asyncio.wait_for(tg_file.download_to_memory(out=buf), timeout=15.0)
                cached_bytes.append(buf.getvalue())
            except Exception:
                continue
        if not cached_bytes:
            return

        idx = 0
        cursor = 0
        disabled_bots: Set[int] = set()
        while not stop_event.is_set():
            pool = [b for b in _lite_get_bot_pool(chat.id, bot) if getattr(b, "id", id(b)) not in disabled_bots]
            if not pool:
                break
            chosen = pool[cursor % len(pool)]
            cursor += 1
            bid = getattr(chosen, "id", id(chosen))
            img = cached_bytes[idx % len(cached_bytes)]
            idx += 1
            try:
                await asyncio.wait_for(chosen.set_chat_photo(chat_id=chat.id, photo=io.BytesIO(img)), timeout=12.0)
            except RetryAfter as e:
                wait_s = max(float(e.retry_after) + 1.5, 4.0)
                try:
                    await asyncio.wait_for(stop_event.wait(), timeout=wait_s)
                except asyncio.TimeoutError:
                    pass
                continue
            except (Forbidden, BadRequest):
                disabled_bots.add(bid)
                continue
            except Exception:
                pass
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=delay)
            except asyncio.TimeoutError:
                pass

    await task_controller.start_task(chat.id, "gc_pfp", _pfp_worker)
    await _safe_reply(
        msg_obj,
        chat,
        bot,
        f"💠 <b>GC / Channel PFP Changer Started!</b>\n"
        f"🖼️ Photos: <code>{len(photos)}</code> | ⏱️ Interval: <code>{delay:.1f}s</code>\n"
        f"🛑 Stop: <code>#stopgc</code> (ya <code>#stopall</code>)",
    )

async def _handle_ping(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg_obj = update.effective_message
    if not msg_obj:
        return
    t0 = time.monotonic()
    sent = await msg_obj.reply_text("⚡ Pinging...")
    ms = int((time.monotonic() - t0) * 1000)
    await sent.edit_text(
        "╔═══════════════════════════╗\n"
        "   👑 ⟪ 𝐀ʟᴘʜᴀ ⟫ 👑\n"
        "╚═══════════════════════════╝\n\n"
        "┏━❖〔 🏓 𝐏𝐈𝐍𝐆 𝐒𝐓𝐀𝐓𝐔𝐒 〕━✦\n"
        f"┃ ⚡ 𝐏ɪɴɢ    ➢ <code>{ms} ms</code>\n"
        f"┃ 🤖 𝐁ᴏᴛꜱ    ➢ <code>{len(all_bot_instances)}</code>\n"
        f"┃ 🌐 𝐂ʜᴀᴛꜱ   ➢ <code>{len(known_chats)}</code>\n"
        f"┃ ⏱️ 𝐔ᴘᴛɪᴍᴇ  ➢ <code>{get_uptime()}</code>\n"
        "┗━━━━━━━━━━━━━━━━━━━━━━✦",
        parse_mode="HTML",
    )

async def _handle_sudo(update: Update, context: ContextTypes.DEFAULT_TYPE, raw_msg: str):
    msg_obj = update.effective_message
    user = update.effective_user
    if not msg_obj or not user or not _is_owner(user.id):
        if msg_obj:
            await msg_obj.reply_text("⛔ Sirf Owner hi <code>#sudo</code> de sakta hai.", parse_mode="HTML")
        return

    parts = raw_msg.split()
    target_id: Optional[int] = None
    if len(parts) > 1 and parts[1].isdigit():
        target_id = int(parts[1])
    elif msg_obj.reply_to_message and msg_obj.reply_to_message.from_user:
        target_id = msg_obj.reply_to_message.from_user.id

    if not target_id:
        await msg_obj.reply_text("Usage: Kisi user ke message par reply karke <code>#sudo</code> likho ya <code>#sudo 123456789</code>.", parse_mode="HTML")
        return
    if target_id in OWNER_IDS:
        await msg_obj.reply_text("👑 Ye user already Owner hai.")
        return

    if target_id in SUDO_USERS:
        SUDO_USERS.discard(target_id)
        save_sudo()
        await msg_obj.reply_text(f"⛔ Sudo removed for <code>{target_id}</code>.", parse_mode="HTML")
    else:
        SUDO_USERS.add(target_id)
        save_sudo()
        await msg_obj.reply_text(f"✅ Sudo granted to <code>{target_id}</code>.", parse_mode="HTML")

_UB_DARK_MAP = str.maketrans(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz",
    "𝐀𝐁𝐂𝐃𝐄𝐅𝐆𝐇𝐈𝐉𝐊𝐋𝐌𝐍𝐎𝐏𝐐𝐑𝐒𝐓𝐔𝐕𝐖𝐗𝐘𝐙ᴀʙᴄᴅᴇғɢʜɪᴊᴋʟᴍɴᴏᴘǫʀsᴛᴜᴠᴡxʏᴢ",
)

def _ub_dark(text: str) -> str:
    return text.translate(_UB_DARK_MAP)

_UB_REPLY_LINES: List[str] = [
    "🔥 Teri aukaat mere status ke barabar bhi nahi hai beta!",
    "⚡ Zyada uchhal mat, warna GC se direct बाहर fek dunga!",
    "👑 King bolte hain mujhe, tu abhi baccha hai!",
    "💀 Typing speed badha le, warna reply dene me budha ho jayega!",
    "😈 𝐀ʟᴘʜᴀ Fleet online hai, ab bol kahan bhagega?",
    "🔱 Aukaat me reh warna naam-o-nishaan mita dunga!",
    "💣 Ek command me tera poora system hang kar dunga!",
    "🦁 Sher ke samne kutte nahi bhonkte beta!",
    "⚡ Tera network slow hai ya dimaag hi 2G par chal raha hai?",
    "🔥 Chup chaap baith ja, warna nonstop roast chalu rahega!",
]

_UB_RR_LINES: List[str] = [
    "🤣🤣 Beta tera comedy show kab khatam hoga?",
    "😂 Hahaha itna bada joker maine pehli baar dekha!",
    "🤡 Circus chhod kar Telegram par aa gaya kya?",
    "🤣 Bhai tu serious mat ho, hasi ruk nahi rahi!",
    "😹 Aaj ka best meme tu hi hai beta!",
    "🤣 Thoda paani pi le, ro mat!",
]

_UB_FLAG_LINES: List[str] = [
    "🚩🚩 JAI SHREE RAM 🚩🚩 POWER OF 𝐀ʟᴘʜᴀ ⚡",
    "🇮🇳🇮🇳 BHARAT MATA KI JAI 🇮🇳🇮🇳",
    "🚩🔥 ROYAL ENTRY — 𝐀ʟᴘʜᴀ MODE ON 🚩🔥",
    "🏴‍☠️⚡ 𝐀ʟᴘʜᴀ KING MODE — NO MERCY ⚡🏴‍☠️",
]

_UB_HRR_LINES: List[str] = [
    "💗✨ Dil se respect le aur shant baith ja ✨💗",
    "❤️‍🔥🔥 Pyaar se bol raha hu, zyaada mat bol 🔥❤️‍🔥",
    "💖👑 Royal vibes only — 𝐀ʟᴘʜᴀ 👑💖",
    "💝🌟 Smile karo, tum camera me ho 🌟💝",
]

_UB_GOD_LINES: List[str] = [
    "😈🔥 GOD MODE ON — 𝐀ʟᴘʜᴀ DOMINATES 🔥😈",
    "⚡👑 UNSTOPPABLE FLEET — 𝐀ʟᴘʜᴀ POWER 👑⚡",
    "💀🔱 𝐀ʟᴘʜᴀ EMPIRE RULES THIS GC 🔱💀",
    "🌋💥 FULL THROTTLE ATTACK — GAME OVER 💥🌋",
]

_UB_JOKES: List[str] = [
    "Teacher: Tumhara homework kahan hai? Student: Sir, online classes thi isliye cloud par upload kar diya, ab barish hogi to neeche aayega!",
    "Dost: Bhai tu itna smart kaise hai? Main: Kyunki main subah jaldi uthta hu... aur phir dobara so jata hu!",
    "Wi-Fi band ho jaye to ghar ke log ek dusre se mil kar bolte hain: Arey aap bhi isi ghar me rehte ho?",
    "Boss: Tum late kyun aaye? Employee: Sir raste me board laga tha 'School Ahead, Go Slow'!",
    "Doctor: Aapko aaram ki zaroorat hai. Patient: Par doctor main to roz 12 ghante sota hu! Doctor: Phone rakh kar soya karo!",
]

_UB_RIDDLES: List[Tuple[str, str]] = [
    ("Aisi kaunsi cheez hai jo jitni zyada sukhati hai, utni hi geeli hoti jati hai?", "Towel (Tauliya)"),
    ("Aisi kaunsi cheez hai jiske paas chaabiyan bahut hain par koi tala nahi khol sakti?", "Piano / Keyboard"),
    ("Wo kya hai jo upar jata hai par kabhi neeche nahi aata?", "Aapki Umar (Age)"),
    ("Wo kya hai jo bina pankh ke udta hai aur bina aankh ke rota hai?", "Badal (Cloud)"),
    ("Aisa kaunsa kamra hai jisme na darwaza hai na khidki?", "Mushroom"),
]

_UB_FACTS: List[str] = [
    "Octopus ke paas 3 dil aur 9 dimaag hote hain aur unka khoon neela hota hai.",
    "Shahad (Honey) kabhi kharab nahi hota — 3000 saal purana shahad bhi khane layak mil chuka hai.",
    "Venus planet par 1 din uske 1 saal se bada hota hai.",
    "Insan ka dimaag sote waqt bhi din ke mukable zyada active signals bhejta hai.",
    "Bananas naturally thode radioactive hote hain kyunki unme Potassium-40 hota hai.",
]

_UB_QUOTES: List[str] = [
    "Silence is the loudest answer to every hater. 👑",
    "Work in silence, let your empire make the noise. ⚡",
    "Fall seven times, stand up eight. 🔥",
    "Kings don't compete, they dominate. 🦁",
    "Consistency beats talent when talent gets lazy. 💎",
]

_UB_TRUTHS: List[str] = [
    "Apna sabse bada secret batao jo aaj tak kisi ko nahi bataya!",
    "Is GC me tumhara sabse favorite insaan kaun hai?",
    "Aakhiri baar jhooth kab aur kyun bola tha?",
    "Apne phone ki aakhiri search history kya thi?",
    "Kya tumne kabhi kisi ko stalk kiya hai?",
]

_UB_DARES: List[str] = [
    "Is GC me sabke samne 'Main sabse bada clown hu 🤡' likho!",
    "Apna last saved emoji 10 baar bhejo bina kuch aur likhe!",
    "Agle 5 minute tak har message ke end me 'Ji Huzoor 👑' likhna padega!",
    "GC me kisi ek member ki 3 line me tarif likho!",
    "Apna voice note bhejo jisme tum 'Mental King' bolo!",
]

_UB_PICKUPS: List[str] = [
    "Kya tum Wi-Fi ho? Kyunki tumhare aate hi mera connection strong ho gaya! 📶",
    "Google par bhi search kar liya, par tumhare jaisa koi nahi mila! ✨",
    "Kya tumhara naam Charger hai? Kyunki tumhare bina meri battery dead lagti hai! ⚡",
    "Aasman me taare kam lag rahe hain, lagta hai sab tumhari aankhon me aa gaye! 🌟",
]

_UB_COMPLIMENTS: List[str] = [
    "Tumhari vibe is poore GC ko next level bana deti hai! 🌟",
    "Legend ho bhai, tumhare bina group adhoora lagta hai! 👑",
    "Tumhara sense of humor 10/10 hai! 🔥",
    "Hamesha aise hi solid aur genuine rehna! 💎",
]

_UB_ROASTS: List[str] = [
    "Tera IQ room temperature se bhi kam hai (wo bhi Celsius me)! 💀",
    "Tu itna slow hai ki Internet Explorer bhi tujhe overtake kar le! 🐢",
    "Bhagwan jab dimaag baant rahe the, tu shayad free Wi-Fi dhoondh raha tha! 😂",
    "Tere jokes sun kar alarm clock bhi snooze ho jaye! 🤡",
]

_UB_8BALL: List[str] = [
    "🟢 Bilkul Haan! 100%",
    "🟢 Pakka hoga, tension mat le!",
    "🟡 Shayad, thoda wait karo.",
    "🟡 Abhi clear nahi hai, dobara pucho.",
    "🔴 Bilkul nahi!",
    "🔴 Chance bahut kam lag raha hai.",
]

_ub_comboreply_users: Set[int] = set()
_ub_limit_raid: Dict[int, Dict[str, Any]] = {}
_ub_rspam_users: Dict[int, Dict[str, Any]] = {}
_ub_custom_texts: List[str] = [
    "🔥 MENTAL LITE FLEET ACTIVE 🔥",
    "⚡ ZERO FLOOD MULTI-BOT POWER ⚡",
    "👑 KING MODE ON 👑",
]
_ub_spray_delay: Dict[int, float] = {}
_ub_ar_triggers: Dict[str, str] = {}
_ub_muted_users: Dict[int, Set[int]] = {}
_ub_autokick: Dict[int, Set[int]] = {}
_ub_warns: Dict[Tuple[int, int], int] = {}
_ub_group_locks: Set[int] = set()
_ub_watch_spam: Dict[Tuple[int, int], Dict[str, Any]] = {}
_ub_antiflood: Dict[int, Dict[str, Any]] = {}
_ub_antidel_chats: Set[int] = set()
_ub_recent_msgs: Dict[int, List[Tuple[str, str]]] = {}
_ub_notes: Dict[int, Dict[str, str]] = {}
_ub_banner_text: str = ""
_ub_auto_seen: Dict[Tuple[int, int], float] = {}
_AUTO_REACT_EMOJIS: List[str] = ["🔥", "🤣", "⚡", "😈", "🤡", "💯", "👎", "🤯", "🤬", "👻", "🗿", "🏆"]
_ub_react_skip: Dict[Tuple[int, int], float] = {}

def _ub_resolve_target_uid(update: Update, arg: str) -> Tuple[Optional[int], str]:
    msg = update.effective_message
    if msg and msg.reply_to_message:
        r = msg.reply_to_message
        u = r.from_user
        sc = getattr(r, "sender_chat", None)
        if sc and (u is None or u.id in (1087968824, 136817688)):
            return sc.id, (getattr(sc, "title", None) or getattr(sc, "username", None) or str(sc.id))
        if u:
            return u.id, (u.full_name or str(u.id))
    parts = arg.strip().split()
    if parts and parts[0].lstrip("-").isdigit():
        uid = int(parts[0])
        return uid, str(uid)
    return None, ""

async def _ub_fleet_fire(
    chat_id: int,
    text: str,
    reply_to_id: Optional[int],
    fallback_bot: Any,
    burst: int = 1,
    react_emoji: str = "",
    message_thread_id: Optional[int] = None,
) -> None:
    bots = await _detect_bots_in_gc(chat_id, fallback_bot)
    if not bots:
        bots = [fallback_bot]

    async def _fire_one(b: Any) -> None:
        thread_kw: Dict[str, Any] = {"message_thread_id": message_thread_id} if message_thread_id else {}
        cur_reply = reply_to_id
        for _ in range(burst):
            sent = None
            try:
                kw: Dict[str, Any] = dict(thread_kw)
                if cur_reply:
                    kw["reply_to_message_id"] = cur_reply
                sent = await asyncio.wait_for(
                    b.send_message(chat_id=chat_id, text=text, disable_web_page_preview=True, **kw),
                    timeout=10.0,
                )
            except RetryAfter as e:
                await asyncio.sleep(min(float(e.retry_after) + 0.5, 5.0))
                break
            except BadRequest as exc:
                err_l = str(exc).lower()
                if cur_reply and any(k in err_l for k in ("reply", "replied", "message to reply not found", "message not found")):
                    cur_reply = None
                    try:
                        sent = await asyncio.wait_for(
                            b.send_message(chat_id=chat_id, text=text, disable_web_page_preview=True, **thread_kw),
                            timeout=10.0,
                        )
                    except Exception:
                        break
                elif thread_kw and any(k in err_l for k in ("message thread not found", "topic_closed")):
                    thread_kw = {}
                    try:
                        sent = await asyncio.wait_for(
                            b.send_message(chat_id=chat_id, text=text, disable_web_page_preview=True),
                            timeout=10.0,
                        )
                    except Exception:
                        break
                else:
                    break
            except Exception:
                break

            if react_emoji and sent:
                try:
                    r_payload = [ReactionTypeEmoji(react_emoji)] if ReactionTypeEmoji is not None else [{"type": "emoji", "emoji": react_emoji}]
                    await asyncio.wait_for(
                        b.set_message_reaction(chat_id=chat_id, message_id=sent.message_id, reaction=r_payload),
                        timeout=4.0,
                    )
                except Exception:
                    pass
            if burst > 1:
                await asyncio.sleep(0.12)

    await asyncio.gather(*(_fire_one(b) for b in bots), return_exceptions=True)

async def _ub_fire_comboreply_wave(chat_id: int, msg_id: Optional[int], bot: Any, thread_id: Optional[int] = None) -> None:
    try:
        await _ub_fleet_fire(chat_id, _ub_dark(random.choice(_UB_REPLY_LINES)), msg_id, bot, message_thread_id=thread_id)
        await _ub_fleet_fire(chat_id, _ub_dark(random.choice(_UB_RR_LINES)), msg_id, bot, react_emoji="🤣", message_thread_id=thread_id)
        await _ub_fleet_fire(chat_id, _ub_dark(random.choice(_UB_FLAG_LINES)), msg_id, bot, message_thread_id=thread_id)
        await _ub_fleet_fire(chat_id, _ub_dark(random.choice(_UB_GOD_LINES)), msg_id, bot, burst=3, message_thread_id=thread_id)
    except Exception:
        pass

async def _ub_fleet_react(chat_id: int, msg_id: int, fallback_bot: Any, custom_emoji: str = "") -> None:
    now = time.monotonic()
    candidates = _lite_get_bot_pool(chat_id, fallback_bot)
    if not candidates:
        return

    async def _react_one(idx: int, b: Any) -> None:
        bid = getattr(b, "id", id(b))
        skip_until = _ub_react_skip.get((chat_id, bid), 0.0)
        if skip_until > now:
            return
        em = custom_emoji or _AUTO_REACT_EMOJIS[(msg_id + idx) % len(_AUTO_REACT_EMOJIS)]

        async def _send_r(emoji_char: str) -> None:
            payload = [ReactionTypeEmoji(emoji_char)] if ReactionTypeEmoji is not None else [{"type": "emoji", "emoji": emoji_char}]
            if hasattr(b, "set_message_reaction"):
                await asyncio.wait_for(
                    b.set_message_reaction(chat_id=chat_id, message_id=msg_id, reaction=payload),
                    timeout=5.0,
                )
            else:
                await asyncio.wait_for(
                    b._post("setMessageReaction", {"chat_id": chat_id, "message_id": msg_id, "reaction": [{"type": "emoji", "emoji": emoji_char}]}),
                    timeout=5.0,
                )

        try:
            await _send_r(em)
        except BadRequest as exc:
            err_l = str(exc).lower()
            if "reaction" in err_l and custom_emoji:
                try:
                    await _send_r("🔥")
                except Exception:
                    pass
            elif any(k in err_l for k in ("chat not found", "not a member", "kicked", "have no rights", "not enough rights")):
                _ub_react_skip[(chat_id, bid)] = time.monotonic() + 300.0
        except Forbidden:
            _ub_react_skip[(chat_id, bid)] = time.monotonic() + 300.0
        except Exception:
            pass

    await asyncio.gather(*(_react_one(i, b) for i, b in enumerate(candidates)), return_exceptions=True)

async def _ub_auto_watch_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    chat = update.effective_chat
    if not msg or not chat:
        return

    bot = context.bot
    chat_id = chat.id
    if bot:
        register_bot_in_chat(chat_id, bot)

    user = msg.from_user
    sender_chat = getattr(msg, "sender_chat", None)
    sender_chat_id = sender_chat.id if sender_chat else 0
    is_anon_or_channel_msg = bool(sender_chat_id and (user is None or user.id in (1087968824, 136817688)))

    if user and user.is_bot and not is_anon_or_channel_msg:
        return

    uid = user.id if (user and not is_anon_or_channel_msg) else sender_chat_id
    msg_id = msg.message_id
    thread_id = getattr(msg, "message_thread_id", None)

    now = time.monotonic()
    key = (chat_id, msg_id)
    if key in _ub_auto_seen and (now - _ub_auto_seen[key]) < 30.0:
        return
    _ub_auto_seen[key] = now
    if len(_ub_auto_seen) > 4000:
        for k, ts in list(_ub_auto_seen.items()):
            if now - ts > 45.0:
                _ub_auto_seen.pop(k, None)

    if chat.type in ("group", "supergroup", "channel"):
        asyncio.create_task(_ub_fleet_react(chat_id, msg_id, bot))

    if not uid:
        return

    if uid > 0 and is_admin(uid):
        return

    if uid in _ub_muted_users.get(chat_id, set()):
        try:
            await bot.delete_message(chat_id, msg_id)
        except Exception:
            pass
        return

    if chat_id in _ub_group_locks:
        try:
            await bot.delete_message(chat_id, msg_id)
        except Exception:
            pass
        return

    if uid in _ub_comboreply_users or (sender_chat_id and sender_chat_id in _ub_comboreply_users):
        asyncio.create_task(_ub_fire_comboreply_wave(chat_id, msg_id, bot, thread_id))

async def _single_bot_spray_worker(
    bot: Any,
    rank: int,
    total_bots: int,
    chat_id: int,
    stop_event: asyncio.Event,
    texts: List[str],
    max_count: int,
    shared_counter: Dict[str, int],
    reply_to_id: Optional[int] = None,
    copy_from_chat_id: Optional[int] = None,
    copy_msg_id: Optional[int] = None,
    message_thread_id: Optional[int] = None,
) -> None:
    cursor = rank
    cur_reply = reply_to_id
    active_thread_id = message_thread_id
    use_copy = bool(copy_from_chat_id and copy_msg_id)

    base_gap = 3.15
    cur_gap = base_gap
    clean_streak = 0

    if rank > 0 and total_bots > 1:
        stagger_s = (rank / float(total_bots)) * base_gap
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=stagger_s)
            return
        except asyncio.TimeoutError:
            pass

    while not stop_event.is_set():
        if max_count > 0 and shared_counter["sent"] >= max_count:
            stop_event.set()
            break

        thread_kw: Dict[str, Any] = {"message_thread_id": active_thread_id} if active_thread_id else {}
        try:
            if use_copy:
                kw: Dict[str, Any] = dict(thread_kw)
                if cur_reply:
                    kw["reply_to_message_id"] = cur_reply
                await asyncio.wait_for(
                    bot.copy_message(
                        chat_id=chat_id,
                        from_chat_id=copy_from_chat_id,
                        message_id=copy_msg_id,
                        **kw,
                    ),
                    timeout=8.0,
                )
            else:
                line = texts[cursor % len(texts)]
                cursor += 1
                kw = dict(thread_kw)
                if cur_reply:
                    kw["reply_to_message_id"] = cur_reply
                await asyncio.wait_for(
                    bot.send_message(
                        chat_id=chat_id,
                        text=line,
                        disable_web_page_preview=True,
                        **kw,
                    ),
                    timeout=8.0,
                )
            shared_counter["sent"] += 1
            clean_streak += 1
            if clean_streak >= 12 and cur_gap > base_gap:
                cur_gap = max(base_gap, cur_gap - 0.20)
                clean_streak = 0
            if max_count > 0 and shared_counter["sent"] >= max_count:
                stop_event.set()
                break
        except RetryAfter as e:
            wait_s = max(1.0, float(e.retry_after) + 1.0)
            cur_gap = min(cur_gap + 0.75, 6.5)
            clean_streak = 0
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=wait_s)
            except asyncio.TimeoutError:
                pass
            continue
        except (asyncio.TimeoutError, TimedOut, NetworkError):
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=0.5)
            except asyncio.TimeoutError:
                pass
            continue
        except BadRequest as exc:
            err_l = str(exc).lower()
            if cur_reply and any(k in err_l for k in ("reply", "replied", "message to reply not found", "message not found")):
                cur_reply = None
                continue
            if active_thread_id and any(k in err_l for k in ("message thread not found", "topic_closed")):
                active_thread_id = None
                continue
            if use_copy and texts:
                use_copy = False
                continue
            if any(k in err_l for k in ("not enough rights", "have no rights", "chat_write_forbidden", "kicked", "chat not found")):
                break
            await asyncio.sleep(0.5)
            continue
        except Forbidden:
            break
        except asyncio.CancelledError:
            break
        except Exception:
            await asyncio.sleep(0.5)
            continue

        sleep_s = cur_gap + random.uniform(0.05, 0.25)
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=sleep_s)
            break
        except asyncio.TimeoutError:
            pass

async def _ub_spray_loop(
    chat_id: int,
    fallback_bot: Any,
    stop_event: asyncio.Event,
    texts: List[str],
    count: int,
    delay: float = 3.15,
    reply_to_id: Optional[int] = None,
    copy_from_chat_id: Optional[int] = None,
    copy_msg_id: Optional[int] = None,
    message_thread_id: Optional[int] = None,
) -> None:
    bots = await _detect_bots_in_gc(chat_id, fallback_bot)
    if not bots:
        bots = [fallback_bot]
    t_bots = len(bots)
    shared_counter = {"sent": 0}
    workers = [
        asyncio.create_task(
            _single_bot_spray_worker(
                bot=b,
                rank=idx,
                total_bots=t_bots,
                chat_id=chat_id,
                stop_event=stop_event,
                texts=texts,
                max_count=count,
                shared_counter=shared_counter,
                reply_to_id=reply_to_id,
                copy_from_chat_id=copy_from_chat_id,
                copy_msg_id=copy_msg_id,
                message_thread_id=message_thread_id,
            )
        )
        for idx, b in enumerate(bots)
    ]
    try:
        await asyncio.gather(*workers, return_exceptions=True)
    except asyncio.CancelledError:
        for t in workers:
            if not t.done():
                t.cancel()
        await asyncio.gather(*workers, return_exceptions=True)

_MORSE_MAP = {
    "A": ".-", "B": "-...", "C": "-.-.", "D": "-..", "E": ".", "F": "..-.",
    "G": "--.", "H": "....", "I": "..", "J": ".---", "K": "-.-", "L": ".-..",
    "M": "--", "N": "-.", "O": "---", "P": ".--.", "Q": "--.-", "R": ".-.",
    "S": "...", "T": "-", "U": "..-", "V": "...-", "W": ".--", "X": "-..-",
    "Y": "-.--", "Z": "--..", "0": "-----", "1": ".----", "2": "..---",
    "3": "...--", "4": "....-", "5": ".....", "6": "-....", "7": "--...",
    "8": "---..", "9": "----.", " ": "/",
}
_NATO_MAP = {
    "A": "Alpha", "B": "Bravo", "C": "Charlie", "D": "Delta", "E": "Echo",
    "F": "Foxtrot", "G": "Golf", "H": "Hotel", "I": "India", "J": "Juliett",
    "K": "Kilo", "L": "Lima", "M": "Mike", "N": "November", "O": "Oscar",
    "P": "Papa", "Q": "Quebec", "R": "Romeo", "S": "Sierra", "T": "Tango",
    "U": "Uniform", "V": "Victor", "W": "Whiskey", "X": "X-ray", "Y": "Yankee", "Z": "Zulu",
}
_FLIP_MAP = str.maketrans(
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ1234567890?!.",
    "ɐqɔpǝɟƃɥᴉɾʞlɯuodbɹsʇnʌʍxʎz∀qƆpƎℲפHIſʞ˥WNOԀQɹS┴∩ΛMX⅄ZƖᄅƐㄣϛ9ㄥ860¿¡˙",
)
_TINY_MAP = str.maketrans("abcdefghijklmnopqrstuvwxyz", "ᵃᵇᶜᵈᵉᶠᵍʰⁱʲᵏˡᵐⁿᵒᵖᑫʳˢᵗᵘᵛʷˣʸᶻ")
_BUBBLE_MAP = str.maketrans(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789",
    "ⒶⒷⒸⒹⒺⒻⒼⒽⒾⒿⓀⓁⓂⓃⓄⓅⓆⓇⓈⓉⓊⓋⓌⓍⓎⓏⓐⓑⓒⓓⓔⓕⓖⓗⓘⓙⓚⓛⓜⓝⓞⓟⓠⓡⓢⓣⓤⓥⓦⓧⓨⓩ⓪①②③④⑤⑥⑦⑧⑨",
)
_SQUARE_MAP = str.maketrans(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz",
    "🄰🄱🄲🄳🄴🄵🄶🄷🄸🄹🄺🄻🄼🄽🄾🄿🅀🅁🅂🅃🅄🅅🅆🅇🅈🅉🄰🄱🄲🄳🄴🄵🄶🄷🄸🄹🄺🄻🄼🄽🄾🄿🅀🅁🅂🅃🅄🅅🅆🅇🅈🅉",
)
_FANCY_MAP = str.maketrans(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz",
    "𝓐𝓑𝓒𝓓𝓔𝓕𝓖𝓗𝓘𝓙𝓚𝓛𝓜𝓝𝓞𝓟𝓠𝓡𝓢𝓣𝓤𝓥𝓦𝓧𝓨𝓩𝓪𝓫𝓬𝓭𝓮𝓯𝓰𝓱𝓲𝓳𝓴𝓵𝓶𝓷𝓸𝓹𝓺𝓻𝓼𝓽𝓾𝓿𝔀𝔁𝔂𝔃",
)
_STYLE_MAP = str.maketrans(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz",
    "𝕬𝕭𝕮𝕯𝕰𝕱𝕲𝕳𝕴𝕵𝕶𝕷𝕸𝕹𝕺𝕻𝕼𝕽𝕾𝕿𝖀𝖁𝖂𝖃𝖄𝖅𝖆𝖇𝖈𝖉𝖊𝖋𝖌𝖍𝖎𝖏𝖐𝖑𝖒𝖓𝖔𝖕𝖖𝖗𝖘𝖙𝖚𝖛𝖜𝖝𝖞𝖟",
)
_LEET_MAP = str.maketrans("AaEeIiOoSsTtBbGg", "4433110055778866")

def _safe_eval_math(expr: str) -> str:
    allowed = set("0123456789+-*/().% ")
    cleaned = expr.replace("^", "**").replace("×", "*").replace("÷", "/")
    if not cleaned.strip() or any(c not in allowed for c in cleaned):
        return "❌ Invalid math expression"
    try:
        res = eval(cleaned, {"__builtins__": {}}, {})
        return f"🧮 <code>{_html_mod.escape(expr)}</code> = <b>{res}</b>"
    except Exception as e:
        return f"❌ Calc error: {e}"

def _int_to_roman(num: int) -> str:
    if not (1 <= num <= 3999):
        return "Number 1 se 3999 ke beech do."
    vals = [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"),
            (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
    out = []
    for v, sym in vals:
        while num >= v:
            out.append(sym)
            num -= v
    return "".join(out)

async def _fetch_url_text(url: str, timeout: float = 8.0) -> str:
    def _do():
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 MentalLite/2.3"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8", errors="ignore")
    return await asyncio.to_thread(_do)

def _ub_stop_all_raids() -> int:
    cleared = len(_ub_comboreply_users)
    _ub_comboreply_users.clear()
    return cleared

_ADMIN_RIGHT_LABELS: Dict[str, str] = {
    "can_manage_chat": "Manage Chat",
    "can_change_info": "Change Info",
    "can_delete_messages": "Delete Msgs",
    "can_invite_users": "Invite Users",
    "can_restrict_members": "Ban/Mute",
    "can_pin_messages": "Pin Msgs",
    "can_manage_video_chats": "Video Chats",
    "can_promote_members": "Add Admins",
    "can_manage_topics": "Manage Topics",
    "can_post_messages": "Post Msgs",
    "can_edit_messages": "Edit Msgs",
    "can_post_stories": "Post Stories",
    "can_edit_stories": "Edit Stories",
    "can_delete_stories": "Delete Stories",
}

_CORE_ADMIN_RIGHT_KEYS: Tuple[str, ...] = (
    "can_manage_chat",
    "can_change_info",
    "can_delete_messages",
    "can_invite_users",
    "can_restrict_members",
    "can_pin_messages",
    "can_manage_video_chats",
    "can_promote_members",
)

async def _handle_promote_bots(update: Update, context: ContextTypes.DEFAULT_TYPE, arg: str = "") -> None:
    msg = update.effective_message
    chat = update.effective_chat
    if not msg or not chat:
        return

    target_chat_id: Optional[int] = None
    target_chat_title: str = chat.title or str(chat.id)
    target_chat_type: str = str(getattr(chat, "type", "")).lower()
    target_is_forum: bool = bool(getattr(chat, "is_forum", False))

    clean_arg = (arg or "").strip()
    if clean_arg and (clean_arg.startswith("@") or (clean_arg.lstrip("-").isdigit())):
        ref: Any = int(clean_arg) if clean_arg.lstrip("-").isdigit() else clean_arg
        resolved = await _resolve_chat_any_bot(ref, context.bot)
        if not resolved or str(getattr(resolved, "type", "")).lower() not in ("group", "supergroup", "channel"):
            await _safe_reply(msg, chat, context.bot, "⚠️ Target GC/Channel access nahi hua. Check karo bots wahan added hain.")
            return
        target_chat_id = resolved.id
        target_chat_title = resolved.title or str(resolved.id)
        target_chat_type = str(getattr(resolved, "type", "")).lower()
        target_is_forum = bool(getattr(resolved, "is_forum", False))
    elif target_chat_type in ("group", "supergroup", "channel"):
        target_chat_id = chat.id
    else:
        await _safe_reply(
            msg,
            chat,
            context.bot,
            "⚠️ <code>#promotebots</code> ko Group/Supergroup ke andar bhejo (ya DM se: <code>#promotebots -1001234567890</code>).",
        )
        return

    fleet: List[Any] = []
    seen_bids: set = set()
    for b in list(all_bot_instances):
        bid = getattr(b, "id", None)
        if bid is not None and bid not in seen_bids:
            seen_bids.add(bid)
            fleet.append(b)
    if getattr(context.bot, "id", None) not in seen_bids:
        fleet.append(context.bot)

    if len(fleet) <= 1:
        await _safe_reply(
            msg,
            chat,
            context.bot,
            "⚠️ Script me abhi sirf <b>1 hi bot</b> online hai! Pehle <code>#addbot</code> ya config me aur bots link karo.",
        )
        return

    status_msg = None
    vip_header = (
        "╔═══════════════════════════╗\n"
        "   👑 ⟪ 𝐀ʟᴘʜᴀ ⟫ 👑\n"
        "╚═══════════════════════════╝\n\n"
    )
    loading_card = (
        f"{vip_header}"
        "⚡ <b>𝐏ʀᴏᴍᴏᴛɪɴɢ 𝐁ᴏᴛꜱ 𝐓ᴏ 𝐀ᴅᴍɪɴ...</b> 👑\n"
        "━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"🎯 <b>𝐓ᴀʀɢᴇᴛ 𝐆ᴄ:</b> <code>{_html_mod.escape(target_chat_title)}</code>\n"
        f"🤖 <b>𝐋ɪɴᴋᴇᴅ 𝐅ʟᴇᴇᴛ:</b> <code>{len(fleet)} 𝐁ᴏᴛꜱ</code>\n"
        "🔍 <b>𝐒ᴛᴀᴛᴜꜱ:</b> <code>𝐒ᴄᴀɴɴɪɴɢ &amp; 𝐌ɪʀʀᴏʀɪɴɢ 𝐀ᴅᴍɪɴ 𝐑ɪɢʜᴛꜱ...</code>"
    )
    try:
        status_msg = await asyncio.wait_for(
            msg.reply_text(loading_card, parse_mode="HTML"),
            timeout=5.0,
        )
    except Exception:
        try:
            status_msg = await asyncio.wait_for(
                context.bot.send_message(chat_id=chat.id, text=loading_card, parse_mode="HTML"),
                timeout=5.0,
            )
        except Exception:
            status_msg = None

    async def _publish_vip_card(card_text: str, preferred_bot: Any) -> None:
        if status_msg is not None:
            try:
                await asyncio.wait_for(
                    status_msg.edit_text(card_text, parse_mode="HTML"),
                    timeout=6.0,
                )
                return
            except Exception:
                pass
        await _safe_reply(msg, chat, preferred_bot, card_text)

    async def _probe_self(b: Any) -> Tuple[Any, Optional[Any], str]:
        bid = getattr(b, "id", None)
        uname = f"@{getattr(b, 'username', None) or bid}"
        if bid is None:
            return b, None, uname
        try:
            m = await asyncio.wait_for(b.get_chat_member(target_chat_id, bid), timeout=5.0)
            return b, m, uname
        except Exception:
            return b, None, uname

    probe_results = await asyncio.gather(*(_probe_self(b) for b in fleet), return_exceptions=True)

    bot_info: Dict[int, Tuple[Any, Optional[Any], str]] = {}
    promoter_candidates: List[Tuple[int, Any, Any, str]] = []
    admins_without_promote: List[str] = []

    for item in probe_results:
        if isinstance(item, Exception):
            continue
        b, m, uname = item
        bid = getattr(b, "id", None)
        if bid is None:
            continue
        bot_info[bid] = (b, m, uname)
        if m is None:
            continue
        status = str(getattr(m, "status", "")).lower()
        if status in ("administrator", "creator", "member", "restricted"):
            register_bot_in_chat(target_chat_id, b)
        if status == "administrator":
            if bool(getattr(m, "can_promote_members", False)):
                rights_score = sum(1 for k in _ADMIN_RIGHT_LABELS if bool(getattr(m, k, False)))
                promoter_candidates.append((rights_score, b, m, uname))
            else:
                admins_without_promote.append(uname)
        elif status == "creator":
            promoter_candidates.append((99, b, m, uname))

    if not promoter_candidates:
        adm_note = (
            f"\n🤖 <b>𝐀ᴅᴍɪɴ 𝐁ᴏᴛꜱ (𝐍ᴏ 𝐀ᴅᴅ 𝐀ᴅᴍɪɴ 𝐑ɪɢʜᴛ):</b> <code>{_html_mod.escape(', '.join(admins_without_promote))}</code>"
            if admins_without_promote
            else "\n🤖 <b>𝐒ᴛᴀᴛᴜꜱ:</b> <code>𝐈ꜱ 𝐆ᴄ 𝐌ᴇ 𝐊ᴏɪ 𝐁ᴏᴛ 𝐀ᴅᴍɪɴ 𝐍ᴀʜɪ 𝐇ᴀɪ</code>"
        )
        fail_card = (
            f"{vip_header}"
            "⚠️ <b>𝐏ʀᴏᴍᴏᴛᴇ 𝐅ᴀɪʟᴇᴅ — 𝐏ʀᴏᴍᴏᴛᴇʀ 𝐁ᴏᴛ 𝐍ᴀʜɪ 𝐌ɪʟᴀ!</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━━"
            f"{adm_note}\n"
            "━━━━━━━━━━━━━━━━━━━━━━━\n"
            "📌 <b>𝐓ᴇʟᴇɢʀᴀᴍ 𝐑ᴜʟᴇ:</b> Kam se kam <b>1 linked bot</b> ko GC me <b>Admin + Add New Admins</b> right do, "
            "phir <code>#promotebots</code> chalao — wo khud sabko exact same rights de dega!"
        )
        await _publish_vip_card(fail_card, context.bot)
        return

    promoter_candidates.sort(key=lambda x: x[0], reverse=True)
    _, promoter_bot, promoter_member, promoter_uname = promoter_candidates[0]
    promoter_id = getattr(promoter_bot, "id", None)

    try:
        full_chat = await asyncio.wait_for(promoter_bot.get_chat(target_chat_id), timeout=4.0)
        target_chat_title = getattr(full_chat, "title", None) or target_chat_title
        target_chat_type = str(getattr(full_chat, "type", target_chat_type)).lower()
        target_is_forum = bool(getattr(full_chat, "is_forum", target_is_forum))
    except Exception:
        pass

    async def _check_via_promoter(bid: int) -> Tuple[int, Optional[Any]]:
        try:
            m = await asyncio.wait_for(promoter_bot.get_chat_member(target_chat_id, bid), timeout=5.0)
            return bid, m
        except Exception:
            return bid, None

    missing_probes = [bid for bid, (_, m, _) in bot_info.items() if m is None and bid != promoter_id]
    if missing_probes:
        rechecks = await asyncio.gather(*(_check_via_promoter(bid) for bid in missing_probes), return_exceptions=True)
        for rc in rechecks:
            if isinstance(rc, Exception):
                continue
            bid, m = rc
            if m is not None and bid in bot_info:
                b_obj, _, uname = bot_info[bid]
                bot_info[bid] = (b_obj, m, uname)
                if str(getattr(m, "status", "")).lower() in ("administrator", "creator", "member", "restricted"):
                    register_bot_in_chat(target_chat_id, b_obj)

    sig_params = set(inspect.signature(promoter_bot.promote_chat_member).parameters.keys())
    is_creator = str(getattr(promoter_member, "status", "")).lower() == "creator"

    candidate_keys: List[str] = list(_CORE_ADMIN_RIGHT_KEYS)
    if target_is_forum:
        candidate_keys.append("can_manage_topics")
    if target_chat_type == "channel":
        candidate_keys.extend(["can_post_messages", "can_edit_messages"])
    candidate_keys.extend(["can_post_stories", "can_edit_stories", "can_delete_stories"])

    mirrored_rights: Dict[str, bool] = {}
    for k in candidate_keys:
        if k not in sig_params:
            continue
        if is_creator:
            mirrored_rights[k] = k in _CORE_ADMIN_RIGHT_KEYS
        else:
            mirrored_rights[k] = bool(getattr(promoter_member, k, False))

    core_mirrored_rights: Dict[str, bool] = {
        k: mirrored_rights[k]
        for k in _CORE_ADMIN_RIGHT_KEYS
        if k in mirrored_rights
    }

    if not any(mirrored_rights.values()):
        for k in ("can_change_info", "can_delete_messages", "can_invite_users", "can_restrict_members", "can_pin_messages", "can_manage_video_chats"):
            if k in sig_params:
                mirrored_rights[k] = True
                core_mirrored_rights[k] = True

    extra_flags: Dict[str, Any] = {}
    if "is_anonymous" in sig_params:
        extra_flags["is_anonymous"] = False

    active_right_labels = [_ADMIN_RIGHT_LABELS[k] for k, v in mirrored_rights.items() if v and k in _ADMIN_RIGHT_LABELS]

    promoted_list: List[str] = []
    already_same_list: List[str] = []
    already_locked_list: List[str] = []
    not_in_gc_list: List[str] = []
    failed_list: List[str] = []

    targets_to_promote: List[Tuple[int, Any, Optional[Any], str]] = []
    for bid, (b_obj, m, uname) in bot_info.items():
        if bid == promoter_id:
            continue
        if m is None:
            not_in_gc_list.append(uname)
            continue
        status = str(getattr(m, "status", "")).lower()
        if status in ("left", "kicked"):
            not_in_gc_list.append(uname)
            continue
        if status == "creator":
            already_same_list.append(uname)
            continue
        if status == "administrator":
            same_all = all(bool(getattr(m, k, False)) == v for k, v in core_mirrored_rights.items())
            if same_all:
                already_same_list.append(uname)
                continue
        targets_to_promote.append((bid, b_obj, m, uname))

    async def _promote_one(idx: int, bid: int, b_obj: Any, m: Optional[Any], uname: str) -> None:
        if idx > 0:
            await asyncio.sleep(min(0.6, idx * 0.06))
        status_before = str(getattr(m, "status", "")).lower() if m is not None else ""

        async def _try_call(rights_payload: Dict[str, bool]) -> None:
            await asyncio.wait_for(
                promoter_bot.promote_chat_member(
                    chat_id=target_chat_id,
                    user_id=bid,
                    **extra_flags,
                    **rights_payload,
                ),
                timeout=8.0,
            )

        for attempt in range(2):
            try:
                await _try_call(mirrored_rights)
                register_bot_in_chat(target_chat_id, b_obj)
                promoted_list.append(uname)
                return
            except RetryAfter as e:
                if attempt == 0:
                    await asyncio.sleep(min(8.0, float(e.retry_after) + 0.25))
                    continue
                failed_list.append(f"{uname} (FloodWait)")
                return
            except BadRequest as e:
                err_l = str(e).lower()
                if status_before == "administrator" and any(
                    tok in err_l for tok in ("can't edit", "cannot edit", "right_forbidden", "chat_admin_required", "not enough rights")
                ):
                    already_locked_list.append(uname)
                    return
                try:
                    await _try_call(core_mirrored_rights)
                    register_bot_in_chat(target_chat_id, b_obj)
                    promoted_list.append(uname)
                    return
                except BadRequest as e2:
                    true_only = {k: True for k, v in core_mirrored_rights.items() if v}
                    try:
                        await _try_call(true_only)
                        register_bot_in_chat(target_chat_id, b_obj)
                        promoted_list.append(uname)
                        return
                    except Exception as e3:
                        err3_l = str(e3).lower()
                        if status_before == "administrator":
                            already_locked_list.append(uname)
                        elif "not a member" in err3_l or "user_not_participant" in err3_l:
                            not_in_gc_list.append(uname)
                        else:
                            failed_list.append(f"{uname} ({str(e2)[:35]})")
                        return
                except Exception as e2:
                    failed_list.append(f"{uname} ({str(e2)[:35]})")
                    return
            except Exception as e:
                failed_list.append(f"{uname} ({str(e)[:35]})")
                return

    if targets_to_promote:
        await asyncio.gather(
            *(_promote_one(i, bid, b_obj, m, uname) for i, (bid, b_obj, m, uname) in enumerate(targets_to_promote)),
            return_exceptions=True,
        )

    rights_summary = ", ".join(active_right_labels) if active_right_labels else "Standard Admin"
    lines = [
        f"{vip_header}👑 <b>𝐁ᴏᴛꜱ 𝐏ʀᴏᴍᴏᴛᴇᴅ 𝐓ᴏ 𝐀ᴅᴍɪɴ!</b> ⚡",
        "━━━━━━━━━━━━━━━━━━━━━━━",
        f"🎯 <b>𝐓ᴀʀɢᴇᴛ 𝐆ᴄ:</b> <code>{_html_mod.escape(target_chat_title)}</code>",
        f"🤖 <b>𝐏ʀᴏᴍᴏᴛᴇʀ 𝐁ᴏᴛ:</b> <code>{_html_mod.escape(promoter_uname)}</code>",
        f"🛡️ <b>𝐌ɪʀʀᴏʀᴇᴅ 𝐑ɪɢʜᴛꜱ:</b> <code>{_html_mod.escape(rights_summary)}</code>",
        "━━━━━━━━━━━━━━━━━━━━━━━",
        f"✅ <b>𝐏ʀᴏᴍᴏᴛᴇᴅ ({len(promoted_list)}):</b> <code>{_html_mod.escape(', '.join(promoted_list) if promoted_list else 'None')}</code>",
    ]
    if already_same_list:
        lines.append(f"⚡ <b>𝐀ʟʀᴇᴀᴅʏ 𝐒ᴀᴍᴇ 𝐀ᴅᴍɪɴ ({len(already_same_list)}):</b> <code>{_html_mod.escape(', '.join(already_same_list))}</code>")
    if already_locked_list:
        lines.append(f"🔒 <b>𝐎ᴛʜᴇʀ 𝐀ᴅᴍɪɴ 𝐋ᴏᴄᴋᴇᴅ ({len(already_locked_list)}):</b> <code>{_html_mod.escape(', '.join(already_locked_list))}</code>")
    if not_in_gc_list:
        lines.append(f"⚠️ <b>𝐆ᴄ 𝐌ᴇ 𝐀ᴅᴅ 𝐍ᴀʜɪ ({len(not_in_gc_list)}):</b> <code>{_html_mod.escape(', '.join(not_in_gc_list))}</code>")
    if failed_list:
        lines.append(f"❌ <b>𝐅ᴀɪʟᴇᴅ ({len(failed_list)}):</b> <code>{_html_mod.escape(', '.join(failed_list))}</code>")
    lines.append("━━━━━━━━━━━━━━━━━━━━━━━")
    lines.append("⚡ <b>𝐏ᴏᴡᴇʀᴇᴅ 𝐁ʏ 𝐀ʟᴘʜᴀ</b> ⚡")

    reply_bot = promoter_bot if target_chat_id == chat.id else context.bot
    await _publish_vip_card("\n".join(lines), reply_bot)

async def _dispatch_userbot_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE, cmd: str, arg: str) -> bool:
    msg = update.effective_message
    chat = update.effective_chat
    if not msg or not chat:
        return False
    chat_id = chat.id
    bot = context.bot
    replied = msg.reply_to_message

    if cmd == "all" and arg:
        sub_parts = arg.strip().split(None, 1)
        sub_cmd = sub_parts[0].lstrip("#/").lower()
        sub_arg = sub_parts[1] if len(sub_parts) > 1 else ""
        return await _dispatch_userbot_cmd(update, context, sub_cmd, sub_arg)

    if cmd == "leavegc":
        target_cid = int(arg.strip()) if arg.strip().lstrip("-").isdigit() else chat_id
        bots = await _detect_bots_in_gc(target_cid, bot)
        left = 0
        for b in bots:
            try:
                await b.leave_chat(target_cid)
                left += 1
            except Exception:
                pass
        if target_cid != chat_id:
            await msg.reply_text(f"👋 <code>{left}</code> bot(s) left chat <code>{target_cid}</code>.", parse_mode="HTML")
        return True

    if cmd == "comboreply":
        uid, uname = _ub_resolve_target_uid(update, arg)
        if not uid:
            await _safe_reply(msg, chat, bot, "⚠️ Reply karke <code>#comboreply</code> bhejo ya user ID do.")
            return True
        if uid > 0 and is_admin(uid):
            await _safe_reply(msg, chat, bot, "🛡️ Owner / Sudo par raid nahi laga sakte!")
            return True
        _ub_comboreply_users.add(uid)
        thread_id = getattr(msg, "message_thread_id", None)
        await _safe_reply(
            msg,
            chat,
            bot,
            f"⚡ <b>COMBO REPLY ON</b> → <code>{_html_mod.escape(uname)}</code> (<code>{uid}</code>)\n"
            f"🛑 Band karne ke liye: <code>#stopcomboreply</code>",
        )
        if replied:
            asyncio.create_task(_ub_fire_comboreply_wave(chat_id, replied.message_id, bot, thread_id))
        return True

    if cmd in ("stopcomboreply", "scomboreply"):
        uid, _ = _ub_resolve_target_uid(update, arg)
        if uid:
            _ub_comboreply_users.discard(uid)
            await _safe_reply(msg, chat, bot, f"🛑 Combo Reply Raid stopped for <code>{uid}</code>.")
        else:
            _ub_comboreply_users.clear()
            await _safe_reply(msg, chat, bot, "🛑 All Combo Reply Raids cleared.")
        return True

    if cmd == "spray":
        thread_id = getattr(msg, "message_thread_id", None)
        spray_count = 0
        spray_texts: List[str] = []
        copy_from_chat_id: Optional[int] = None
        copy_msg_id: Optional[int] = None
        reply_to_id: Optional[int] = replied.message_id if replied else None

        raw_arg = arg.strip()
        if raw_arg:
            sp = raw_arg.split(None, 1)
            if sp[0].isdigit():
                spray_count = max(1, min(int(sp[0]), 5000))
                rem_txt = sp[1].strip() if len(sp) > 1 else ""
                if rem_txt:
                    spray_texts = [rem_txt]
            else:
                spray_texts = [raw_arg]

        if not spray_texts and replied:
            r_txt = (getattr(replied, "text", None) or getattr(replied, "caption", None) or "").strip()
            has_r_media = bool(
                replied.photo or replied.video or replied.animation or replied.document
                or replied.sticker or replied.audio or replied.voice or replied.video_note
            )
            if has_r_media:
                copy_from_chat_id = chat_id
                copy_msg_id = replied.message_id
                if r_txt:
                    spray_texts = [r_txt]
            elif r_txt:
                spray_texts = [r_txt]

        if not spray_texts and not copy_msg_id:
            spray_texts = [_ub_dark(line) for line in (_UB_REPLY_LINES + _UB_GOD_LINES + _UB_FLAG_LINES)]

        bots_in_chat = await _detect_bots_in_gc(chat_id, bot)
        b_cnt = len(bots_in_chat) if bots_in_chat else 1
        mode_lbl = f"{spray_count} Messages" if spray_count > 0 else "Non-Stop (Unlimited)"

        async def _spray_runner(stop_event: asyncio.Event):
            await _ub_spray_loop(
                chat_id=chat_id,
                fallback_bot=bot,
                stop_event=stop_event,
                texts=spray_texts,
                count=spray_count,
                reply_to_id=reply_to_id if (replied and not copy_msg_id and raw_arg) else None,
                copy_from_chat_id=copy_from_chat_id,
                copy_msg_id=copy_msg_id,
                message_thread_id=thread_id,
            )

        await task_controller.start_task(chat_id, "spray_loop", _spray_runner)
        await _safe_reply(
            msg,
            chat,
            bot,
            f"🔫 <b>𝐌𝐔𝐋𝐓𝐈-𝐁𝐎𝐓 𝐒𝐏𝐑𝐀𝐘 𝐒𝐓𝐀𝐑𝐓𝐄𝐃!</b> ⚡\n"
            f"━━━━━━━━━━━━━━━━━━━━━━━\n"
            f"🤖 <b>Bots Active:</b> <code>{b_cnt} Bot(s)</code>\n"
            f"📦 <b>Mode:</b> <code>{mode_lbl}</code>\n"
            f"⚡ <b>Speed:</b> <code>0-Flood Adaptive Multi-Bot (Non-Stop)</code>\n"
            f"🛑 Band karne ke liye: <code>#stopspray</code>",
        )
        return True

    if cmd == "ban":
        uid, uname = _ub_resolve_target_uid(update, arg)
        if not uid:
            await msg.reply_text("⚠️ Reply karke <code>#ban</code> bhejo ya ID do.", parse_mode="HTML")
            return True
        if is_admin(uid):
            await msg.reply_text("🛡️ Owner / Sudo ko ban nahi kar sakte!")
            return True
        try:
            await bot.ban_chat_member(chat_id, uid)
            await msg.reply_text(f"🔨 Banned <code>{_html_mod.escape(uname)}</code> (<code>{uid}</code>).", parse_mode="HTML")
        except Exception as e:
            await msg.reply_text(f"❌ Ban failed: {e}")
        return True

    if cmd == "unban":
        uid, uname = _ub_resolve_target_uid(update, arg)
        if not uid:
            await msg.reply_text("⚠️ Reply karke <code>#unban</code> bhejo ya ID do.", parse_mode="HTML")
            return True
        try:
            await bot.unban_chat_member(chat_id, uid, only_if_banned=True)
            await msg.reply_text(f"✅ Unbanned <code>{_html_mod.escape(uname)}</code>.", parse_mode="HTML")
        except Exception as e:
            await msg.reply_text(f"❌ Unban failed: {e}")
        return True

    if cmd == "mute":
        uid, uname = _ub_resolve_target_uid(update, arg)
        if not uid:
            await msg.reply_text("⚠️ Reply karke <code>#mute</code> bhejo.", parse_mode="HTML")
            return True
        if is_admin(uid):
            await msg.reply_text("🛡️ Owner / Sudo protected hain!")
            return True
        _ub_muted_users.setdefault(chat_id, set()).add(uid)
        try:
            await bot.restrict_chat_member(chat_id, uid, permissions=ChatPermissions(can_send_messages=False))
        except Exception:
            pass
        await msg.reply_text(f"🔇 Muted <code>{_html_mod.escape(uname)}</code>.", parse_mode="HTML")
        return True

    if cmd == "unmute":
        uid, uname = _ub_resolve_target_uid(update, arg)
        if not uid:
            await msg.reply_text("⚠️ Reply karke <code>#unmute</code> bhejo.", parse_mode="HTML")
            return True
        _ub_muted_users.get(chat_id, set()).discard(uid)
        try:
            await bot.restrict_chat_member(
                chat_id, uid,
                permissions=ChatPermissions(can_send_messages=True, can_send_other_messages=True, can_add_web_page_previews=True),
            )
        except Exception:
            pass
        await msg.reply_text(f"🔊 Unmuted <code>{_html_mod.escape(uname)}</code>.", parse_mode="HTML")
        return True

    if cmd == "promote":
        uid, uname = _ub_resolve_target_uid(update, arg)
        if not uid:
            await msg.reply_text("⚠️ Reply karke <code>#promote</code> bhejo.", parse_mode="HTML")
            return True
        try:
            await bot.promote_chat_member(
                chat_id, uid,
                can_change_info=True, can_delete_messages=True, can_invite_users=True,
                can_restrict_members=True, can_pin_messages=True, can_manage_video_chats=True,
            )
            await msg.reply_text(f"👑 Promoted <code>{_html_mod.escape(uname)}</code> to Admin!", parse_mode="HTML")
        except Exception as e:
            await msg.reply_text(f"❌ Promote failed: {e}")
        return True

    if cmd in ("promotebots", "promoteall", "pb"):
        await _handle_promote_bots(update, context, arg)
        return True

    if cmd == "demote":
        uid, uname = _ub_resolve_target_uid(update, arg)
        if not uid:
            await msg.reply_text("⚠️ Reply karke <code>#demote</code> bhejo.", parse_mode="HTML")
            return True
        try:
            await bot.promote_chat_member(
                chat_id, uid,
                can_change_info=False, can_delete_messages=False, can_invite_users=False,
                can_restrict_members=False, can_pin_messages=False, can_manage_video_chats=False,
            )
            await msg.reply_text(f"⬇️ Demoted <code>{_html_mod.escape(uname)}</code>.", parse_mode="HTML")
        except Exception as e:
            await msg.reply_text(f"❌ Demote failed: {e}")
        return True

    if cmd == "lock":
        _ub_group_locks.add(chat_id)
        try:
            await bot.set_chat_permissions(chat_id, ChatPermissions(can_send_messages=False))
        except Exception:
            pass
        await msg.reply_text("🔒 Group LOCKED (sirf Admins/Sudo bol sakte hain).")
        return True

    if cmd == "unlock":
        _ub_group_locks.discard(chat_id)
        try:
            await bot.set_chat_permissions(
                chat_id,
                ChatPermissions(can_send_messages=True, can_send_other_messages=True, can_add_web_page_previews=True),
            )
        except Exception:
            pass
        await msg.reply_text("🔓 Group UNLOCKED!")
        return True

    if cmd == "groupinfo":
        try:
            full = await bot.get_chat(chat_id)
            mc = await bot.get_chat_member_count(chat_id)
            await msg.reply_text(
                f"🏛️ <b>Group / Chat Info</b>\n"
                f"• Title: <code>{_html_mod.escape(full.title or 'Private')}</code>\n"
                f"• ID: <code>{full.id}</code>\n"
                f"• Type: <code>{full.type}</code>\n"
                f"• Username: <code>@{full.username}</code>\n"
                f"• Members: <code>{mc}</code>",
                parse_mode="HTML",
            )
        except Exception as e:
            await msg.reply_text(f"❌ Error: {e}")
        return True

    if cmd == "invitelink":
        try:
            link = await bot.export_chat_invite_link(chat_id)
            await msg.reply_text(f"🔗 Invite Link:\n<code>{link}</code>", parse_mode="HTML")
        except Exception as e:
            await msg.reply_text(f"❌ Invite link error (Bot ko admin right chahiye): {e}")
        return True

    if cmd in ("gclist", "chats"):
        all_cids = sorted(cid for cid in known_chats if cid < 0)
        if not all_cids:
            await _safe_reply(msg, chat, bot, "ℹ️ Abhi koi GC ya Broadcast Channel (BDC) register nahi hai.")
            return True

        async def _probe(cid: int) -> Tuple[int, str, str, str]:
            info = await _resolve_chat_any_bot(cid, bot)
            if info is not None:
                title = _html_mod.escape(info.title or str(cid))
                ctype = getattr(info, "type", "group")
                uname = f" (@{_html_mod.escape(info.username)})" if getattr(info, "username", None) else ""
                return cid, title, ctype, uname
            return cid, str(cid), "unknown", ""

        resolved_list = await asyncio.gather(*(_probe(c) for c in all_cids), return_exceptions=True)
        gcs: List[str] = []
        bdcs: List[str] = []
        for item in resolved_list:
            if isinstance(item, Exception):
                continue
            cid, title, ctype, uname = item
            line = f"┃ ➢ <b>{title}</b>{uname}\n┃    🆔 <code>{cid}</code>"
            if ctype == "channel":
                bdcs.append(line)
            else:
                gcs.append(line)

        blocks: List[str] = [
            "╔═══════════════════════════╗\n"
            "  📡 ⟪ 𝐂𝐎𝐍𝐍𝐄𝐂𝐓𝐄𝐃 𝐂𝐇𝐀𝐓𝐒 𝐋𝐈𝐒𝐓 ⟫ 📡\n"
            "╚═══════════════════════════╝\n"
            f"🏛️ GCs: <b>{len(gcs)}</b>  |  📢 BDCs: <b>{len(bdcs)}</b>\n"
        ]
        if gcs:
            blocks.append("┏━❖〔 🏛️ 𝐆ʀᴏᴜᴘꜱ (𝐆𝐂) 〕━✦\n" + "\n".join(gcs) + "\n┗━━━━━━━━━━━━━━━━━━━━━━✦\n")
        if bdcs:
            blocks.append("┏━❖〔 📢 𝐁ʀᴏᴀᴅᴄᴀꜱᴛ 𝐂ʜᴀɴɴᴇʟꜱ (𝐁𝐃𝐂) 〕━✦\n" + "\n".join(bdcs) + "\n┗━━━━━━━━━━━━━━━━━━━━━━✦\n")

        full_txt = "\n".join(blocks)
        for i in range(0, len(full_txt), 3800):
            await _safe_reply(msg, chat, bot, full_txt[i:i + 3800])
        return True

    if cmd in ("bc", "broadcast"):
        target_cids = sorted(cid for cid in known_chats if cid < 0)
        if not target_cids:
            await _safe_reply(msg, chat, bot, "⚠️ Koi connected GC ya Channel nahi mila broadcast ke liye.")
            return True
        if not replied and not arg.strip():
            await _safe_reply(
                msg,
                chat,
                bot,
                "⚠️ Usage:\n• Kisi bhi post/photo/message par reply karke <code>#bc</code> bhejo\n• Ya seedha text bhejo: <code>#bc Hello Everyone!</code>",
            )
            return True

        status_msg = None
        try:
            status_msg = await msg.reply_text(
                f"📢 <b>Broadcasting</b> to <code>{len(target_cids)}</code> GCs &amp; Channels...",
                parse_mode="HTML",
            )
        except Exception:
            pass

        sent_ok = 0
        failed = 0
        for cid in target_cids:
            delivered = False
            pool = _lite_get_bot_pool(cid, bot)
            for b in pool:
                try:
                    if replied:
                        try:
                            await asyncio.wait_for(
                                b.copy_message(chat_id=cid, from_chat_id=chat_id, message_id=replied.message_id),
                                timeout=10.0,
                            )
                        except Exception:
                            await asyncio.wait_for(
                                b.forward_message(chat_id=cid, from_chat_id=chat_id, message_id=replied.message_id),
                                timeout=10.0,
                            )
                    else:
                        await asyncio.wait_for(
                            b.send_message(chat_id=cid, text=arg.strip()),
                            timeout=10.0,
                        )
                    delivered = True
                    break
                except RetryAfter as fw:
                    await asyncio.sleep(min(float(fw.retry_after) + 0.5, 5.0))
                except Exception:
                    continue
            if delivered:
                sent_ok += 1
            else:
                failed += 1
            await asyncio.sleep(0.08)

        report = (
            "╔═══════════════════════════╗\n"
            "  📢 ⟪ 𝐁𝐑𝐎𝐀𝐃𝐂𝐀𝐒𝐓 𝐂𝐎𝐌𝐏𝐋𝐄𝐓𝐄 ⟫ 📢\n"
            "╚═══════════════════════════╝\n\n"
            "┏━❖〔 📊 𝐑𝐄𝐏𝐎𝐑𝐓 〕━✦\n"
            f"┃ ✅ 𝐒ᴇɴᴛ   ➢ <code>{sent_ok}</code>\n"
            f"┃ ❌ 𝐅ᴀɪʟᴇᴅ ➢ <code>{failed}</code>\n"
            f"┃ 📡 𝐓ᴏᴛᴀʟ  ➢ <code>{len(target_cids)}</code>\n"
            "┗━━━━━━━━━━━━━━━━━━━━━━✦"
        )
        if status_msg:
            try:
                await status_msg.edit_text(report, parse_mode="HTML")
                return True
            except Exception:
                pass
        await _safe_reply(msg, chat, bot, report)
        return True

    return False

_NC_CMD_MAP = {
    "#nc": "nc_master",
    "/nc": "nc_master",
    "#floodlessnc": "nc_floodless",
    "/floodlessnc": "nc_floodless",
    "#fnc": "nc_floodless",
    "/fnc": "nc_floodless",
}

_STOP_CMD_MAP = {
    "#stopfwd": ("fwd_loop", "Auto Forward (#fwd)"),
    "/stopfwd": ("fwd_loop", "Auto Forward (#fwd)"),
    "#fwdstop": ("fwd_loop", "Auto Forward (#fwd)"),
    "#stopforward": ("fwd_loop", "Auto Forward (#fwd)"),
    "#stopmaster": ("__NC_ALL__", "Name Changer (#nc / #floodlessnc)"),
    "/stopmaster": ("__NC_ALL__", "Name Changer (#nc / #floodlessnc)"),
    "#stopnc": ("__NC_ALL__", "Name Changer (#nc / #floodlessnc)"),
    "/stopnc": ("__NC_ALL__", "Name Changer (#nc / #floodlessnc)"),
    "#stopfloodlessnc": ("nc_floodless", "Floodless NC (#floodlessnc)"),
    "/stopfloodlessnc": ("nc_floodless", "Floodless NC (#floodlessnc)"),
    "#sfloodlessnc": ("nc_floodless", "Floodless NC (#floodlessnc)"),
    "/sfloodlessnc": ("nc_floodless", "Floodless NC (#floodlessnc)"),
    "#stopfnc": ("nc_floodless", "Floodless NC (#floodlessnc)"),
    "/stopfnc": ("nc_floodless", "Floodless NC (#floodlessnc)"),
    "#stopspray": ("spray_loop", "Multi-Bot Spray (#spray)"),
    "/stopspray": ("spray_loop", "Multi-Bot Spray (#spray)"),
    "#sspray": ("spray_loop", "Multi-Bot Spray (#spray)"),
    "/sspray": ("spray_loop", "Multi-Bot Spray (#spray)"),
    "#stopgc": ("gc_pfp", "GC/Channel PFP Changer"),
    "/stopgc": ("gc_pfp", "GC/Channel PFP Changer"),
}

async def unified_command_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg_obj = update.effective_message
    chat = update.effective_chat
    if not msg_obj or not chat:
        return

    raw = (msg_obj.text or msg_obj.caption or "").strip()
    if not raw:
        return

    chat_id = chat.id
    if chat.type in ("group", "supergroup", "channel") and chat_id not in known_chats:
        known_chats.add(chat_id)
        save_groups()

    if raw.startswith("@"):
        parts_m = raw.split(None, 1)
        if len(parts_m) == 2 and parts_m[1].startswith(("#", "/")):
            raw = parts_m[1].strip()

    if not (raw.startswith("#") or raw.startswith("/")):
        return

    first_token = raw.split()[0].lower()
    if "@" in first_token and (first_token.startswith("/") or first_token.startswith("#")):
        first_token = first_token.split("@", 1)[0]

    is_channel_post = bool(update.channel_post or update.edited_channel_post or chat.type == "channel")
    user = msg_obj.from_user
    actor_uid = user.id if user else None
    is_owner_or_sudo = True if is_channel_post else (actor_uid is not None and is_admin(actor_uid))
    is_auth = True if is_channel_post else (actor_uid is not None and is_bot_authorized(actor_uid, context.bot))

    if first_token in ("/mentalsxdevils", "#mentalsxdevils"):
        await msg_obj.reply_text(_MENU_TEXT)
        return

    if first_token in ("/start", "#start", "/help", "#help", "/menu", "#menu"):
        await msg_obj.reply_text(
            "⚡ Menu kholne ke liye yeh command dalo:\n"
            "/MentalsxDevils"
        )
        return

    if first_token in ("#addbot", "/addbot"):
        if not is_owner_or_sudo:
            return
        await _handle_addbot(update, context, raw)
        return
    if first_token in ("#delbot", "/delbot", "#removebot", "/removebot"):
        if not is_owner_or_sudo:
            return
        await _handle_delbot(update, context, raw)
        return
    if first_token in ("#bots", "/bots", "#mybot", "/mybot"):
        if not is_owner_or_sudo:
            return
        await _handle_bots_list(update, context)
        return

    if not is_auth:
        return

    actor_tok = _current_actor_id.set(actor_uid)
    try:
        if first_token in ("#fwd", "/fwd", "#forward", "/forward"):
            await _handle_dot_fwd(update, context, raw)
            return
        if first_token in ("#stopfwd", "/stopfwd", "#stopforward", "/stopforward", "#fwdstop"):
            _pending_fwd_channel.pop((chat_id, user.id if user else 0), None)
            _pending_fwd_channel.pop((chat_id, 0), None)
            await _stop_lite_task(update, context, "fwd_loop", "Auto Forward (#fwd)", raw)
            return

        if first_token in _NC_CMD_MAP:
            await _start_lite_nc(update, context, _NC_CMD_MAP[first_token], raw)
            return

        if first_token in ("#setgc", "/setgc"):
            await _handle_setgc(update, context, raw)
            return
        if first_token in ("#gc", "/gc"):
            await _handle_gc_pfp_loop(update, context, raw)
            return

        if first_token in ("#stopall", "/stopall", "#stop", "/stop"):
            _ub_stop_all_raids()
            await _stop_lite_task(update, context, "__ALL__", "All Tasks & Raids", raw)
            return
        if first_token in _STOP_CMD_MAP:
            t_key, t_label = _STOP_CMD_MAP[first_token]
            await _stop_lite_task(update, context, t_key, t_label, raw)
            return

        if first_token in ("#ping", "/ping"):
            await _handle_ping(update, context)
            return
        if first_token in ("#sudo", "/sudo"):
            if not is_owner_or_sudo:
                await _safe_reply(msg_obj, chat, context.bot, "🛡️ Sirf Owner / Sudo yeh command chala sakte hain.")
                return
            await _handle_sudo(update, context, raw)
            return

        bare_cmd = first_token.lstrip("#/")
        if bare_cmd in ("bc", "broadcast", "gclist", "chats", "promotebots", "promoteall", "pb") and not is_owner_or_sudo:
            await _safe_reply(msg_obj, chat, context.bot, "🛡️ Sirf Owner / Sudo yeh command chala sakte hain.")
            return
        arg_parts = raw.split(None, 1)
        arg_str = arg_parts[1].strip() if len(arg_parts) > 1 else ""
        await _dispatch_userbot_cmd(update, context, bare_cmd, arg_str)
    finally:
        _current_actor_id.reset(actor_tok)

_gc_join_leave_seen: Dict[Tuple[int, int, str], float] = {}

async def _send_vip_card_with_pfp(chat_id: int, target_user_id: int, card: str, bot: Any) -> None:
    try:
        photos = await asyncio.wait_for(bot.get_user_profile_photos(target_user_id, limit=1), timeout=4.0)
        if photos and getattr(photos, "photos", None) and photos.photos[0]:
            file_id = photos.photos[0][-1].file_id
            await asyncio.wait_for(
                bot.send_photo(
                    chat_id=chat_id,
                    photo=file_id,
                    caption=card,
                    parse_mode="HTML",
                ),
                timeout=8.0,
            )
            return
    except Exception:
        pass

    try:
        await asyncio.wait_for(
            bot.send_message(
                chat_id=chat_id,
                text=card,
                parse_mode="HTML",
                disable_web_page_preview=True,
            ),
            timeout=8.0,
        )
    except Exception:
        pass

def _vip_alert_dedup(chat_id: int, user_id: int, event_type: str) -> bool:
    now = time.monotonic()
    dedup_key = (chat_id, user_id, event_type)
    if dedup_key in _gc_join_leave_seen and (now - _gc_join_leave_seen[dedup_key]) < 15.0:
        return True
    _gc_join_leave_seen[dedup_key] = now
    if len(_gc_join_leave_seen) > 2000:
        for k, ts in list(_gc_join_leave_seen.items()):
            if now - ts > 30.0:
                _gc_join_leave_seen.pop(k, None)
    return False

async def _send_vip_member_alert(chat: Any, target_user: Any, event_type: str, bot: Any) -> None:
    if not chat or not target_user or not bot:
        return
    if chat.type not in ("group", "supergroup"):
        return
    if getattr(target_user, "is_bot", False):
        return
    if _vip_alert_dedup(chat.id, target_user.id, event_type):
        return

    full_name = _html_mod.escape(target_user.full_name or "VIP User")
    mention = f'<a href="tg://user?id={target_user.id}">{full_name}</a>'
    uname = f"@{_html_mod.escape(target_user.username)}" if getattr(target_user, "username", None) else "𝐍ᴏ 𝐔ꜱᴇʀɴᴀᴍᴇ"
    gc_title = _html_mod.escape(chat.title or "Group")

    mc_line = ""
    try:
        mc = await asyncio.wait_for(bot.get_chat_member_count(chat.id), timeout=3.0)
        mc_line = f"┃ 👥 𝐌ᴇᴍʙᴇʀꜱ  ➢ <code>{mc}</code>\n"
    except Exception:
        pass

    if event_type == "join":
        card = (
            "╔═══════════════════════════╗\n"
            "  👑 ⟪ 𝐕𝐈𝐏 𝐖𝐄𝐋𝐂𝐎𝐌𝐄 𝐀𝐋𝐄𝐑𝐓 ⟫ 👑\n"
            "╚═══════════════════════════╝\n\n"
            "┏━❖〔 ✨ 𝐍𝐄𝐖 𝐌𝐄𝐌𝐁𝐄𝐑 𝐉𝐎𝐈𝐍𝐄𝐃 〕━✦\n"
            f"┃ 👤 𝐍ᴀᴍᴇ     ➢ {mention}\n"
            f"┃ 🆔 𝐔ꜱᴇʀɴᴀᴍᴇ ➢ <code>{uname}</code>\n"
            f"┃ 🔢 𝐔ꜱᴇʀ 𝐈𝐃  ➢ <code>{target_user.id}</code>\n"
            f"┃ 🏛️ 𝐆ʀᴏᴜᴘ    ➢ <b>{gc_title}</b>\n"
            f"{mc_line}"
            "┃ 🟢 𝐒ᴛᴀᴛᴜꜱ   ➢ <b>𝐉𝐎𝐈𝐍𝐄𝐃 𝐓𝐇𝐄 𝐆𝐂 🔥</b>\n"
            "┗━━━━━━━━━━━━━━━━━━━━━━✦\n\n"
            "╔═══════════════════════════╗\n"
            "   ⚡ 𝐀ʟᴘʜᴀ • 𝐕𝐈𝐏 ⚡\n"
            "╚═══════════════════════════╝"
        )
    else:
        card = (
            "╔═══════════════════════════╗\n"
            "   💀 ⟪ 𝐕𝐈𝐏 𝐋𝐄𝐀𝐕𝐄 𝐀𝐋𝐄𝐑𝐓 ⟫ 💀\n"
            "╚═══════════════════════════╝\n\n"
            "┏━❖〔 🚪 𝐌𝐄𝐌𝐁𝐄𝐑 𝐋𝐄𝐅𝐓 𝐆𝐂 〕━✦\n"
            f"┃ 👤 𝐍ᴀᴍᴇ     ➢ {mention}\n"
            f"┃ 🆔 𝐔ꜱᴇʀɴᴀᴍᴇ ➢ <code>{uname}</code>\n"
            f"┃ 🔢 𝐔ꜱᴇʀ 𝐈𝐃  ➢ <code>{target_user.id}</code>\n"
            f"┃ 🏛️ 𝐆ʀᴏᴜᴘ    ➢ <b>{gc_title}</b>\n"
            f"{mc_line}"
            "┃ 🔴 𝐒ᴛᴀᴛᴜꜱ   ➢ <b>𝐋𝐄𝐅𝐓 𝐓𝐇𝐄 𝐆𝐂 💨</b>\n"
            "┗━━━━━━━━━━━━━━━━━━━━━━✦\n\n"
            "╔═══════════════════════════╗\n"
            "   ⚡ 𝐀ʟᴘʜᴀ • 𝐕𝐈𝐏 ⚡\n"
            "╚═══════════════════════════╝"
        )

    await _send_vip_card_with_pfp(chat.id, target_user.id, card, bot)

async def _send_vip_admin_alert(chat: Any, target_user: Any, actor: Any, event_type: str, bot: Any) -> None:
    if not chat or not target_user or not bot:
        return
    if chat.type not in ("group", "supergroup"):
        return
    if getattr(target_user, "is_bot", False):
        return
    if _vip_alert_dedup(chat.id, target_user.id, event_type):
        return

    full_name = _html_mod.escape(target_user.full_name or "VIP User")
    mention = f'<a href="tg://user?id={target_user.id}">{full_name}</a>'
    uname = f"@{_html_mod.escape(target_user.username)}" if getattr(target_user, "username", None) else "𝐍ᴏ 𝐔ꜱᴇʀɴᴀᴍᴇ"
    gc_title = _html_mod.escape(chat.title or "Group")

    if actor:
        actor_name = _html_mod.escape(actor.full_name or "Admin")
        actor_mention = f'<a href="tg://user?id={actor.id}">{actor_name}</a>'
        actor_uname = f" (@{_html_mod.escape(actor.username)})" if getattr(actor, "username", None) else ""
        by_line = f"┃ ⚡ 𝐁ʏ       ➢ {actor_mention}{actor_uname}\n"
    else:
        by_line = ""

    if event_type == "promote":
        card = (
            "╔═══════════════════════════╗\n"
            "  🛡️ ⟪ 𝐕𝐈𝐏 𝐀𝐃𝐌𝐈𝐍 𝐏𝐑𝐎𝐌𝐎𝐓𝐄 ⟫ 🛡️\n"
            "╚═══════════════════════════╝\n\n"
            "┏━❖〔 👑 𝐍𝐄𝐖 𝐀𝐃𝐌𝐈𝐍 𝐏𝐑𝐎𝐌𝐎𝐓𝐄𝐃 〕━✦\n"
            f"┃ 👤 𝐍ᴀᴍᴇ     ➢ {mention}\n"
            f"┃ 🆔 𝐔ꜱᴇʀɴᴀᴍᴇ ➢ <code>{uname}</code>\n"
            f"┃ 🔢 𝐔ꜱᴇʀ 𝐈𝐃  ➢ <code>{target_user.id}</code>\n"
            f"{by_line}"
            f"┃ 🏛️ 𝐆ʀᴏᴜᴘ    ➢ <b>{gc_title}</b>\n"
            "┃ 🟢 𝐒ᴛᴀᴛᴜꜱ   ➢ <b>𝐏𝐑𝐎𝐌𝐎𝐓𝐄𝐃 𝐓𝐎 𝐀𝐃𝐌𝐈𝐍 👑</b>\n"
            "┗━━━━━━━━━━━━━━━━━━━━━━✦\n\n"
            "╔═══════════════════════════╗\n"
            "   ⚡ 𝐀ʟᴘʜᴀ • 𝐕𝐈𝐏 ⚡\n"
            "╚═══════════════════════════╝"
        )
    else:
        card = (
            "╔═══════════════════════════╗\n"
            "  ⚠️ ⟪ 𝐕𝐈𝐏 𝐀𝐃𝐌𝐈𝐍 𝐃𝐄𝐌𝐎𝐓𝐄 ⟫ ⚠️\n"
            "╚═══════════════════════════╝\n\n"
            "┏━❖〔 ⬇️ 𝐀𝐃𝐌𝐈𝐍 𝐃𝐄𝐌𝐎𝐓𝐄𝐃 〕━✦\n"
            f"┃ 👤 𝐍ᴀᴍᴇ     ➢ {mention}\n"
            f"┃ 🆔 𝐔ꜱᴇʀɴᴀᴍᴇ ➢ <code>{uname}</code>\n"
            f"┃ 🔢 𝐔ꜱᴇʀ 𝐈𝐃  ➢ <code>{target_user.id}</code>\n"
            f"{by_line}"
            f"┃ 🏛️ 𝐆ʀᴏᴜᴘ    ➢ <b>{gc_title}</b>\n"
            "┃ 🔴 𝐒ᴛᴀᴛᴜꜱ   ➢ <b>𝐑𝐄𝐌𝐎𝐕𝐄𝐃 𝐅𝐑𝐎𝐌 𝐀𝐃𝐌𝐈𝐍 ⬇️</b>\n"
            "┗━━━━━━━━━━━━━━━━━━━━━━✦\n\n"
            "╔═══════════════════════════╗\n"
            "   ⚡ 𝐀ʟᴘʜᴀ • 𝐕𝐈𝐏 ⚡\n"
            "╚═══════════════════════════╝"
        )

    await _send_vip_card_with_pfp(chat.id, target_user.id, card, bot)

async def _gc_join_leave_msg_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    chat = update.effective_chat
    if not msg or not chat or chat.type not in ("group", "supergroup"):
        return
    if msg.new_chat_members:
        for u in msg.new_chat_members:
            await _send_vip_member_alert(chat, u, "join", context.bot)
    if msg.left_chat_member:
        await _send_vip_member_alert(chat, msg.left_chat_member, "leave", context.bot)

async def _gc_member_alert_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    cm = update.chat_member
    if not cm or not cm.chat or cm.chat.type not in ("group", "supergroup"):
        return
    old_st = getattr(cm.old_chat_member, "status", "") if cm.old_chat_member else ""
    new_st = getattr(cm.new_chat_member, "status", "") if cm.new_chat_member else ""
    target_user = getattr(cm.new_chat_member, "user", None) if cm.new_chat_member else None
    if not target_user:
        return
    active_states = ("member", "administrator", "creator", "restricted")
    inactive_states = ("left", "kicked")
    if old_st in inactive_states and new_st in active_states:
        await _send_vip_member_alert(cm.chat, target_user, "join", context.bot)
    elif old_st in active_states and new_st in inactive_states:
        await _send_vip_member_alert(cm.chat, target_user, "leave", context.bot)
    elif old_st not in ("administrator", "creator") and new_st == "administrator":
        await _send_vip_admin_alert(cm.chat, target_user, cm.from_user, "promote", context.bot)
    elif old_st == "administrator" and new_st in ("member", "restricted"):
        await _send_vip_admin_alert(cm.chat, target_user, cm.from_user, "demote", context.bot)

async def chat_member_updated_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    c_update = update.my_chat_member or update.chat_member
    if not c_update or not c_update.chat:
        return
    chat = c_update.chat
    status = c_update.new_chat_member.status if c_update.new_chat_member else ""
    if chat.type in ("group", "supergroup", "channel"):
        if status in ("administrator", "member", "creator"):
            if chat.id not in known_chats:
                known_chats.add(chat.id)
                save_groups()
            if context.bot:
                register_bot_in_chat(chat.id, context.bot)
        elif status in ("left", "kicked"):
            known_chats.discard(chat.id)
            save_groups()

def _register_handlers(app: Application) -> None:
    app.add_handler(MessageHandler(filters.ChatType.CHANNEL, _cache_channel_post), group=1)
    app.add_handler(MessageHandler(filters.ALL, _pending_fwd_reply_handler), group=2)
    app.add_handler(MessageHandler(filters.ALL, _ub_auto_watch_handler), group=3)
    app.add_handler(
        MessageHandler(
            filters.StatusUpdate.NEW_CHAT_MEMBERS | filters.StatusUpdate.LEFT_CHAT_MEMBER,
            _gc_join_leave_msg_handler,
        ),
        group=4,
    )
    app.add_handler(MessageHandler(filters.TEXT | filters.CAPTION, _dedup(unified_command_handler)))
    app.add_handler(ChatMemberHandler(chat_member_updated_handler, ChatMemberHandler.MY_CHAT_MEMBER))
    app.add_handler(ChatMemberHandler(_gc_member_alert_handler, ChatMemberHandler.CHAT_MEMBER))

def _start_optional_keepalive() -> None:
    if not (os.environ.get("RENDER") or os.environ.get("PORT")):
        return
    try:
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        port = int(os.environ.get("PORT", "8080"))

        class _HealthHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.end_headers()
                self.wfile.write("𝐀ʟᴘʜᴀ V2.3 PRO ONLINE".encode("utf-8"))

            def do_HEAD(self):
                self.send_response(200)
                self.end_headers()

            def log_message(self, format, *args):
                return

        srv = ThreadingHTTPServer(("0.0.0.0", port), _HealthHandler)
        print(f"🌐 Keep-Alive HTTP server listening on 0.0.0.0:{port}")
        srv.serve_forever()
    except Exception as exc:
        print(f"⚠️ Keep-Alive server skipped: {exc}")

async def _spawn_single_bot(
    token: str,
    is_hosted: bool = False,
    host_uid: int = 0,
    host_name: str = "",
    persist: bool = True,
) -> Tuple[bool, str, Optional[Any]]:
    clean_tok = token.strip()
    if not _BOT_TOKEN_RE.match(clean_tok):
        return False, "Invalid Bot Token format! @BotFather se sahi token copy karo.", None

    if clean_tok in _running_tokens.values():
        return False, "Yeh Bot Token pehle se live chal raha hai!", None

    req_cfg = HTTPXRequest(
        connection_pool_size=128,
        read_timeout=20,
        write_timeout=20,
        connect_timeout=10,
        pool_timeout=10,
    )
    app = None
    try:
        app = Application.builder().token(clean_tok).request(req_cfg).concurrent_updates(True).build()
        _register_handlers(app)
        await app.initialize()
        me = await asyncio.wait_for(app.bot.get_me(), timeout=12.0)

        if me.id in _running_tokens:
            try:
                await app.shutdown()
            except Exception:
                pass
            return False, f"@{me.username} pehle se hosted aur online hai!", None

        await app.start()
        if app.updater:
            await app.updater.start_polling(drop_pending_updates=True, allowed_updates=Update.ALL_TYPES)

        all_apps.append(app)
        all_bot_instances.append(app.bot)
        _running_tokens[me.id] = clean_tok

        if is_hosted:
            _hosted_bot_apps[me.id] = app
            _hosted_bots_store[str(me.id)] = {
                "token": clean_tok,
                "username": me.username or str(me.id),
                "host_uid": int(host_uid),
                "host_name": host_name or str(host_uid),
                "added_at": int(time.time()),
            }
            if persist:
                save_hosted_bots()
        else:
            _main_bot_ids.add(me.id)

        try:
            await app.bot.set_my_commands([
                ("mentalsxdevils", "Open 𝐀ʟᴘʜᴀ Command Menu"),
                ("addbot", "Host 1 Bot Live (DM Only)"),
                ("delbot", "Remove Hosted Bot"),
                ("bots", "View Hosted Bot Status"),
                ("nc", "Start 124-Style Full-Width Big Name Changer"),
                ("fwd", "Start forward"),
                ("stopfwd", "Stop forward"),
                ("spray", "Start multi-bot spray"),
                ("stopspray", "Stop multi-bot spray"),
                ("stopall", "Stop all active tasks & raids"),
            ])
        except Exception:
            pass

        return True, me.username or str(me.id), me
    except Exception as exc:
        if app is not None:
            try:
                if app.updater and app.updater.running:
                    await app.updater.stop()
            except Exception:
                pass
            try:
                await app.stop()
            except Exception:
                pass
            try:
                await app.shutdown()
            except Exception:
                pass
        return False, f"Bot start fail hua: {exc}", None

async def _stop_and_remove_hosted_bot(bot_id: int) -> Tuple[bool, str]:
    if bot_id in _main_bot_ids:
        return False, "Main config bot ko #delbot se nahi hata sakte."

    meta = _hosted_bots_store.pop(str(bot_id), None)
    app = _hosted_bot_apps.pop(bot_id, None)
    _running_tokens.pop(bot_id, None)

    if app is not None:
        try:
            if app.updater and app.updater.running:
                await app.updater.stop()
        except Exception:
            pass
        try:
            await app.stop()
        except Exception:
            pass
        try:
            await app.shutdown()
        except Exception:
            pass
        try:
            all_apps.remove(app)
        except ValueError:
            pass
        try:
            all_bot_instances.remove(app.bot)
        except ValueError:
            pass

    for cid_set in chat_bots.values():
        cid_set.discard(bot_id)

    save_hosted_bots()
    uname = (meta or {}).get("username") or str(bot_id)
    return True, f"@{uname}"

async def _handle_addbot(update: Update, context: ContextTypes.DEFAULT_TYPE, raw_msg: str) -> None:
    msg_obj = update.effective_message
    chat = update.effective_chat
    user = update.effective_user
    if not msg_obj or not chat or not user:
        return
    if not is_admin(user.id):
        return

    if chat.type != "private":
        try:
            await msg_obj.delete()
        except Exception:
            pass
        await _safe_reply(
            msg_obj,
            chat,
            context.bot,
            "🔒 <b>Security Alert!</b>\n"
            "Bot token kabhi public GC me mat bhejo!\n"
            "Direct Bot ke <b>Private DM</b> me jao aur wahan bhejo:\n"
            "<code>#addbot YOUR_BOT_TOKEN</code>",
        )
        return

    parts = raw_msg.split()
    if len(parts) < 2:
        await msg_obj.reply_text(
            "🤖 <b>Live Bot Hosting (#addbot — Owner &amp; Sudo Only)</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━━\n"
            "🔹 <b>Host Bot:</b> <code>#addbot 123456789:AAExampleToken...</code>\n"
            "🔹 <b>Host for User:</b> <code>#addbot TOKEN USER_ID</code>\n"
            "🔹 <b>Remove Bot:</b> <code>#delbot</code>\n"
            "🔹 <b>View All Bots:</b> <code>#bots</code>\n\n"
            "💡 <i>@BotFather se token lo, Group Privacy Disable karo, aur yahan DM me bhej do — turant LIVE host ho jayega!</i>",
            parse_mode="HTML",
        )
        return

    token = parts[1].strip()
    target_uid = user.id
    target_name = user.full_name or user.username or str(user.id)

    if len(parts) >= 3 and parts[2].isdigit():
        target_uid = int(parts[2])
        target_name = str(target_uid)

    async with _get_bot_host_lock():
        status_msg = await msg_obj.reply_text("⏳ <b>Bot verify aur LIVE host ho raha hai...</b>", parse_mode="HTML")
        ok, info, me = await _spawn_single_bot(
            token=token,
            is_hosted=True,
            host_uid=target_uid,
            host_name=target_name,
            persist=True,
        )

    if not ok or me is None:
        await status_msg.edit_text(f"❌ <b>Host Failed!</b>\n<code>{_html_mod.escape(info)}</code>", parse_mode="HTML")
        return

    priv_ok = getattr(me, "can_read_all_group_messages", False)
    priv_txt = "Privacy OFF ✅ (Ready for GC)" if priv_ok else "Privacy ON ⚠️ (@BotFather me /setprivacy -> Disable karo)"
    uname_esc = _html_mod.escape(me.username or str(me.id))
    owner_mention = f'<a href="tg://user?id={target_uid}">{_html_mod.escape(target_name)}</a>'

    card = (
        "╔═══════════════════════════╗\n"
        "  🤖 ⟪ 𝐋𝐈𝐕𝐄 𝐁𝐎𝐓 𝐇𝐎𝐒𝐓𝐄𝐃! ⟫ 🤖\n"
        "╚═══════════════════════════╝\n\n"
        "┏━❖〔 ⚡ 𝐁𝐎𝐓 𝐃𝐄𝐓𝐀𝐈𝐋𝐒 〕━✦\n"
        f"┃ 🤖 𝐁ᴏᴛ      ➢ @{uname_esc}\n"
        f"┃ 🆔 𝐁ᴏᴛ 𝐈𝐃   ➢ <code>{me.id}</code>\n"
        f"┃ 👤 𝐇ᴏꜱᴛ 𝐁ʏ  ➢ {owner_mention}\n"
        f"┃ 📡 𝐒ᴛᴀᴛᴜꜱ   ➢ <b>𝐎𝐍𝐋𝐈𝐍𝐄 𝟐𝟒/𝟕 🟢</b>\n"
        f"┃ 🛡️ 𝐏ʀɪᴠᴀᴄʏ  ➢ <code>{priv_txt}</code>\n"
        "┗━━━━━━━━━━━━━━━━━━━━━━✦\n\n"
        "💡 <i>Apne bot ko GC me add karo aur <code>/MentalsxDevils</code> bhejo!</i>\n"
        "🗑️ <i>Band/Remove karne ke liye: <code>#delbot</code></i>"
    )
    await status_msg.edit_text(card, parse_mode="HTML")

async def _handle_delbot(update: Update, context: ContextTypes.DEFAULT_TYPE, raw_msg: str) -> None:
    msg_obj = update.effective_message
    chat = update.effective_chat
    user = update.effective_user
    if not msg_obj or not chat or not user or not is_admin(user.id):
        return

    parts = raw_msg.split()
    arg = parts[1].strip() if len(parts) > 1 else ""

    async with _get_bot_host_lock():
        if not _hosted_bots_store:
            await _safe_reply(msg_obj, chat, context.bot, "ℹ️ Koi bhi live hosted bot active nahi hai.")
            return

        if not arg:
            lines = ["🗑️ <b>Remove Hosted Bot (Owner):</b>"]
            for bid_s, meta in _hosted_bots_store.items():
                u = _html_mod.escape(str(meta.get("username", bid_s)))
                lines.append(f"• @{u} — <code>#delbot {bid_s}</code>")
            lines.append("\nSab hatane ke liye: <code>#delbot all</code>")
            await _safe_reply(msg_obj, chat, context.bot, "\n".join(lines))
            return

        if arg.lower() == "all":
            removed = 0
            for bid_s in list(_hosted_bots_store.keys()):
                ok, _ = await _stop_and_remove_hosted_bot(int(bid_s))
                if ok:
                    removed += 1
            await _safe_reply(msg_obj, chat, context.bot, f"🗑️ <code>{removed}</code> hosted bot(s) stop & remove kar diye gaye!")
            return

        target_bid: Optional[int] = None
        clean_arg = arg.lstrip("@").lower()
        if clean_arg.isdigit() and clean_arg in _hosted_bots_store:
            target_bid = int(clean_arg)
        else:
            for bid_s, meta in _hosted_bots_store.items():
                if str(meta.get("username", "")).lower() == clean_arg:
                    target_bid = int(bid_s)
                    break

        if target_bid is None:
            await _safe_reply(msg_obj, chat, context.bot, f"❌ Hosted bot <code>{_html_mod.escape(arg)}</code> nahi mila. <code>#bots</code> check karo.")
            return

        ok, label = await _stop_and_remove_hosted_bot(target_bid)
        if ok:
            await _safe_reply(msg_obj, chat, context.bot, f"🗑️ <b>Hosted Bot Removed:</b> <code>{_html_mod.escape(label)}</code>")
        else:
            await _safe_reply(msg_obj, chat, context.bot, f"❌ {_html_mod.escape(label)}")

async def _handle_bots_list(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    msg_obj = update.effective_message
    chat = update.effective_chat
    user = update.effective_user
    if not msg_obj or not chat or not user or not is_admin(user.id):
        return

    main_lines: List[str] = []
    for b in all_bot_instances:
        bid = getattr(b, "id", 0)
        if bid in _main_bot_ids:
            uname = _html_mod.escape(getattr(b, "username", None) or str(bid))
            main_lines.append(f"┃ 👑 @{uname} (<code>{bid}</code>)")

    hosted_lines: List[str] = []
    for bid_s, meta in _hosted_bots_store.items():
        uname = _html_mod.escape(str(meta.get("username", bid_s)))
        h_uid = meta.get("host_uid", 0)
        st = "🟢" if int(bid_s) in _hosted_bot_apps else "🔴"
        hosted_lines.append(f"┃ {st} @{uname} (<code>{bid_s}</code>) • By <code>{h_uid}</code>")

    card = (
        "╔═══════════════════════════╗\n"
        "  🤖 ⟪ 𝐀ʟᴘʜᴀ 𝐅ʟᴇᴇᴛ ⟫ 🤖\n"
        "╚═══════════════════════════╝\n\n"
        f"┏━❖〔 👑 𝐌𝐀𝐈𝐍 𝐁𝐎𝐓𝐒 ({len(main_lines)}) 〕━✦\n"
        + ("\n".join(main_lines) if main_lines else "┃ (None)")
        + "\n┗━━━━━━━━━━━━━━━━━━━━━━✦\n\n"
        f"┏━❖〔 🌐 𝐋𝐈𝐕𝐄 𝐇𝐎𝐒𝐓𝐄𝐃 𝐁𝐎𝐓𝐒 ({len(hosted_lines)}) 〕━✦\n"
        + ("\n".join(hosted_lines) if hosted_lines else "┃ (Abhi koi live hosted bot nahi hai)")
        + "\n┗━━━━━━━━━━━━━━━━━━━━━━✦\n\n"
        f"⚡ <b>Total Online:</b> <code>{len(all_bot_instances)} Bot(s)</code>"
    )
    await _safe_reply(msg_obj, chat, context.bot, card)

# main
async def run_bots() -> None:
    global all_bot_instances, all_apps
    tokens = get_bot_tokens()
    saved_hosted = [
        (bid_s, meta)
        for bid_s, meta in list(_hosted_bots_store.items())
        if isinstance(meta, dict) and str(meta.get("token", "")).strip()
    ]
    if not tokens and not saved_hosted:
        print("❌ Koi Bot Token nahi mila! Script ke top par DEFAULT_BOT_TOKENS me token daalein ya BOT_TOKENS env var set karein.")
        sys.exit(1)

    print(f"🚀 Starting 𝐀ʟᴘʜᴀ v2.3 PRO ({len(tokens)} main + {len(saved_hosted)} hosted bot(s))...")

    for idx, token in enumerate(tokens, 1):
        ok, info, me = await _spawn_single_bot(token=token, is_hosted=False)
        if ok and me is not None:
            priv_note = "Privacy: OFF ✅" if getattr(me, "can_read_all_group_messages", False) else "Privacy: ON ⚠️ (Disable in BotFather + Re-add to GC)"
            print(f"✅ [Main {idx}/{len(tokens)}] @{me.username} Online ({priv_note})")
        else:
            print(f"❌ [Main {idx}/{len(tokens)}] Failed token {token[:12]}...: {info}")

    for idx, (bid_s, meta) in enumerate(saved_hosted, 1):
        tok = str(meta.get("token", "")).strip()
        h_uid = int(meta.get("host_uid", 0) or 0)
        h_name = str(meta.get("host_name", "") or h_uid)
        ok, info, me = await _spawn_single_bot(
            token=tok,
            is_hosted=True,
            host_uid=h_uid,
            host_name=h_name,
            persist=False,
        )
        if ok and me is not None:
            print(f"🌐 [Hosted {idx}/{len(saved_hosted)}] @{me.username} Online (Host: {h_uid})")
        else:
            print(f"⚠️ [Hosted {idx}/{len(saved_hosted)}] Skipped {bid_s}: {info}")

    if not all_bot_instances:
        print("❌ Koi bhi bot online nahi ho paya. Apne bot token(s) check karein.")
        sys.exit(1)

    print(f"⚡ 𝐀ʟᴘʜᴀ v2.3 PRO Ready — {len(all_bot_instances)} bot(s) online! (Owner ID: {OWNER_ID})")
    try:
        await asyncio.Event().wait()
    finally:
        for app in list(all_apps):
            try:
                if app.updater and app.updater.running:
                    await app.updater.stop()
            except Exception:
                pass
            try:
                await app.stop()
                await app.shutdown()
            except Exception:
                pass

if __name__ == "__main__":
    if os.environ.get("RENDER") or os.environ.get("PORT"):
        threading.Thread(target=_start_optional_keepalive, daemon=True).start()
    try:
        asyncio.run(run_bots())
    except KeyboardInterrupt:
        print("\n🛑 𝐀ʟᴘʜᴀ v2.3 PRO stopped.")
