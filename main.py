import requests
import io
import time
import random
import signal
import sys
import threading
import json
import string
import re
from datetime import datetime
import pytz

try:
    import websocket
except ImportError:
    websocket = None


def get_vn_time():
    tz = pytz.timezone("Asia/Ho_Chi_Minh")
    now = datetime.now(tz)
    return now


def replace_placeholders(text):
    if not text:
        return text
    now = get_vn_time()
    text = text.replace("{date}", now.strftime("%d/%m/20%y"))
    text = text.replace("{time}", now.strftime("%H:%M:%S"))
    return text


def check_token(token):
    headers = {"Authorization": token, "Content-Type": "application/json"}
    response = requests.get("https://discord.com/api/v9/users/@me", headers=headers)
    if response.status_code == 200:
        data = response.json()
        username = data.get("username")
        discriminator = data.get("discriminator")
        user_id = data.get("id")
        if discriminator and discriminator != "0":
            return f"{username}#{discriminator}", user_id
        return username, user_id
    return None, None


def get_current_custom_status(token):
    headers = {"Authorization": token, "Content-Type": "application/json"}
    response = requests.get("https://discord.com/api/v9/users/@me/settings", headers=headers)
    if response.status_code == 200:
        return response.json().get("custom_status", None)
    return None


def change_custom_status(token, text):
    headers = {"Authorization": token, "Content-Type": "application/json"}
    payload = {"custom_status": {"text": text}}
    try:
        r = requests.patch(
            "https://discord.com/api/v9/users/@me/settings",
            headers=headers,
            json=payload,
            timeout=10
        )
        if r.status_code == 429:
            retry = r.json().get("retry_after", 1)
            time.sleep(retry)
            requests.patch(
                "https://discord.com/api/v9/users/@me/settings",
                headers=headers,
                json=payload,
                timeout=10
            )
    except requests.RequestException:
        pass


def restore_custom_status(token, original):
    headers = {"Authorization": token, "Content-Type": "application/json"}
    payload = {"custom_status": original}
    try:
        requests.patch(
            "https://discord.com/api/v9/users/@me/settings",
            headers=headers,
            json=payload,
            timeout=10
        )
    except requests.RequestException:
        pass


def delete_message(token, channel_id, message_id):
    headers = {"Authorization": token, "Content-Type": "application/json"}
    try:
        requests.delete(
            f"https://discord.com/api/v9/channels/{channel_id}/messages/{message_id}",
            headers=headers, timeout=10
        )
    except requests.RequestException:
        pass


def edit_message(token, channel_id, message_id, content):
    headers = {"Authorization": token, "Content-Type": "application/json"}
    try:
        requests.patch(
            f"https://discord.com/api/v9/channels/{channel_id}/messages/{message_id}",
            headers=headers, json={"content": content}, timeout=10
        )
    except requests.RequestException:
        pass


def send_message(token, channel_id, content):
    headers = {"Authorization": token, "Content-Type": "application/json"}
    try:
        r = requests.post(
            f"https://discord.com/api/v9/channels/{channel_id}/messages",
            headers=headers, json={"content": content}, timeout=10
        )
        if r.status_code == 200:
            return r.json().get("id")
    except requests.RequestException:
        pass
    return None


def get_channel_info(token, channel_id):
    headers = {"Authorization": token, "Content-Type": "application/json"}
    try:
        r = requests.get(
            f"https://discord.com/api/v9/channels/{channel_id}",
            headers=headers, timeout=10
        )
        if r.status_code == 200:
            return r.json()
    except requests.RequestException:
        pass
    return None


def load_config():
    config = {}
    with open("config.txt", "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if "=" in line:
                key, value = line.split("=", 1)
                config[key.strip()] = value.strip()
    return config


def save_config_token(token):
    lines = []
    try:
        with open("config.txt", "r", encoding="utf-8") as f:
            lines = f.readlines()
    except FileNotFoundError:
        pass

    found = False
    new_lines = []
    for line in lines:
        if line.strip().startswith("token="):
            new_lines.append(f"token={token}\n")
            found = True
        else:
            new_lines.append(line)
    if not found:
        new_lines.insert(0, f"token={token}\n")

    with open("config.txt", "w", encoding="utf-8") as f:
        f.writelines(new_lines)


def select_token_menu(config):
    previous_token = config.get("token", "").strip()
    has_previous = bool(previous_token)

    print("=" * 50)
    print("       Super Self Bot - Token Selection")
    print("=" * 50)
    if has_previous:
        masked = previous_token[:10] + "..." + previous_token[-10:] if len(previous_token) > 20 else previous_token[:10] + "..."
        print(f"  [1] Load previous token ({masked})")
    else:
        print("  [1] Load previous token (none saved)")
    print("  [2] Set new token")
    print("=" * 50)

    while True:
        choice = input("Select option [1/2]: ").strip()
        if choice == "1":
            if not has_previous:
                print("[!] No previous token found. Please select option 2.")
                continue
            token = previous_token
            account_name, user_id = check_token(token)
            if not account_name:
                print("[!] Previous token is invalid!")
                continue
            print(f"[+] Loaded previous token | {account_name}")
            return token, account_name, user_id
        elif choice == "2":
            token = input("Enter Discord Token: ").strip()
            if not token:
                print("[!] Token cannot be empty!")
                continue
            account_name, user_id = check_token(token)
            if not account_name:
                print("[!] Invalid Token!")
                continue
            save_config_token(token)
            print(f"[+] Token saved | {account_name}")
            return token, account_name, user_id
        else:
            print("[!] Invalid option. Please choose 1 or 2.")


def load_custom_statuses():
    try:
        with open("customstatus.txt", "r", encoding="utf-8") as f:
            lines = [line.strip() for line in f if line.strip()]
        return lines
    except FileNotFoundError:
        return []


def load_nhay():
    try:
        with open("nhay.txt", "r", encoding="utf-8") as f:
            lines = [line.strip() for line in f if line.strip()]
        return lines
    except FileNotFoundError:
        return []


def load_stream_config():
    config = {}
    try:
        with open("stream.txt", "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and "=" in line:
                    key, value = line.split("=", 1)
                    config[key.strip()] = value.strip()
    except FileNotFoundError:
        return None

    errors = []
    if not config.get("button1_label"):
        errors.append("Cannot find button1_label in stream.txt")
    if not config.get("button1_url"):
        errors.append("Cannot find button1_url in stream.txt")
    if not config.get("button2_label"):
        errors.append("Cannot find button2_label in stream.txt")
    if not config.get("button2_url"):
        errors.append("Cannot find button2_url in stream.txt")

    if errors:
        for e in errors:
            print(e)
        return None

    return config


SMALL_IMAGE_URL = "https://media.tenor.com/oJwNPShUJnwAAAAj/discord-verification-verification.gif"


def register_asset(token, app_id, url):
    try:
        headers = {"Authorization": token, "Content-Type": "application/json"}
        r = requests.post(
            f"https://discord.com/api/v9/applications/{app_id}/external-assets",
            headers=headers,
            json={"urls": [url]},
            timeout=15
        )
        if r.status_code == 200:
            data = r.json()
            if data and len(data) > 0:
                path = data[0].get("external_asset_path", "")
                if path:
                    return f"mp:{path}"
    except Exception:
        pass
    return url


def preload_assets(token, app_id, image_url):
    cache = {}
    loaded = 0

    resolved_large = register_asset(token, app_id, image_url)
    cache["large"] = resolved_large
    if resolved_large.startswith("mp:"):
        loaded += 1

    resolved_small = register_asset(token, app_id, SMALL_IMAGE_URL)
    cache["small"] = resolved_small
    if resolved_small.startswith("mp:"):
        loaded += 1

    return cache


def build_activity_from_slot(sc, slot, app_id, asset_cache, start_time):
    if slot == 1:
        line1 = replace_placeholders(sc.get("line1", "") or "")
        line2 = replace_placeholders(sc.get("line2", "") or "")
        line3 = replace_placeholders(sc.get("line3", "") or "")
        btn1_label = replace_placeholders(sc.get("button1_label", "") or "")
        btn1_url = sc.get("button1_url", "")
        btn2_label = replace_placeholders(sc.get("button2_label", "") or "")
        btn2_url = sc.get("button2_url", "")
    else:
        line1 = replace_placeholders(sc.get("line1_2", "") or sc.get("line1", "") or "")
        line2 = replace_placeholders(sc.get("line2_2", "") or sc.get("line2", "") or "")
        line3 = replace_placeholders(sc.get("line3_2", "") or sc.get("line3", "") or "")
        btn1_label = replace_placeholders(sc.get("button1_label_2", "") or sc.get("button1_label", "") or "")
        btn1_url = sc.get("button1_url_2", "") or sc.get("button1_url", "")
        btn2_label = replace_placeholders(sc.get("button2_label_2", "") or sc.get("button2_label", "") or "")
        btn2_url = sc.get("button2_url_2", "") or sc.get("button2_url", "")

    activity = {
        "type": 3,
        "name": "Alex541",
        "url": "https://www.twitch.tv/lucas_the_vampire",
        "timestamps": {"start": start_time},
        "buttons": [btn1_label, btn2_label],
        "metadata": {
            "button_urls": [btn1_url, btn2_url]
        }
    }

    if line1:
        activity["details"] = line1
    if line2:
        activity["state"] = line2

    activity["assets"] = {
        "large_image": asset_cache.get("large", ""),
        "large_text": line3 if line3 else "",
        "small_image": asset_cache.get("small", ""),
        "small_text": line3 if line3 else ""
    }

    if app_id:
        activity["application_id"] = app_id

    return activity


OWO_BOT_ID = "408785106942164992"
GEM_TIER_LETTERS = "curemlf"
GEM_EXCLUDED_LETTERS = {"l", "f"}
GEM_LOW_THRESHOLD = 0
GEM_USE_GRACE = 60
GEM_RESCAN_COOLDOWN = 1200
GEM_REPLY_TIMEOUT = 12

SELF_NAMES = set()

HUNT_GEM_RE = re.compile(r"<a?:([a-z])gem(\d+):\d+>\s*`?\[(\d+)\s*/\s*(\d+)\]`?")
INV_GEM_RE = re.compile(r"`(\d{3})`\s*<a?:([a-z])gem(\d+):\d+>\s*x?(\d+)?")


def message_text(d):

    parts = [d.get("content", "") or ""]
    for e in d.get("embeds", []) or []:
        parts.append(((e.get("author") or {}).get("name", "") or ""))
        parts.append(e.get("title", "") or "")
        parts.append(e.get("description", "") or "")
        for f in e.get("fields", []) or []:
            parts.append(f.get("name", "") or "")
            parts.append(f.get("value", "") or "")
    parts.extend(_component_texts(d.get("components", []) or []))
    return "\n".join(p for p in parts if p)


def _component_texts(components, depth=0):

    out = []
    if depth > 8:
        return out
    for c in components:
        if not isinstance(c, dict):
            continue
        if isinstance(c.get("content"), str):
            out.append(c["content"])
        out.extend(_component_texts(c.get("components", []) or [], depth + 1))
        acc = c.get("accessory")
        if isinstance(acc, dict):
            out.extend(_component_texts([acc], depth + 1))
    return out


def owner_name_of(text):

    first = text.split("\n", 1)[0]
    m = re.search(r"\|\s*(.+?)\*\*", first)
    return m.group(1).strip() if m else None


def is_hunt_reply(text):
    return bool(re.search(r"hunt is empowered|You (?:found|caught)", text))


def parse_hunt_gems(text):

    out = {}
    for m in HUNT_GEM_RE.finditer(text):
        out[m.group(2)] = (int(m.group(3)), int(m.group(4)), m.group(1))
    return out


def parse_inventory_gems(text):

    stock = {}
    for m in INV_GEM_RE.finditer(text):
        gem_id, letter, cat, cnt = m.group(1), m.group(2), m.group(3), m.group(4)
        if letter not in GEM_TIER_LETTERS or letter in GEM_EXCLUDED_LETTERS:
            continue
        count = int(cnt) if cnt else 1
        if count <= 0:
            continue
        stock.setdefault(cat, []).append((GEM_TIER_LETTERS.index(letter), gem_id, count))
    for cat in stock:
        stock[cat].sort()
    return stock


class OwoReplyBus:

    def __init__(self):
        self._lock = threading.Lock()
        self._channel = None
        self._text = None
        self._event = threading.Event()

    def expect(self, channel_id):
        with self._lock:
            self._channel = channel_id
            self._text = None
            self._event.clear()

    def feed(self, channel_id, text):
        if not re.search(r"inventory", text, re.I):
            return
        name_ok = (not SELF_NAMES) or any(n in text for n in SELF_NAMES)
        if not name_ok:
            return
        with self._lock:
            if self._channel == channel_id and self._text is None:
                self._text = text
                self._event.set()

    def wait(self, timeout, stop_event):
        end = time.time() + timeout
        while time.time() < end and not stop_event.is_set():
            if self._event.wait(0.25):
                with self._lock:
                    return self._text
        return None


class GemTracker:
    def __init__(self):
        self._lock = threading.Lock()
        self.active = {}
        self.fresh = False
        self.stock = None
        self.last_scan = 0.0
        self.grace_until = 0.0

    def reset(self):
        with self._lock:
            self.active, self.fresh, self.stock = {}, False, None
            self.last_scan, self.grace_until = 0.0, 0.0

    def on_owo_message(self, text):
        if not is_hunt_reply(text):
            return
        owner = owner_name_of(text)
        if not owner or owner not in SELF_NAMES:
            return
        gems = parse_hunt_gems(text)
        with self._lock:
            self.active = gems
            self.fresh = True

    def decide(self, now):

        with self._lock:
            if not self.fresh or now < self.grace_until:
                return ("wait",)
            if self.stock is None:
                return ("scan",)
            need, lacking = [], False
            for digit, lst in self.stock.items():
                cur = self.active.get(digit)
                if cur is None or cur[0] <= GEM_LOW_THRESHOLD:
                    if lst:
                        need.append((digit, lst[0][1]))
                    else:
                        lacking = True


            if need:
                return ("use", need)
            if lacking and now - self.last_scan >= GEM_RESCAN_COOLDOWN:
                return ("scan",)
            return ("wait",)

    def set_stock(self, stock, now):
        with self._lock:
            self.stock = stock
            self.last_scan = now

    def mark_used(self, used, now):
        with self._lock:
            for digit, gem_id in used:
                lst = self.stock.get(digit, [])
                for i, (ti, gid, cnt) in enumerate(lst):
                    if gid == gem_id:
                        if cnt <= 1:
                            lst.pop(i)
                        else:
                            lst[i] = (ti, gid, cnt - 1)
                        break
            self.fresh = False
            self.grace_until = now + GEM_USE_GRACE


OWO_BUS = OwoReplyBus()
GEM_TRACKER = GemTracker()


def gem_step(token, channel_id, stop_event):

    now = time.time()
    action = GEM_TRACKER.decide(now)
    if action[0] == "scan":
        OWO_BUS.expect(channel_id)
        send_message(token, channel_id, "owo inv")
        text = OWO_BUS.wait(GEM_REPLY_TIMEOUT, stop_event)
        if not text:
            print("[!] Gems: không nhận được phản hồi owo inv")
            GEM_TRACKER.set_stock(None, time.time())
            GEM_TRACKER.grace_until = time.time() + 120
            return True
        stock = parse_inventory_gems(text)
        if not stock:
            print("[!] Gems: owo inv không đọc được gem nào. Mẫu tin nhận được:")
            print(text[:400])
        GEM_TRACKER.set_stock(stock, time.time())
        return True
    if action[0] == "use":
        used = action[1]
        stop_event.wait(random.uniform(1.0, 3.0))
        if stop_event.is_set():
            return True
        ids = " ".join(gid for _, gid in used)
        send_message(token, channel_id, f"owo use {ids}")
        GEM_TRACKER.mark_used(used, time.time())
        return True
    return False


try:
    import numpy as np
    from PIL import Image
    HB_SOLVER_OK = True
except ImportError:
    np = None
    Image = None
    HB_SOLVER_OK = False

HB_UPGRADE_WEIGHTS = {"efficiency": 4, "duration": 2, "cost": 5,
                      "gain": 4, "exp": 3, "radar": 1}
HB_TRAIT_KEYS = ["efficiency", "duration", "cost", "gain", "exp", "radar"]


def hb_parse_dhm(text):

    total = 0
    for amount, unit in re.findall(r"(\d+)([DHM])", text):
        if unit == "M":
            total += int(amount) * 60
        elif unit == "H":
            total += int(amount) * 3600
        elif unit == "D":
            total += int(amount) * 86400
    return total


def allocate_essence(input_data, weight_obj):


    traits = {
        "efficiency": {
            "inc": 10,
            "pow": 1.748,
            "base": 25,
            "upg": 1,
            "max": 215,
            "weight": 4,
        },
        "duration": {
            "inc": 10,
            "pow": 1.7,
            "base": 0.5,
            "upg": 0.1,
            "max": 235,
            "weight": 2,
        },
        "cost": {"inc": 1000, "pow": 3.4, "base": 10, "upg": -1, "max": 5, "weight": 5},
        "gain": {"inc": 10, "pow": 1.8, "base": 0, "upg": 25, "max": 200, "weight": 4},
        "exp": {"inc": 10, "pow": 1.8, "base": 0, "upg": 35, "max": 200, "weight": 3},
        "radar": {
            "inc": 50,
            "pow": 2.5,
            "base": 0,
            "upg": 0.00000004,
            "max": 999,
            "weight": 1,
        },
    }

    for trait in traits.keys():
        weight = (weight_obj or {}).get(trait, 0)
        traits[trait]["weight"] = weight


    available_essence = input_data.get("essence", 0)


    enabled_traits = {
        t: data
        for t, data in input_data.items()
        if t in traits and data.get("enabled", False)
    }


    allocation = {t: 0 for t in enabled_traits}


    current_levels = {
        t: enabled_traits[t].get("current_level", 0) for t in enabled_traits
    }


    current_invested = {t: enabled_traits[t].get("invested", 0) for t in enabled_traits}


    remaining = available_essence

    while remaining > 0:
        best_trait = None
        best_ratio = -1
        cost_for_best = None

        for t in allocation:
            lvl = current_levels[t]
            trait_data = traits[t]

            if lvl >= trait_data["max"]:

                continue

            next_level = lvl + 1


            full_cost = int(trait_data["inc"] * (next_level ** trait_data["pow"]))
            invested = current_invested.get(t, 0)


            required = max(0, full_cost - invested)


            if required == 0:


                current_levels[t] += 1
                current_invested[t] = 0
                continue


            benefit = trait_data["weight"]
            ratio = benefit / required if required > 0 else 0

            if required <= remaining and ratio > best_ratio:
                best_ratio = ratio
                best_trait = t
                cost_for_best = required

        if best_trait is not None:

            allocation[best_trait] += cost_for_best
            remaining -= cost_for_best

            current_levels[best_trait] += 1

            current_invested[best_trait] = 0
        else:
            """Invest in best trait if upgrade is not possible"""
            best_trait = None
            best_ratio = -1

            for t in allocation:
                lvl = current_levels[t]
                trait_data = traits[t]

                if lvl >= trait_data["max"]:

                    continue

                next_level = lvl + 1

                full_cost = int(trait_data["inc"] * (next_level ** trait_data["pow"]))
                invested = current_invested.get(t, 0)
                required = max(0, full_cost - invested)

                if required <= 0:
                    continue

                benefit = trait_data["weight"]
                ratio = benefit / required if required > 0 else 0


                if ratio > best_ratio:
                    best_ratio = ratio
                    best_trait = t

            if best_trait is not None:
                allocation[best_trait] += remaining
                current_invested[best_trait] += remaining
                remaining = 0
            else:
                """Break out of loop if no trait is eligible"""
                break

    return allocation


HB_IMAGES = []
if HB_SOLVER_OK:
    import base64 as _b64
    for _group in [['a', 'b', 'd', 'e', 'g', 'k', 'm', 'p', 'q', 's', 't', 'v', 'w', 'x', 'y', 'z'], ['f', 'h', 'o'], ['c', 'n', 'r', 'u'], ['j', 'l'], ['i']]:
        for _ch in _group:
            _img = Image.open(io.BytesIO(_b64.b64decode({'a': 'iVBORw0KGgoAAAANSUhEUgAAAA0AAAANCAYAAABy6+R8AAAARElEQVQoFWN0mv3/PwOJgIlE9WDlZGliJNYmZG+QZxOyCcTaSpZNZGliQXbSvlRGnAGD7A2ybGJENgHZVnxssmwiSxMARF4PhclsgWMAAAAASUVORK5CYII=', 'b': 'iVBORw0KGgoAAAANSUhEUgAAAA0AAAASCAYAAACAa1QyAAAAO0lEQVQoFWN0mv3/PwMU7EtlZISx8dFM+CRxyQ1yTYzIAYHLD+ji9PMTC7LV+OIJ2Rv0c95wtGmQpwgAPGAN2uSjSi0AAAAASUVORK5CYII=', 'c': 'iVBORw0KGgoAAAANSUhEUgAAAA0AAAANCAYAAABy6+R8AAAALklEQVQoFWN0mv3/PwOJgIlE9WDlZGliQbZpXyojIzIfF5ssm0Y1QYOTcXCnCADdtQb2r0ES3wAAAABJRU5ErkJggg==', 'd': 'iVBORw0KGgoAAAANSUhEUgAAAA0AAAASCAYAAACAa1QyAAAAOUlEQVQoFWNkIBI4zf7/H6aUCcYghR7kmhiRPUisv+jnJxZkJ+1LZWRE5iOzkb1BP+cNR5sGeYoAAJVGDLX7Igd2AAAAAElFTkSuQmCC', 'e': 'iVBORw0KGgoAAAANSUhEUgAAAA0AAAANCAYAAABy6+R8AAAAP0lEQVQoFWN0mv3/PwOJgIlE9WDlZGliQbZpXyojIzIfmY3sDbJsYkQ2AdlkfGyybCJLE9EBgexcsmwa5AEBAB/ZDdI5nuFXAAAAAElFTkSuQmCC', 'f': 'iVBORw0KGgoAAAANSUhEUgAAAA0AAAANCAYAAABy6+R8AAAAMUlEQVQoFWN0mv3/PwOJgIlE9WDlZGliQbZpXyojIzIfF5ssmxhHAwISnmSFHv00AQDzrwgdUIeJDgAAAABJRU5ErkJggg==', 'g': 'iVBORw0KGgoAAAANSUhEUgAAAA0AAAANCAYAAABy6+R8AAAAR0lEQVQoFWN0mv3/PwOJgIlE9WDlZGliQbZpXyojIzIfF5tym2AmEwocsmwiSxNKQMCchy1AkJ1Mlk2MyCbAbCJEk2UTWZoA7Z4N1XlVX20AAAAASUVORK5CYII=', 'h': 'iVBORw0KGgoAAAANSUhEUgAAAA0AAAASCAYAAACAa1QyAAAAPUlEQVQoFWN0mv3/PwMU7EtlZISx8dFM+CRxyQ1yTYzIAYHLD+ji9PMTC7LV+OIJ2Rv0c96oTdD4oV9AAAB/TQsAYy1MLwAAAABJRU5ErkJggg==', 'i': 'iVBORw0KGgoAAAANSUhEUgAAAAkAAAANCAYAAAB7AEQGAAAAIklEQVQYGWNkQAJOs///h3H3pTIywthMMAY+elQRw2AMAgBW+wQa/q56owAAAABJRU5ErkJggg==', 'j': 'iVBORw0KGgoAAAANSUhEUgAAAA0AAAANCAYAAABy6+R8AAAAN0lEQVQoFWNkIBI4zf7/H6aUCcYghR7VBA0tsgKCBTn896UyMhIT9GTZxIhsEzG2gNSQZRNZmgAmfgnRpvfItgAAAABJRU5ErkJggg==', 'k': 'iVBORw0KGgoAAAANSUhEUgAAAAwAAAANCAYAAACdKY9CAAAAaklEQVQoFYWR0Q3AIAhES0frLp2qu3Q1zSW95rhA8EeU94BoXM9ax7feO4Kx7+ROT1RnwsiNgsKj4DBGbjtUcNuhg0vBYUC60kgTDDEJWkljLVQKeA3/RErBgBU7kPnUwWFAfvcLnmBFlzY0ejHPkHfW8AAAAABJRU5ErkJggg==', 'l': 'iVBORw0KGgoAAAANSUhEUgAAAA0AAAANCAYAAABy6+R8AAAAL0lEQVQoFWN0mv3/PwMU7EtlZISx8dFM+CRxyY1qgobMIA8IRuQUgSsy0cXp5ycAj5sG9B8JGsEAAAAASUVORK5CYII=', 'm': 'iVBORw0KGgoAAAANSUhEUgAAAA0AAAANCAYAAABy6+R8AAAAMElEQVQoFWN0mv3/PwOJgIlE9WDllGval8rICMLItmMTo9wmZBvwsUdtgoYO/QICANPkB4nFxDDlAAAAAElFTkSuQmCC', 'n': 'iVBORw0KGgoAAAANSUhEUgAAAA0AAAANCAYAAABy6+R8AAAAL0lEQVQoFWN0mv3/PwOJgIlE9WDlZGliQbZpXyojIzIfmY3sDbJsGtUEDc5BHhAAj7kG91sA1sEAAAAASUVORK5CYII=', 'o': 'iVBORw0KGgoAAAANSUhEUgAAAA0AAAANCAYAAABy6+R8AAAAN0lEQVQoFWN0mv3/PwOJgIlE9WDlZGliQbZpXyojIzIfmY3sDbJsGtUEDU5G5KBEDmJ8bPqFHgBMzAnR80GexgAAAABJRU5ErkJggg==', 'p': 'iVBORw0KGgoAAAANSUhEUgAAAA0AAAASCAYAAACAa1QyAAAAQklEQVQoFWN0mv3/PwOJgIlE9WDlZGliQbZpXyojIzIfmY3sDbJsGtUEDU5G5KBEDmJ8bPqFHtEpAtm59HMe/WwCAJ8UCwJWTpYsAAAAAElFTkSuQmCC', 'q': 'iVBORw0KGgoAAAANSUhEUgAAAA0AAAASCAYAAACAa1QyAAAATUlEQVQoFWN0mv3/PwOJgIlE9WDlZGliQbZpXyojIzIfmY3sDbJsGtUEDU5G5KBEDmJ8bPqFHtYUgOxkbKmELOcRtAkWIMg2kmUTWZoAQwMR2VhDl78AAAAASUVORK5CYII=', 'r': 'iVBORw0KGgoAAAANSUhEUgAAAA0AAAANCAYAAABy6+R8AAAALUlEQVQoFWN0mv3/PwOJgIlE9WDlZGliQbZpXyojIzIfF5ssm0Y1QYNzkAcEACCxBBxWW3qwAAAAAElFTkSuQmCC', 's': 'iVBORw0KGgoAAAANSUhEUgAAAA0AAAANCAYAAABy6+R8AAAANElEQVQoFWN0mv3/PwOJgIlE9WDlZGliQbZpXyojIzIfF5ssmxgHd0AQ5XFQgCB7YzgGBAAHzQyqIIdwIAAAAABJRU5ErkJggg==', 't': 'iVBORw0KGgoAAAANSUhEUgAAAA0AAAANCAYAAABy6+R8AAAALUlEQVQoFWN0mv3/PwOJgIlE9WDlZGlixGYTspP3pTJiqCHLplFN0KAe5AEBAKu7BvTrMd81AAAAAElFTkSuQmCC', 'u': 'iVBORw0KGgoAAAANSUhEUgAAAA0AAAANCAYAAABy6+R8AAAAMUlEQVQoFWN0mv3/PwMU7EtlZISx0WlkdUzoksTwRzVBQ2mQBwQjckwTE7EgNfTzEwDExgnPrPJ4NwAAAABJRU5ErkJggg==', 'v': 'iVBORw0KGgoAAAANSUhEUgAAAAwAAAANCAYAAACdKY9CAAAAd0lEQVQoFYWQAQ6AIAwDGfFl/sVX+Re+htSkpBssLDE09tqhpYy5397xQGdD3ygAtsdsF1CmKqCGvldds1ZCWgLWbQCkgGoW/IHTFsBkLib13DXTd38lA9mO0PINbMpOtwFQ3KLt8JcNEQCkswTUPIUnG681jSE+XwMvgvKD3yEAAAAASUVORK5CYII=', 'w': 'iVBORw0KGgoAAAANSUhEUgAAAA0AAAANCAYAAABy6+R8AAAALUlEQVQoFWN0mv3/PwMU7EtlZAQxCYkxwTSQQo9qgobWIA8IRuTYJzaC6ecnACGvDc/Z7HB/AAAAAElFTkSuQmCC', 'x': 'iVBORw0KGgoAAAANSUhEUgAAAAwAAAANCAYAAACdKY9CAAAAgklEQVQoFZWSiw2AIAxEi6PpKm6lqzgbesRnygVNJMGW3gcaG7XWmLfre8WvDacoiXsdaxTyHJc9Hs70BlDPZNUmd82EnGPQbnARoEfxihpljRzBMO0EAl0EEeH/plG6M3XFjLUbcgGiPwVO9+NGZIhgXQ8qurOf2/xoPJiVt3kCPwGLgnhJFhDySgAAAABJRU5ErkJggg==', 'y': 'iVBORw0KGgoAAAANSUhEUgAAAA0AAAASCAYAAACAa1QyAAAAPklEQVQoFWN0mv3/PwMU7EtlZISx0WlkdUzoksTwRzVBQ2mQBwQjckwTE7EgNfTzE9YEiuxkbImYfs6jn00ArlAN2LER5EoAAAAASUVORK5CYII=', 'z': 'iVBORw0KGgoAAAANSUhEUgAAAA0AAAANCAYAAABy6+R8AAAAT0lEQVQoFWN0mv3/PwOJgIlE9WDlZGliJGQTuvP3pTIy4tWETQPIEpyacGnAqQmfBqyaCGnA0ESMBhRNxGqAa0LXAJLABxhJ1QAyjKwUAQA6fySifLwVygAAAABJRU5ErkJggg=='}[_ch]))).convert("RGBA")
            HB_IMAGES.append((_img, _img.size, _ch))


def hb_solve_password(image_bytes):

    if not HB_SOLVER_OK:
        return ""
    large = np.array(Image.open(io.BytesIO(image_bytes)).convert("RGBA"))
    matches = []
    for img, (w, h), letter in HB_IMAGES:
        small = np.array(img)
        mask = small[:, :, 3] > 0
        for y in range(large.shape[0] - h + 1):
            for x in range(large.shape[1] - w + 1):
                if np.array_equal(large[y:y + h, x:x + w][mask], small[mask]):
                    if not any((m[0] - w < x < m[0] + w) and (m[1] - h < y < m[1] + h)
                               for m in matches):
                        matches.append((x, y, letter))
    matches.sort(key=lambda t: t[0])
    return "".join(c for _, _, c in matches)


class HuntbotManager:
    def __init__(self):
        self._lock = threading.Lock()
        self.cash = 0
        self.enabled_traits = list(HB_TRAIT_KEYS)
        self.next_run = 0.0
        self.stats_window_until = 0.0
        self.next_cmd = 0.0
        self.password_pending = False
        self.upgrade_busy = False
        self.upgrade_confirm = threading.Event()
        self.hb_state = {}
        self.essence = 0

    def reset(self):
        with self._lock:
            self.next_run = time.time() + random.uniform(5, 15)
            self.stats_window_until = 0.0
            self.next_cmd = 0.0
            self.password_pending = False
            self.upgrade_busy = False
            self.hb_state = {}
            self.essence = 0

    def _cmd(self, ans=None):
        s = "owo huntbot"
        if self.cash:
            s += f" {self.cash}"
        if ans:
            s += f" {ans}"
        return s

    def step(self, token, channel_id, stop_event):
        now = time.time()
        with self._lock:
            if (self.upgrade_busy or self.password_pending
                    or now < self.next_run or now < self.next_cmd):
                return False
            self.next_cmd = now + 45
            self.stats_window_until = now + 25
        send_message(token, channel_id, "owo huntbot")
        return True

    def on_owo_message(self, gateway, d, text):
        channel_id = d.get("channel_id")
        token = gateway.token
        now = time.time()

        if "You successfully upgraded" in text:
            self.upgrade_confirm.set()
            return

        if "Here is your password!" in text:
            atts = d.get("attachments") or []
            url = atts[0].get("url") if atts else None
            if not url:
                return
            with self._lock:
                self.password_pending = True
            threading.Thread(target=self._solve_and_send,
                             args=(token, channel_id, url), daemon=True).start()
            return

        if "Please include your password!" in text:
            m = re.search(r"Password will reset in (\d+)", text)
            wait = (int(m.group(1)) if m else 10) * 60
            with self._lock:
                self.password_pending = False
                self.next_run = now + wait + random.uniform(5, 60)
            print(f"[huntbot] thieu pass, retry sau {wait // 60} phut")
            return

        if "I WILL BE BACK IN" in text:
            t = hb_parse_dhm(text)
            if t > 0:
                with self._lock:
                    self.password_pending = False
                    self.next_run = now + t + random.uniform(10, 90)
            return

        if "HUNTBOT is currently hunting!" in text:
            t = hb_parse_dhm(text)
            if t > 0:
                with self._lock:
                    self.next_run = now + t + random.uniform(10, 90)
            return

        if ("HuntBot" in text and "Lvl" in text
                and now <= self.stats_window_until):
            threading.Thread(target=self._handle_stats,
                             args=(token, channel_id, text), daemon=True).start()

    def _solve_and_send(self, token, channel_id, url):
        ans = ""
        if HB_SOLVER_OK:
            try:
                r = requests.get(url, timeout=20)
                if r.ok and "image" in r.headers.get("Content-Type", ""):
                    ans = hb_solve_password(r.content)
            except requests.RequestException:
                pass
        if not ans:
            print("[huntbot] KHONG giai duoc password (thieu numpy/pillow hoac anh la). Vao gui tay!")
            with self._lock:
                self.password_pending = False
                self.next_run = time.time() + 600
            return
        time.sleep(random.uniform(1.0, 3.0))
        send_message(token, channel_id, self._cmd(ans))
        with self._lock:
            self.password_pending = False
            self.next_run = time.time() + 60

    def _handle_stats(self, token, channel_id, text):
        with self._lock:
            if self.upgrade_busy:
                return
            self.upgrade_busy = True
        try:
            self._parse_stats(text)
            self._do_upgrades(token, channel_id)
            time.sleep(random.uniform(1.5, 4))
            send_message(token, channel_id, self._cmd())
            with self._lock:
                self.next_run = time.time() + 60
        finally:
            with self._lock:
                self.upgrade_busy = False

    def _parse_stats(self, text):
        m = re.search(r"Animal Essence - `(\d{1,3}(?:,\d{3})*)`", text)
        self.essence = int(m.group(1).replace(",", "")) if m else 0
        self.hb_state = {}
        for line in text.split("\n"):
            low = line.lower()
            for trait in HB_TRAIT_KEYS:
                if trait in low:
                    m2 = re.search(r"Lvl (\d+) \[(\d+)/\d+\]", line)
                    if m2:
                        self.hb_state[trait] = (int(m2.group(1)), int(m2.group(2)))

    def _do_upgrades(self, token, channel_id):
        if not self.enabled_traits or self.essence <= 0:
            return
        input_data = {"essence": self.essence}
        for trait in HB_TRAIT_KEYS:
            if trait in self.enabled_traits and trait in self.hb_state:
                lvl, invested = self.hb_state[trait]
                input_data[trait] = {"enabled": True,
                                     "current_level": lvl, "invested": invested}
        alloc = allocate_essence(input_data, HB_UPGRADE_WEIGHTS)
        for trait, amt in alloc.items():
            if amt <= 0:
                continue
            self.upgrade_confirm.clear()
            send_message(token, channel_id, f"owo upgrade {trait} {amt}")
            if not self.upgrade_confirm.wait(240):
                print("[huntbot] khong thay xac nhan upgrade, bo qua")
                return


HUNTBOT = HuntbotManager()


CAPTCHA_WORDS = ("human", "captcha", "link", "letterword")
CAPTCHA_VERIFY_LABEL = "Verify"
CAPTCHA_SOLVE_TEXT = "I have verified that you are human"
CAPTCHA_WEBHOOK_URL = ""
CAPTCHA_AUTO_SOLVE = True
CAPTCHA_WEB_SOLVER = True
VISION_API_URL = ""
VISION_API_KEY = ""
VISION_API_MODEL = ""


class CaptchaGuard:


    def __init__(self):
        self._lock = threading.Lock()
        self._active = False
        self.reason = ""
        self.channel_id = None
        self.message_id = None
        self.letters = None
        self.detected_at = 0.0

    @property
    def active(self):
        with self._lock:
            return self._active

    def trigger(self, reason, channel_id=None, message_id=None, letters=None):

        with self._lock:
            if self._active:
                return False
            self._active = True
            self.reason = reason
            self.channel_id = channel_id
            self.message_id = message_id
            self.letters = letters
            self.detected_at = time.time()
            return True

    def clear(self):

        with self._lock:
            was_active = self._active
            self._active = False
            self.reason = ""
            self.letters = None
            return was_active


CAPTCHA = CaptchaGuard()


def clean_alnum(text):
    return re.sub(r"[^a-zA-Z0-9]", "", text or "").lower()


def find_verify_button(components):
    return find_verify_component(components) is not None


def find_verify_component(components):
    for c in iter_components(components):
        if isinstance(c, dict) and c.get("label") == CAPTCHA_VERIFY_LABEL:
            return c
    return None


def mentions_self(text, user_id):
    if f"<@{user_id}>" in text or f"<@!{user_id}>" in text:
        return True
    return any(name and name in text for name in SELF_NAMES)


def strip_self_names(text):

    for name in SELF_NAMES:
        if name:
            text = text.replace(name, " ")
    return text


def captcha_image_url(d):

    for a in d.get("attachments") or []:
        if not isinstance(a, dict) or not a.get("url"):
            continue
        ctype = (a.get("content_type") or "").lower()
        if not ctype or ctype.startswith("image/"):
            return a["url"]
        name = (a.get("filename") or "").lower()
        if name.endswith((".png", ".jpg", ".jpeg", ".gif", ".webp")):
            return a["url"]
    return None


def detect_captcha(d, user_id, is_dm):

    text = message_text(d)
    if not text:
        return None, None, None

    has_verify = find_verify_button(d.get("components") or [])
    has_warning = ("\u26a0" in text) and bool(d.get("attachments"))
    cleaned = clean_alnum(strip_self_names(text))
    has_word = any(word in cleaned for word in CAPTCHA_WORDS)

    if not (has_verify or has_warning or has_word):
        return None, None, None


    if not is_dm and not mentions_self(text, user_id):
        return None, None, None

    if has_verify:
        reason = "verify button"
    elif has_warning:
        reason = "warning attachment"
    else:
        reason = "captcha keyword"

    match = re.search(r"(\d+)(?=letterword)", cleaned)
    letters = int(match.group(1)) if match else None
    return reason, letters, captcha_image_url(d)


def _post_captcha_webhook(url, content):
    try:
        requests.post(url, json={"content": content}, timeout=10)
    except requests.RequestException:
        pass


def notify_captcha(reason, letters, user_id):
    bar = "!" * 62
    print(bar)
    print(f"[!] CAPTCHA ({reason}) on account {user_id}")
    print("[!] ALL FARMING STOPPED - nothing is being sent")
    if letters:
        print(f"[!] image captcha, {letters} letters")
    if letters and CAPTCHA_AUTO_SOLVE:
        print("[!] auto solving letter captcha, staying down until verified")
    elif CAPTCHA_WEB_SOLVER:
        print("[!] auto solving web captcha at owobot.com/captcha")
    else:
        print("[!] solve at https://owobot.com/captcha, then send $farm")
    print(bar)

    if not CAPTCHA_WEBHOOK_URL:
        return
    content = (
        f"**Captcha - <@{user_id}>**\n"
        f"trigger: `{reason}`\n"
        + (f"image: `{letters}` letters\n" if letters else "")
        + "all farming stopped"
    )
    threading.Thread(target=_post_captcha_webhook,
                     args=(CAPTCHA_WEBHOOK_URL, content), daemon=True).start()


DEFAULT_EXTRA_COMMANDS = [
    ("owo weapon",   20,    500),
    ("owo inv",      50,    1000),
    ("owo army",     10,    40),
    ("owo z",        20,    500),
    ("owo zoo",      120,   900),
    ("owo daily",    82800, 93600),
    ("owo cookie",   82800, 90000),
    ("owo vote",     21600, 43200),
    ("owo pray",     300,   900),
    ("owo quest",    1800,  5400),
    ("owo piku",     21600, 43200),
    ("owo piku hb",  600,   1200),
]

EXTRA_COMMANDS_OVERRIDE = []


def farm_loop(token, channel_id, stop_event):
    if CAPTCHA.active:
        print("[!] Captcha pending - farm will not start.")
        return

    BASE_COMMANDS = ["owo h", "owo b", "owo"]
    extra_table = {c: (dmin, dmax) for c, dmin, dmax in DEFAULT_EXTRA_COMMANDS}
    if EXTRA_COMMANDS_OVERRIDE:
        extra_table = {c: extra_table.get(c, (60, 600)) for c in EXTRA_COMMANDS_OVERRIDE}
    EXTRA_COMMANDS = list(extra_table)

    CMD_DELAYS = {
        "owo h": (5, 8),
        "owo b": (5, 8),
        "owo": (5, 10),
        "Owo": (5, 10),
        **extra_table,
    }

    LOOP_PHASE_LEN = 6
    RANDOM_PHASE_LEN = 10

    base_cooldown_until = 0.0
    extra_cooldown_until = {cmd: 0.0 for cmd in EXTRA_COMMANDS}

    phase = "loop"
    phase_left = LOOP_PHASE_LEN
    next_alt = random.choice(BASE_COMMANDS)

    SESSION_MIN, SESSION_MAX = 300, 600
    PAUSE_MIN, PAUSE_MAX = 60, 180
    session_end = time.time() + random.uniform(SESSION_MIN, SESSION_MAX)

    GEM_TRACKER.reset()
    HUNTBOT.reset()

    start_msg = f"farm start at {get_vn_time().strftime('%H:%M:%S')}"
    send_message(token, channel_id, start_msg)
    print(f"[*] Farm started (owo mode) | {start_msg}")

    while not stop_event.is_set():


        if CAPTCHA.active:
            print("[!] Captcha pending - farm loop exiting.")
            return


        if time.time() >= session_end:

            stop_msg = f"# farm stop for likely human at {get_vn_time().strftime('%H:%M:%S')}"
            send_message(token, channel_id, stop_msg)
            print(f"[*] {stop_msg}")

            pause = random.uniform(PAUSE_MIN, PAUSE_MAX)
            stop_event.wait(pause)
            if stop_event.is_set():
                return


            start_msg = f"farm start at {get_vn_time().strftime('%H:%M:%S')}"
            send_message(token, channel_id, start_msg)
            session_end = time.time() + random.uniform(SESSION_MIN, SESSION_MAX)
            print(f"[*] {start_msg}")


        remaining = base_cooldown_until - time.time()
        if remaining > 0:
            stop_event.wait(remaining)
        if stop_event.is_set():
            return


        if gem_step(token, channel_id, stop_event):
            if stop_event.is_set():
                return
            base_cooldown_until = max(base_cooldown_until, time.time() + random.uniform(3, 6))
            continue


        if HUNTBOT.step(token, channel_id, stop_event):
            if stop_event.is_set():
                return
            base_cooldown_until = max(base_cooldown_until, time.time() + random.uniform(3, 6))
            continue


        if phase == "loop":
            base_cmd = next_alt
            next_alt = "owo b" if next_alt == "owo h" else "owo h"
        else:
            base_cmd = random.choice(BASE_COMMANDS)

        phase_left -= 1
        if phase_left <= 0:
            if phase == "loop":
                phase = "random"
                phase_left = RANDOM_PHASE_LEN
            else:
                phase = "loop"
                phase_left = LOOP_PHASE_LEN
                next_alt = random.choice(BASE_COMMANDS)

        dmin, dmax = CMD_DELAYS.get(base_cmd, (5, 8))
        send_message(token, channel_id, base_cmd)
        base_cooldown_until = time.time() + random.uniform(dmin, dmax)


        if random.random() < 0.3:
            ready = [c for c in EXTRA_COMMANDS if time.time() >= extra_cooldown_until[c]]
            if ready:
                extra = random.choice(ready)
                stop_event.wait(random.uniform(1.5, 4))
                if stop_event.is_set():
                    return
                send_message(token, channel_id, extra)
                dmin, dmax = CMD_DELAYS.get(extra, (5, 8))
                extra_cooldown_until[extra] = time.time() + random.uniform(dmin, dmax)


def nhay_loop(token, channel_id, target_user_ids, nhay_lines, stop_event):
    while not stop_event.is_set():
        if stop_event.is_set():
            return
        random_line = random.choice(nhay_lines)
        mentions = " ".join([f"<@{uid}>" for uid in target_user_ids])
        nhay_msg = f"{random_line} {mentions}"
        send_message(token, channel_id, nhay_msg)

        stop_event.wait(random.uniform(1.7, 2.3))


def resolve_invite(token, invite_code):
    headers = {"Authorization": token, "Content-Type": "application/json"}
    try:
        r = requests.get(
            f"https://discord.com/api/v9/invites/{invite_code}?with_counts=true",
            headers=headers, timeout=10
        )
        if r.status_code == 200:
            return r.json()
    except requests.RequestException:
        pass
    return None


def get_guild_channels(token, guild_id):
    headers = {"Authorization": token, "Content-Type": "application/json"}
    try:
        r = requests.get(
            f"https://discord.com/api/v9/guilds/{guild_id}/channels",
            headers=headers, timeout=10
        )
        if r.status_code == 200:
            return r.json()
    except requests.RequestException:
        pass
    return None


def get_guild_name(token, guild_id):
    headers = {"Authorization": token, "Content-Type": "application/json"}
    try:
        r = requests.get(
            f"https://discord.com/api/v9/guilds/{guild_id}",
            headers=headers, timeout=10
        )
        if r.status_code == 200:
            return r.json().get("name", "Unknown")
    except requests.RequestException:
        pass
    return "Unknown"


def delete_channel(token, channel_id):
    headers = {"Authorization": token, "Content-Type": "application/json"}
    try:
        r = requests.delete(
            f"https://discord.com/api/v9/channels/{channel_id}",
            headers=headers, timeout=10
        )
        return r.status_code in (200, 204)
    except requests.RequestException:
        return False


def create_channel(token, guild_id, name):
    headers = {"Authorization": token, "Content-Type": "application/json"}
    try:
        r = requests.post(
            f"https://discord.com/api/v9/guilds/{guild_id}/channels",
            headers=headers, json={"name": name, "type": 0}, timeout=10
        )
        if r.status_code in (200, 201):
            return r.json()
    except requests.RequestException:
        pass
    return None


def create_webhook(token, channel_id, name):
    headers = {"Authorization": token, "Content-Type": "application/json"}
    try:
        r = requests.post(
            f"https://discord.com/api/v9/channels/{channel_id}/webhooks",
            headers=headers, json={"name": name}, timeout=10
        )
        if r.status_code in (200, 201):
            data = r.json()
            return f"https://discord.com/api/webhooks/{data['id']}/{data['token']}"
    except requests.RequestException:
        pass
    return None


def spam_webhook(url, content):
    while True:
        try:
            r = requests.post(url, json={"content": content}, timeout=10)
            if r.status_code == 404:
                break
            if r.status_code == 429:
                retry = r.json().get("retry_after", 0.1)
                time.sleep(retry)
        except requests.RequestException:
            break

def glitch(text):
    return "".join(c + "\u0336" if c.isalnum() else c for c in text)

def nuke_server(token, guild_id, ad_invite):
    print("[*] Nuking server...")

    g = glitch
    spam_content = (
        f"# 「 {g('ALEX541')} 」\n"
        f"## 𖤐 {g('NUKED')} 𖤐\n"
        "\n"
        "### 「 𖤐 」 rats crying\n"
        "### 「 𖤐 」 ur security = 0\n"
        "### 「 𖤐 」 alex541 owns u\n"
        "\n"
        f"# ✦ [‹ rejoin :: here ›]({ad_invite})\n"
        f"# ✦ [‹ again :: don't cry ›]({ad_invite})\n"
        "\n"
        f"-# 「 {g('alex541 was here')} 」 · 2k26 · RIP🪦\n"
        "@everyone"
        "@here"
        "@everyone"
        "@here"
        "@everyone"
        "@here"
    )


    channel_names = ["".join(random.choices(string.ascii_lowercase + string.digits, k=20)) for _ in range(6)]
    create_index = [0]
    lock = threading.Lock()
    spam_threads = []

    def delete_all_channels():
        channels = get_guild_channels(token, guild_id)
        if channels:
            for ch in channels:
                delete_channel(token, ch["id"])
        print("[+] Deleted all channels")

    def create_and_spam():
        while True:
            with lock:
                if create_index[0] >= len(channel_names):
                    break
                idx = create_index[0]
                create_index[0] += 1
            name = channel_names[idx]
            ch = create_channel(token, guild_id, name)
            if ch:
                print(f"[+] Created #{name}")
                wh = create_webhook(token, ch["id"], "alex_raid")
                if wh:
                    print(f"[+] Webhook created in #{name}")
                    t = threading.Thread(target=spam_webhook, args=(wh, spam_content), daemon=True)
                    t.start()
                    spam_threads.append(t)

    delete_thread = threading.Thread(target=delete_all_channels, daemon=True)
    delete_thread.start()

    create_threads = []
    for _ in range(3):
        t = threading.Thread(target=create_and_spam, daemon=True)
        t.start()
        create_threads.append(t)

    delete_thread.join()
    for t in create_threads:
        t.join()
    for t in spam_threads:
        t.join()

    print("[+] Nuke completed")


BOSS_ENABLED = True
BOSS_DEBUG = False
BOSS_FIGHT_CUSTOM_ID = "guildboss_fight"
BOSS_MAX_TICKETS = 3
BOSS_GUILD_IDS = set()
BOSS_JOIN_DELAY = (0.5, 2.0)
BOSS_RESET_TZ = "America/Los_Angeles"


def iter_components(components, depth=0):

    if depth > 8:
        return
    for c in components or []:
        if not isinstance(c, dict):
            continue
        yield c
        yield from iter_components(c.get("components", []), depth + 1)
        acc = c.get("accessory")
        if isinstance(acc, dict):
            yield from iter_components([acc], depth + 1)


def find_boss_section(components):

    for c in iter_components(components):
        if c.get("type") != 9:
            continue
        inner = c.get("components", []) or []
        first = inner[0].get("content") if inner and isinstance(inner[0], dict) else None
        acc = c.get("accessory")
        if (first and "runs away" in first and isinstance(acc, dict)
                and acc.get("type") == 2 and acc.get("custom_id") == BOSS_FIGHT_CUSTOM_ID):
            return first, acc
    return None


def boss_battle_id(components):

    for c in iter_components(components):
        if c.get("type") != 12:
            continue
        for item in c.get("items", []) or []:
            media = (item or {}).get("media") or {}
            if "reward" in (media.get("url") or "") and media.get("placeholder"):
                return media["placeholder"]
    return None


def boss_runs_away_ts(text):
    m = re.search(r"<t:(\d+):R>", text or "")
    return int(m.group(1)) if m else None


def pst_day_key(now=None):
    tz = pytz.timezone(BOSS_RESET_TZ)
    return datetime.fromtimestamp(now or time.time(), tz).strftime("%Y-%m-%d")


def make_nonce():
    return str(((int(time.time() * 1000) - 1420070400000) << 22))


def click_button(token, session_id, application_id, guild_id, channel_id,
                 message_id, message_flags, custom_id):
    payload = {
        "type": 3,
        "nonce": make_nonce(),
        "channel_id": channel_id,
        "message_flags": message_flags or 0,
        "message_id": message_id,
        "application_id": application_id,
        "session_id": session_id,
        "data": {"component_type": 2, "custom_id": custom_id},
    }
    if guild_id:
        payload["guild_id"] = guild_id
    headers = {"Authorization": token, "Content-Type": "application/json"}
    try:
        r = requests.post("https://discord.com/api/v9/interactions",
                          headers=headers, json=payload, timeout=10)
    except requests.RequestException as e:
        return False, f"lỗi mạng: {e}"
    return r.status_code in (200, 204), f"HTTP {r.status_code} {r.text[:200]}"


class BossManager:
    def __init__(self):
        self._lock = threading.Lock()
        self.tickets = BOSS_MAX_TICKETS
        self.day = pst_day_key()
        self.joined = set()
        self.last_click_battle = None

    def _roll_day(self):
        today = pst_day_key()
        if today != self.day:
            self.day, self.tickets, self.joined = today, BOSS_MAX_TICKETS, set()

    def on_text_reply(self, text):

        with self._lock:
            if "Are you sure you want to use another boss ticket?" in text:
                print("[boss] Trận này đã tham gia rồi, hoàn lại 1 vé trong sổ.")
                self.tickets = min(BOSS_MAX_TICKETS, self.tickets + 1)
            if "You don't have any boss tickets!" in text:
                print("[boss] Hết vé boss hôm nay.")
                self.tickets = 0

    def consider(self, gateway, d):

        comps = d.get("components") or []
        found = find_boss_section(comps)
        if not found:
            return
        text, button = found
        with self._lock:
            self._roll_day()
            battle_id = boss_battle_id(comps) or f"msg:{d.get('id')}"
            if battle_id in self.joined:
                return
            if self.tickets <= 0:
                return
            ts = boss_runs_away_ts(text)
            if ts is not None and ts <= time.time() + 3:
                self.joined.add(battle_id)
                return
            guild_id = d.get("guild_id")
            allowed = {str(g) for g in BOSS_GUILD_IDS}
            if gateway.farm_guild:
                allowed.add(str(gateway.farm_guild))
            if not guild_id or str(guild_id) not in allowed:
                return
            if not gateway.session_id:
                print("[boss] Chưa có session_id từ gateway, bỏ qua.")
                return
            self.joined.add(battle_id)
            self.tickets -= 1
        threading.Thread(target=self._click, args=(gateway, d, button), daemon=True).start()

    def _click(self, gateway, d, button):
        time.sleep(random.uniform(*BOSS_JOIN_DELAY))
        app_id = d.get("application_id") or OWO_BOT_ID
        ok, info = click_button(gateway.token, gateway.session_id, app_id,
                                d.get("guild_id"), d.get("channel_id"), d.get("id"),
                                d.get("flags"), button.get("custom_id"))
        if ok:
            print(f"[boss] Đã bấm Fight! (guild {d.get('guild_id')}, kênh {d.get('channel_id')}) | {info}")
        else:
            with self._lock:
                self.tickets = min(BOSS_MAX_TICKETS, self.tickets + 1)
            print(f"[boss] Bấm Fight! thất bại: {info}")


BOSS = BossManager()


GIVEAWAY_ENABLED = True
GIVEAWAY_TTL = 7200
GIVEAWAY_LABEL_WORDS = ("join", "enter", "participate", "claim", "giveaway")


class GiveawayManager:
    def __init__(self):
        self._lock = threading.Lock()
        self._seen = {}

    def _claim_once(self, message_id):
        if not message_id:
            return False
        now = time.time()
        with self._lock:
            for key, ts in list(self._seen.items()):
                if now - ts > GIVEAWAY_TTL:
                    self._seen.pop(key, None)
            if message_id in self._seen:
                return False
            self._seen[message_id] = now
            return True

    def _find_button(self, components):
        for c in iter_components(components):
            if c.get("type") != 2:
                continue
            label = (c.get("label") or "").lower()
            custom_id = (c.get("custom_id") or "").lower()
            if any(w in label for w in GIVEAWAY_LABEL_WORDS):
                return c
            if "giveaway" in custom_id or "join" in custom_id:
                return c
        return None

    def consider(self, gateway, d):
        if not GIVEAWAY_ENABLED or not gateway.session_id:
            return
        components = d.get("components") or []
        if not components:
            return
        if not re.search(r"giveaway", message_text(d), re.I):
            return
        button = self._find_button(components)
        if not button:
            return
        if not self._claim_once(d.get("id")):
            return
        threading.Thread(target=self._click, args=(gateway, d, button), daemon=True).start()

    def _click(self, gateway, d, button):
        time.sleep(random.uniform(0.8, 2.5))
        app_id = d.get("application_id") or OWO_BOT_ID
        ok, info = click_button(gateway.token, gateway.session_id, app_id,
                                d.get("guild_id"), d.get("channel_id"), d.get("id"),
                                d.get("flags"), button.get("custom_id"))
        if ok:
            print("[+] Giveaway joined")
        else:
            print(f"[!] Giveaway join failed: {info}")


GIVEAWAY = GiveawayManager()


QUEST_CLAIM_ENABLED = True
QUEST_CLAIM_IDS = {"quests:claim", "quests:claim_all"}


class QuestClaimer:
    def __init__(self):
        self._lock = threading.Lock()
        self._clicked = {}

    def _claimable(self, components):
        buttons = []
        for c in iter_components(components):
            if c.get("type") != 2 or c.get("disabled"):
                continue
            custom_id = (c.get("custom_id") or "").lower()
            label = (c.get("label") or "").lower()
            if custom_id in QUEST_CLAIM_IDS or "claim" in label:
                buttons.append(c)
        return buttons

    def _once(self, key):
        now = time.time()
        with self._lock:
            for k, ts in list(self._clicked.items()):
                if now - ts > 3600:
                    self._clicked.pop(k, None)
            if key in self._clicked:
                return False
            self._clicked[key] = now
            return True

    def consider(self, gateway, d):
        if not QUEST_CLAIM_ENABLED or not gateway.session_id:
            return
        components = d.get("components") or []
        if not components:
            return
        text = message_text(d)
        if "quest" not in text.lower():
            return
        buttons = self._claimable(components)
        if not buttons:
            return
        todo = [b for b in buttons if self._once(f"{d.get('id')}:{b.get('custom_id')}")]
        if todo:
            threading.Thread(target=self._click_all, args=(gateway, d, todo), daemon=True).start()

    def _click_all(self, gateway, d, buttons):
        app_id = d.get("application_id") or OWO_BOT_ID
        for button in buttons:
            time.sleep(random.uniform(0.8, 2.0))
            ok, info = click_button(gateway.token, gateway.session_id, app_id,
                                    d.get("guild_id"), d.get("channel_id"), d.get("id"),
                                    d.get("flags"), button.get("custom_id"))
            if ok:
                print("[+] Quest claimed")
            else:
                print(f"[!] Quest claim failed: {info}")
                return


QUEST_CLAIMER = QuestClaimer()


class DiscordGateway:
    def __init__(self, token, user_id, activity=None, stream_config=None, app_id=None,
                 auto_change_stream=False, asset_cache=None, start_time=None,
                 auto_join_voice=False, guild_id=None, voice_channel_id=None,
                 fakelive=False):
        self.token = token
        self.user_id = user_id
        self.activity = activity
        self.stream_config = stream_config
        self.app_id = app_id
        self.auto_change_stream = auto_change_stream
        self.asset_cache = asset_cache or {}
        self.start_time = start_time or int(time.time() * 1000) - 673636363636
        self.ws = None
        self.heartbeat_interval = None
        self.sequence = None
        self.running = True
        self.current_voice = None
        self.pending_live = None
        self.session_id = None

        self.farm_stop_event = None
        self.farm_thread = None
        self.farm_channel = None
        self.farm_guild = None
        self.farm_pending_resume = False
        self.last_farm_channel = None

        self.stream_slot = 1
        self.stream_lock = threading.Lock()

        self.auto_join_voice = auto_join_voice
        self.auto_guild_id = guild_id
        self.auto_channel_id = voice_channel_id

        self.fakelive = fakelive

        self.nhay_lines = load_nhay()
        self.nhay_stop_event = None
        self.nhay_thread = None
        self.nhay_channel = None
        self.nhay_targets = []

    def start(self):
        t = threading.Thread(target=self._run, daemon=True)
        t.start()
        if self.auto_change_stream and self.stream_config:
            t2 = threading.Thread(target=self._stream_rotate_loop, daemon=True)
            t2.start()

    def _stream_rotate_loop(self):
        while self.running:
            time.sleep(5)
            if not self.running:
                break
            with self.stream_lock:
                self.stream_slot = 2 if self.stream_slot == 1 else 1
                activity = build_activity_from_slot(
                    self.stream_config,
                    self.stream_slot,
                    self.app_id,
                    self.asset_cache,
                    self.start_time
                )
                self.activity = activity
            self._update_presence()

    def _update_presence(self):
        try:
            if self.ws and self.running:
                payload = {
                    "op": 3,
                    "d": {
                        "activities": [self.activity] if self.activity else [],
                        "status": "online",
                        "since": 0,
                        "afk": False
                    }
                }
                self.ws.send(json.dumps(payload))
        except Exception:
            pass

    def _run(self):
        while self.running:
            try:
                self.ws = websocket.WebSocket()
                self.ws.connect("wss://gateway.discord.gg/?v=9&encoding=json")
                hello = json.loads(self.ws.recv())
                self.heartbeat_interval = hello["d"]["heartbeat_interval"] / 1000
                t = threading.Thread(target=self._heartbeat, daemon=True)
                t.start()
                self._identify()
                while self.running:
                    msg = self.ws.recv()
                    if msg:
                        data = json.loads(msg)
                        if data.get("s"):
                            self.sequence = data["s"]
                        self._handle_event(data)
            except Exception:
                if self.running:
                    time.sleep(5)

    def _heartbeat(self):
        while self.running:
            try:
                time.sleep(self.heartbeat_interval)
                if self.ws and self.running:
                    self.ws.send(json.dumps({"op": 1, "d": self.sequence}))
            except:
                break

    def _identify(self):
        payload = {
            "op": 2,
            "d": {
                "token": self.token,
                "properties": {
                    "os": "windows",
                    "browser": "Discord Client",
                    "device": ""
                },
                "presence": {
                    "activities": [self.activity] if self.activity else [],
                    "status": "online",
                    "since": 0,
                    "afk": False
                }
            }
        }
        self.ws.send(json.dumps(payload))

    def _auto_join_voice(self):
        if not self.auto_join_voice or not self.auto_guild_id or not self.auto_channel_id:
            return
        try:
            time.sleep(2)
            if self.join_voice(self.auto_guild_id, self.auto_channel_id):
                print(f"[+] Auto joined voice: {self.auto_channel_id}")


        except Exception as e:
            print(f"[!] Auto join voice failed: {e}")

    def join_voice(self, guild_id, channel_id):
        try:
            self.pending_live = {"guild_id": guild_id, "channel_id": channel_id}
            payload = {
                "op": 4,
                "d": {
                    "guild_id": guild_id,
                    "channel_id": channel_id,
                    "self_mute": True,
                    "self_deaf": True
                }
            }
            self.ws.send(json.dumps(payload))
            self.current_voice = {"guild_id": guild_id, "channel_id": channel_id}
            return True
        except:
            self.pending_live = None
            return False

    def _delayed_fake_live(self, guild_id, channel_id):

        time.sleep(1.5)
        self.start_fake_live(guild_id, channel_id)

    def start_fake_live(self, guild_id, channel_id):
        try:

            stream_payload = {
                "op": 18,
                "d": {
                    "type": "guild",
                    "guild_id": guild_id,
                    "channel_id": channel_id,
                    "preferred_region": "singapore"
                }
            }
            self.ws.send(json.dumps(stream_payload))

            time.sleep(0.5)


            live_payload = {
                "op": 4,
                "d": {
                    "guild_id": guild_id,
                    "channel_id": channel_id,
                    "self_mute": True,
                    "self_deaf": True,
                    "self_stream": True,
                    "self_video": False
                }
            }
            self.ws.send(json.dumps(live_payload))
            print(f"[+] Fake live started in {channel_id}")
        except:
            pass

    def _stop_for_captcha(self, reason, letters, image_url=None, d=None):

        d = d or {}
        channel_id = d.get("channel_id")
        message_id = d.get("id")

        if self.farm_thread and self.farm_thread.is_alive():
            self.farm_pending_resume = True
            if self.farm_channel:
                self.last_farm_channel = self.farm_channel

        for event in (self.farm_stop_event, self.nhay_stop_event):
            if event is not None and not event.is_set():
                event.set()
        notify_captcha(reason, letters, self.user_id)

        if not CAPTCHA_AUTO_SOLVE:
            return

        if image_url and channel_id:
            t = threading.Thread(
                target=self._auto_solve_captcha,
                args=(image_url, letters, channel_id, message_id),
                daemon=True
            )
            t.start()
            return

        if CAPTCHA_WEB_SOLVER:
            threading.Thread(target=self._auto_solve_web_captcha, daemon=True).start()
            return

        button = find_verify_component(d.get("components") or [])
        if button and button.get("custom_id") and channel_id and message_id:
            ok, info = click_button(
                self.token, self.session_id,
                d.get("application_id"), d.get("guild_id"),
                channel_id, message_id, d.get("flags"),
                button["custom_id"]
            )
            print(f"[captcha] verify button {'clicked' if ok else 'failed: ' + info}")

    def _auto_solve_captcha(self, image_url, letters, channel_id, message_id):
        try:
            from captcha_solver import solve_url
            answer = solve_url(image_url, letters)
        except Exception as e:
            print(f"[captcha] auto solve failed: {e}")
            return

        if not answer:
            print("[captcha] no letters detected, solve manually")
            return

        print(f"[captcha] answer: {answer}")
        time.sleep(random.uniform(1.5, 3.0))
        if send_message(self.token, channel_id, answer):
            print("[captcha] answer sent, waiting for OwO")
        else:
            print("[captcha] could not send answer")

    def _auto_solve_web_captcha(self):

        if getattr(self, "web_captcha_running", False):
            return
        self.web_captcha_running = True
        try:
            import owo_captcha
            owo_captcha.configure_vision(VISION_API_URL, VISION_API_KEY, VISION_API_MODEL)
            result = owo_captcha.solve(self.token, log=print)
            print(f"[captcha] web solver -> {result}")
            if result.ok:
                print("[+] web captcha verified, farming can resume")
        except Exception as e:
            print(f"[captcha] web solver failed: {e}")
        finally:
            self.web_captcha_running = False

    def _resume_farm_after_captcha(self):

        if not self.farm_pending_resume:
            return
        self.farm_pending_resume = False
        channel_id = self.farm_channel or self.last_farm_channel
        if not channel_id:
            return
        if self.farm_thread and self.farm_thread.is_alive():
            return
        self.farm_stop_event = threading.Event()
        self.farm_channel = channel_id
        self.farm_thread = threading.Thread(
            target=farm_loop,
            args=(self.token, channel_id, self.farm_stop_event),
            daemon=True
        )
        self.farm_thread.start()
        print("[+] Farm restarted after captcha")

    def _handle_event(self, data):
        event = data.get("t")
        d = data.get("d")
        if not d:
            return

        if event == "READY":
            self.session_id = d.get("session_id")
            if self.auto_join_voice:
                t = threading.Thread(target=self._auto_join_voice, daemon=True)
                t.start()

        if event == "VOICE_STATE_UPDATE":
            if d.get("user_id") == self.user_id:
                if d.get("channel_id") and self.pending_live:
                    guild_id = self.pending_live["guild_id"]
                    channel_id = self.pending_live["channel_id"]
                    self.pending_live = None
                    if self.fakelive:
                        t = threading.Thread(
                            target=self._delayed_fake_live,
                            args=(guild_id, channel_id),
                            daemon=True
                        )
                        t.start()
                if not d.get("channel_id") and self.current_voice:
                    print("[*] Left voice channel.")
                    self.current_voice = None
                    self.pending_live = None

        if event == "MESSAGE_CREATE":
            author = d.get("author", {})
            if author.get("id") == OWO_BOT_ID and BOSS_ENABLED:
                btext = message_text(d)
                if BOSS_DEBUG and "Guild Boss Appeared" in btext:
                    print(f"[boss] channel_id={d.get('channel_id')} message_id={d.get('id')} guild_id={d.get('guild_id')}")
                    print(f"[boss] application_id={d.get('application_id')} flags={d.get('flags')}")
                    print("[boss] components=" + json.dumps(d.get("components", []), ensure_ascii=False))
                BOSS.on_text_reply(btext)
                BOSS.consider(self, d)
            if author.get("id") == OWO_BOT_ID and GIVEAWAY_ENABLED:
                GIVEAWAY.consider(self, d)
            if author.get("id") == OWO_BOT_ID and QUEST_CLAIM_ENABLED:
                QUEST_CLAIMER.consider(self, d)
            if author.get("id") == OWO_BOT_ID:
                text = message_text(d)
                is_dm = d.get("guild_id") is None

                if CAPTCHA_SOLVE_TEXT in text and CAPTCHA.clear():
                    print("[+] Captcha solved - $farm will start again.")
                    self._resume_farm_after_captcha()

                reason, letters, image_url = detect_captcha(d, self.user_id, is_dm)
                if reason and CAPTCHA.trigger(reason, d.get("channel_id"),
                                              d.get("id"), letters):
                    self._stop_for_captcha(reason, letters, image_url, d)

                if self.farm_channel and d.get("channel_id") == self.farm_channel:
                    GEM_TRACKER.on_owo_message(text)
                    OWO_BUS.feed(d.get("channel_id"), text)
                    HUNTBOT.on_owo_message(self, d, text)
                return
            if author.get("id") != self.user_id:
                return
            for n in (author.get("global_name"), (d.get("member") or {}).get("nick"), author.get("username")):
                if n:
                    SELF_NAMES.add(n)
            content = d.get("content", "").strip()
            channel_id = d.get("channel_id")
            message_id = d.get("id")
            guild_id = d.get("guild_id")

            if content == "$menu":
                menu_content = (
                    f"## Super Self Bot - Alex541\n\n"
                    f"**\U0001f6e0\ufe0f Commands** :\n"
                    f"`$voice [channel id]` : Join Voice Channel and Keep it online\n"
                    f"`$farm` : Farm OWO (hunt/battle + extra commands + piku)\n"
                    f"`$nuke [invite]` : Nuke the server\n"
                    f"`$nhay @user1 @user2 ...` : Spam tag multi users with random text from nhay.txt (toggle)\n\n"
                    f"**Extra farm commands** : `owo weapon`, `owo inv`, `owo army`, `owo z`, `owo zoo`, `owo daily`, `owo cookie`, `owo vote`, `owo pray`, `owo quest`, `owo piku`, `owo piku hb` (override with `farm_extra=` in config.txt)\n\n"
                    f"**Auto giveaway** : joins OWO giveaways automatically (`auto_join_giveaway=false` to disable)\n"
                    f"**Auto quest claim** : clicks OwO quest Claim buttons automatically (`auto_claim_quest=false` to disable)\n\n"
                    f"**Captcha** : detected automatically -> farming stops, letter captcha is solved and answered on its own, web captcha at owobot.com/captcha is solved and verified, farm resumes after OwO verifies (`captcha_auto_solve=false` / `captcha_web_solver=false` to solve by hand)\n\n"
                    f"<@{self.user_id}>"
                )
                edit_message(self.token, channel_id, message_id, menu_content)

            elif content == "$nhay" or content.startswith("$nhay "):
                delete_message(self.token, channel_id, message_id)

                if CAPTCHA.active:
                    print("[!] Captcha pending - nhay stays off.")
                    return

                if self.nhay_thread and self.nhay_thread.is_alive():
                    self.nhay_stop_event.set()
                    self.nhay_thread.join()
                    self.nhay_stop_event = None
                    self.nhay_thread = None
                    self.nhay_channel = None
                    self.nhay_targets = []
                    print("[+] Stopped Nhay")
                    return

                mentions = re.findall(r"<@!?(\d+)", content)
                if not mentions:
                    print("[!] $nhay: No user mentioned")
                    return

                if not self.nhay_lines:
                    print("[!] nhay.txt is empty or not found")
                    return

                self.nhay_stop_event = threading.Event()
                self.nhay_channel = channel_id
                self.nhay_targets = mentions
                self.nhay_thread = threading.Thread(
                    target=nhay_loop,
                    args=(self.token, channel_id, mentions, self.nhay_lines, self.nhay_stop_event),
                    daemon=True
                )
                self.nhay_thread.start()
                targets_str = " ".join([f"<@{uid}>" for uid in mentions])
                print(f"[+] Started Nhay -> {targets_str}")

            elif content == "$farm":
                delete_message(self.token, channel_id, message_id)
                if CAPTCHA.active:
                    print("[!] Captcha pending - solve it first, farm stays off.")
                    return
                if self.farm_thread and self.farm_thread.is_alive():
                    self.farm_stop_event.set()
                    self.farm_thread.join()
                    self.farm_stop_event = None
                    self.farm_thread = None
                    self.farm_channel = None
                    self.farm_guild = None
                    self.farm_pending_resume = False
                    print("[+] Stopped Farm")
                else:
                    self.farm_stop_event = threading.Event()
                    self.farm_channel = channel_id
                    self.farm_guild = guild_id
                    self.farm_thread = threading.Thread(
                        target=farm_loop,
                        args=(self.token, channel_id, self.farm_stop_event),
                        daemon=True
                    )
                    self.farm_thread.start()
                    print("[+] Started Farm")

            elif content.startswith("$nuke "):
                delete_message(self.token, channel_id, message_id)

                if not guild_id:
                    print("Cannot nuke in DM")
                    return

                parts = content.split(" ", 1)
                if len(parts) < 2 or not parts[1].strip():
                    print("Cannot find invite")
                    return

                invite_input = parts[1].strip()
                invite_code = invite_input.replace("https://discord.gg/", "").replace("https://discord.com/invite/", "").replace("discord.gg/", "")

                invite_data = resolve_invite(self.token, invite_code)
                if not invite_data:
                    print(f"Cannot find invite {invite_input}")
                    return

                ad_invite = f"https://discord.gg/{invite_code}"

                channels = get_guild_channels(self.token, guild_id)
                if channels is None:
                    print("Cannot access this server (missing permissions)")
                    return

                guild_name = get_guild_name(self.token, guild_id)
                print(f"[+] Nuking {guild_name} ({guild_id})")
                t = threading.Thread(
                    target=nuke_server,
                    args=(self.token, guild_id, ad_invite),
                    daemon=True
                )
                t.start()

            elif content.startswith("$voice "):
                delete_message(self.token, channel_id, message_id)
                parts = content.split(" ", 1)
                if len(parts) < 2 or not parts[1].strip():
                    return

                voice_channel_id = parts[1].strip()

                if not guild_id:
                    return

                channel_info = get_channel_info(self.token, voice_channel_id)
                if not channel_info:
                    print(f"Cannot find channel {voice_channel_id}")
                    return

                if channel_info.get("type") not in (2, 13):
                    print(f"Cannot find voice channel {voice_channel_id}")
                    return

                if channel_info.get("guild_id") != guild_id:
                    print(f"Cannot find channel {voice_channel_id} in this server")
                    return

                channel_name = channel_info.get("name", "Unknown")

                if self.join_voice(guild_id, voice_channel_id):
                    print(f"[+] Joined voice: {channel_name} ({voice_channel_id})")

    def stop(self):
        if self.farm_stop_event:
            self.farm_stop_event.set()
        if self.nhay_stop_event:
            self.nhay_stop_event.set()
        self.running = False
        try:
            if self.ws:
                self.ws.close()
        except:
            pass


def custom_status_loop(token, custom_texts):
    index = 0
    while True:
        change_custom_status(token, custom_texts[index])
        index = (index + 1) % len(custom_texts)
        time.sleep(1)


def main():
    global CAPTCHA_WEBHOOK_URL, CAPTCHA_AUTO_SOLVE, EXTRA_COMMANDS_OVERRIDE, GIVEAWAY_ENABLED, QUEST_CLAIM_ENABLED
    global CAPTCHA_WEB_SOLVER, VISION_API_URL, VISION_API_KEY, VISION_API_MODEL

    config = load_config()
    CAPTCHA_WEBHOOK_URL = config.get("captcha_webhook", "").strip()
    CAPTCHA_AUTO_SOLVE = config.get("captcha_auto_solve", "true").lower() != "false"
    CAPTCHA_WEB_SOLVER = config.get("captcha_web_solver", "true").lower() != "false"
    VISION_API_URL = config.get("vision_api_url", "").strip()
    VISION_API_KEY = config.get("vision_api_key", "").strip()
    VISION_API_MODEL = config.get("vision_api_model", "").strip()
    GIVEAWAY_ENABLED = config.get("auto_join_giveaway", "true").lower() != "false"
    QUEST_CLAIM_ENABLED = config.get("auto_claim_quest", "true").lower() != "false"
    extra_cfg = config.get("farm_extra", "").strip()
    if extra_cfg:
        EXTRA_COMMANDS_OVERRIDE = [c.strip() for c in extra_cfg.split(",") if c.strip()]

    token, account_name, user_id = select_token_menu(config)

    auto_custom = config.get("autochangecustomstatus", "False").lower() == "true"
    stream_enabled = config.get("stream", "False").lower() == "true"
    auto_change_stream = config.get("autochangestream", "False").lower() == "true"
    app_id = config.get("application_id", "")
    auto_join_voice = config.get("auto_join_voice", "False").lower() == "true"
    guild_id = config.get("guild_id", "")
    voice_channel_id = config.get("voice_channel_id", "")
    fakelive = config.get("fakelive", "False").lower() == "true"

    try:
        HUNTBOT.cash = max(0, int(config.get("huntbot_cash", "0") or 0))
    except ValueError:
        HUNTBOT.cash = 0
    _hb_up = config.get("huntbot_upgrades", "").strip()
    if _hb_up:
        HUNTBOT.enabled_traits = [t.strip() for t in _hb_up.split(",") if t.strip() in HB_TRAIT_KEYS]

    custom_texts = []
    if auto_custom:
        custom_texts = load_custom_statuses()
        if len(custom_texts) <= 1:
            print("Cannot find enough lines in customstatus.txt (need at least 2)")
            auto_custom = False

    if websocket is None:
        print("Cannot find websocket-client (pip install websocket-client)")
        return

    activity = None
    sc = None
    asset_cache = {}
    start_time = int(time.time() * 1000) - 6736363636336

    if stream_enabled:
        if not app_id:
            print("Cannot find application_id in config.txt")
            stream_enabled = False
        else:
            sc = load_stream_config()
            if sc is None:
                stream_enabled = False
            else:
                if not sc.get("line1"):
                    print("Cannot find line1 in stream.txt")
                    stream_enabled = False
                else:
                    image_url = sc.get("image_url", "")
                    asset_cache = preload_assets(token, app_id, image_url)
                    activity = build_activity_from_slot(sc, 1, app_id, asset_cache, start_time)

    print(f"[*] Connected | {account_name}")
    if auto_join_voice:
        print(f"[*] Auto join voice enabled: {voice_channel_id}")

    gateway = DiscordGateway(
        token, user_id, activity,
        stream_config=sc if stream_enabled else None,
        app_id=app_id if stream_enabled else None,
        auto_change_stream=auto_change_stream if stream_enabled else False,
        asset_cache=asset_cache,
        start_time=start_time,
        auto_join_voice=auto_join_voice,
        guild_id=guild_id,
        voice_channel_id=voice_channel_id,
        fakelive=fakelive
    )
    gateway.start()

    original_custom = get_current_custom_status(token) if auto_custom else None

    def restore(sig, frame):
        gateway.stop()
        if auto_custom:
            restore_custom_status(token, original_custom)
        sys.exit(0)

    signal.signal(signal.SIGINT, restore)

    if auto_custom:
        custom_status_loop(token, custom_texts)
    else:
        while True:
            time.sleep(1)


if __name__ == "__main__":
    main()
