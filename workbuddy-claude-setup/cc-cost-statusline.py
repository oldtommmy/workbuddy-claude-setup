#!/usr/bin/python3
# -*- coding: utf-8 -*-
"""Claude Desktop session status line (v5).

One colored line above the message box (the desktop app only renders the first
non-empty line, max 200 visible graphemes, ANSI 31-36 / 91-96 only):

  Deepseek-V4.1-Flash │ 今日 ¥4.28 │ 本轮 ¥0.03 │ 缓存命中 98% │ 积分 国内 1610 · 国际 350

Segments: actual routed model (no global:/cn: prefix; display name title-cased per
'-' segment), this session's today real CNY spend (falls back to gateway-wide today
without cc-switch), this turn's real CNY spend (requests since the latest user
prompt in the session transcript), this session's prompt cache hit rate
(cache_read / (input + cache_read + cache_write); without cc-switch: today's panel
cache_hit / (hit + miss + write)), and credit balances per realm separated by a
middle dot (国内 always; 国际 only when an international account is logged in —
otherwise that part and the separator are omitted).

New conversations with no request rows print an empty line (hidden).

Data sources (read-only SQLite) + local workbuddy-manager API:
  ~/.cc-switch/cc-switch.db                 proxy request logs (session id, request_model -> actual model)
  workbuddy-manager manager.db              request_logs (real credit / CNY), settings.credits_snapshot
  claude-code-sessions/*/*/<local>.json     desktop session id -> Claude Code (cli) session id
  ~/.claude/projects/*/<cli>.jsonl          last user prompt timestamp
  POST <manager>/api/accounts/refresh-credits?force=true
                                            live Tencent credit refresh when request_logs has new rows
                                            (5s cooldown, 10min fallback; cookie cached separately)

Config: ~/.claude/cc-cost-statusline.json
  {"wb_db": "...", "usd_cny": 7.1, "cc_db": "...", "manager_url": "http://127.0.0.1:7864",
   "manager_password": "optional"}
"""
import glob
import http.client
import json
import os
import re
import sqlite3
import sys
import time
import unicodedata
from datetime import datetime
from urllib.parse import quote, urlsplit

CONF_PATH = os.path.expanduser("~/.claude/cc-cost-statusline.json")


def _load_conf():
    try:
        with open(CONF_PATH, "r", encoding="utf-8") as fh:
            c = json.load(fh)
        return c if isinstance(c, dict) else {}
    except Exception:
        return {}


_CONF = _load_conf()
CC_DB = os.path.expanduser(_CONF.get("cc_db") or "~/.cc-switch/cc-switch.db")


def _wb_db():
    for env in (os.environ.get("CC_WB_DB"), _CONF.get("wb_db")):
        if env:
            return os.path.expanduser(env)
    candidates = []
    if os.environ.get("WB_NATIVE_DIR"):
        candidates.append(os.path.join(os.path.expanduser(os.environ["WB_NATIVE_DIR"]), "data", "manager", "manager.db"))
    candidates += [
        os.path.expanduser("~/Library/Application Support/workbuddy-native-data/manager/manager.db"),
        os.path.expanduser("~/workbuddy-claude-setup/workbuddy-native/data/manager/manager.db"),
        os.path.expanduser("~/workbuddy/data/manager/manager.db"),
    ]
    for c in candidates:
        if os.path.exists(c):
            return c
    return candidates[0]


WB_DB = _wb_db()
DEBUG = os.path.expanduser("~/.claude/cc-cost-statusline.last")

_SESS_CANDIDATES = [
    os.path.expanduser("~/Library/Application Support/Claude-3p/claude-code-sessions"),
    os.path.expanduser("~/Library/Application Support/Claude/claude-code-sessions"),
]
SESS_DIR = next((p for p in _SESS_CANDIDATES if os.path.isdir(p)), _SESS_CANDIDATES[0])

USD_CNY = float(_CONF.get("usd_cny") or os.environ.get("CC_USD_CNY") or 7.1)
MAX_VISIBLE = 112  # keep under the input box width so the single line is not clipped

ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


def col(code, text):
    return "\x1b[%sm%s\x1b[0m" % (code, text)


def fmt_credit(v):
    v = float(v or 0)
    if v <= 0:
        return "0"
    if v >= 100:
        return "%.0f" % v
    if v >= 10:
        return "%.1f" % v
    return ("%.2f" % v).rstrip("0").rstrip(".")


def fmt_cny(v):
    v = float(v or 0)
    if v <= 0:
        return "¥0"
    if v < 0.01:
        return "¥%.3f" % v
    if v < 100:
        return "¥%.2f" % v
    return "¥%.0f" % v


def fmt_tok(n):
    n = int(n or 0)
    if n >= 1000000:
        return "%.1fM" % (n / 1000000.0)
    if n >= 1000:
        return "%.0fK" % (n / 1000.0)
    return str(n)


def pretty_model(name):
    """模型展示名：按 '-' 分段，每段首字母大写（deepseek-v4.1-flash → Deepseek-V4.1-Flash）。"""
    return "-".join((p[:1].upper() + p[1:]) if p else p for p in str(name or "").split("-"))


def fmt_pct(hit):
    return ("%.1f" % hit).rstrip("0").rstrip(".")


def _uid_realm_file(uid):
    """新账号还没出现在 request_logs 时，从 auths 凭证文件推 realm（默认 cn）。"""
    try:
        auths = os.path.join(os.path.dirname(os.path.dirname(WB_DB)), "workbuddy2api", "auths")
        for f in glob.glob(os.path.join(auths, "*%s*.json" % str(uid)[:8])):
            with open(f, encoding="utf-8") as fh:
                d = json.load(fh)
            auth = d.get("auth") if isinstance(d.get("auth"), dict) else d
            r = str(d.get("realm") or auth.get("realm") or "").lower()
            if r in ("cn", "global"):
                return r
            dom = str(d.get("domain") or auth.get("domain") or "").lower()
            if dom == "workbuddy.ai" or dom.endswith(".workbuddy.ai"):
                return "global"
    except Exception:
        pass
    return "cn"


def _accounts_realms():
    """已登录账号里有哪些版本（{'cn','global'}）：没有国际版账号就不显示「国际」余额。"""
    out = set()
    try:
        auths = os.path.join(os.path.dirname(os.path.dirname(WB_DB)), "workbuddy2api", "auths")
        for f in glob.glob(os.path.join(auths, "*.json")):
            try:
                with open(f, encoding="utf-8") as fh:
                    d = json.load(fh)
            except Exception:
                continue
            auth = d.get("auth") if isinstance(d.get("auth"), dict) else d
            r = str(d.get("realm") or auth.get("realm") or "").lower()
            if r in ("cn", "global"):
                out.add(r)
                continue
            dom = str(d.get("domain") or auth.get("domain") or "").lower()
            if dom == "workbuddy.ai" or dom.endswith(".workbuddy.ai"):
                out.add("global")
            else:
                out.add("cn")
    except Exception:
        pass
    return out


def ro(db):
    return sqlite3.connect(db, timeout=2.5)


def cli_session(local_sid):
    """Map desktop session id (local_xxx) -> Claude Code session uuid."""
    if not local_sid:
        return ""
    for f in glob.glob(os.path.join(SESS_DIR, "*", "*", "%s.json" % local_sid)):
        try:
            with open(f, "r", encoding="utf-8") as fh:
                meta = json.load(fh)
        except Exception:
            continue
        if meta.get("sessionId") == local_sid and meta.get("cliSessionId"):
            return str(meta["cliSessionId"])
    return local_sid[6:] if local_sid.startswith("local_") else local_sid


def parse_ts(ts):
    if isinstance(ts, (int, float)):
        return ts / 1000.0 if ts > 1e11 else float(ts)
    if isinstance(ts, str):
        try:
            return datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
        except Exception:
            return None
    return None


def last_user_prompt_ts(cli):
    """Timestamp of the latest real user prompt in the session transcript (= start of 本轮)."""
    if not cli:
        return None
    for f in glob.glob(os.path.expanduser("~/.claude/projects/*/%s.jsonl" % cli)):
        try:
            with open(f, "r", encoding="utf-8", errors="replace") as fh:
                lines = fh.readlines()
        except Exception:
            continue
        for ln in reversed(lines):
            try:
                d = json.loads(ln)
            except Exception:
                continue
            if d.get("type") != "user":
                continue
            c = (d.get("message") or {}).get("content")
            ok = False
            if isinstance(c, str):
                ok = bool(c.strip())
            elif isinstance(c, list):
                for b in c:
                    if isinstance(b, dict) and b.get("type") == "text" and str(b.get("text") or "").strip():
                        ok = True
                        break
            if not ok:
                continue
            ts = parse_ts(d.get("timestamp"))
            if ts:
                return ts
    return None


def midnight():
    return int(time.mktime(time.strptime(time.strftime("%Y-%m-%d"), "%Y-%m-%d")))


def _localize(sess_rows, wrows, since=None):
    """Pair cc-switch rows with workbuddy panel rows; returns (n, credit, cost, has_est).

    When workbuddy has no CNY cost for a row (e.g. kimi-k3.1-pro is not in
    workbuddy's pricing.json), fall back to cc-switch's total_cost_usd * USD_CNY
    for that row and mark has_est=True.
    """
    used = set()
    n = 0
    cred = 0.0
    cost = 0.0
    has_est = False
    for (cts, m, inp, outp, cr, cw, usd) in sorted(sess_rows, key=lambda r: r[0]):
        if since is not None and cts < since:
            continue
        want_p = int(inp) + int(cr) + int(cw)
        want_o = int(outp)
        for wr in wrows:
            if wr[0] in used:
                continue
            if abs(int(wr[1]) - int(cts)) > 4:
                continue
            if int(wr[3]) != want_p or int(wr[4]) != want_o:
                continue
            if m and wr[2] and wr[2] != m:
                continue
            used.add(wr[0])
            n += 1
            cred += float(wr[5] or 0)
            wb_c = wr[6]
            if wb_c is not None and float(wb_c) > 0:
                cost += float(wb_c)
            elif float(usd or 0) > 0:
                cost += float(usd) * USD_CNY
                has_est = True
            break
    return (n, cred, cost, has_est) if n else None


ERRS = []


def dwidth(text):
    return sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in text)


LIVE_STATE = os.path.expanduser("~/.claude/cc-cost-statusline.balance.json")
WB_COOKIE = os.path.expanduser("~/.claude/cc-cost-statusline.cookie")


def _refresh_live_credits():
    """Ask the local manager to pull the live Tencent balance when new usage appeared."""
    try:
        con = ro(WB_DB)
        r = con.execute(
            "SELECT COALESCE(MAX(id),0), COALESCE(MAX(ts),0) FROM request_logs"
        ).fetchone()
        con.close()
        max_id = int(r[0] or 0) if r else 0
        max_ts = int(r[1] or 0) if r else 0
    except Exception:
        return
    state = {}
    try:
        with open(LIVE_STATE, "r", encoding="utf-8") as fh:
            st = json.load(fh)
        if isinstance(st, dict):
            state = st
    except Exception:
        pass
    now = time.time()
    last_fetch = float(state.get("fetched_at") or 0)
    # Tencent settles credits ~30-90s after a request: keep polling every 60s
    # while recent usage is settling, otherwise fall back to 10min.
    recent_active = max_ts > 0 and (now - max_ts) < 300
    ttl = 60 if recent_active else 600
    if state.get("max_req_id") == max_id and now - last_fetch < ttl:
        return
    if now - last_fetch < 5:
        return

    raw_url = os.environ.get("WB_MANAGER_URL") or _CONF.get("manager_url") or "http://127.0.0.1:7864"
    u = urlsplit(raw_url)
    host = u.hostname or "127.0.0.1"
    port = u.port or 7864

    def req(method, path, body=None, cookie=None, timeout=4.0):
        conn = http.client.HTTPConnection(host, port, timeout=timeout)
        headers = {"Content-Type": "application/json"}
        if cookie:
            headers["Cookie"] = cookie
        try:
            conn.request(method, path, body=body, headers=headers)
            resp = conn.getresponse()
            data = resp.read()
            sc = resp.getheader("Set-Cookie")
            return resp.status, data, sc
        finally:
            conn.close()

    cookie = ""
    try:
        with open(WB_COOKIE, "r", encoding="utf-8") as fh:
            cookie = fh.read().strip()
    except Exception:
        pass

    def login():
        pw = ""
        for cand in (
            os.environ.get("WB_ADMIN_PASSWORD"),
            _CONF.get("manager_password"),
        ):
            if cand:
                pw = str(cand)
                break
        if not pw:
            try:
                with open(os.path.join(os.path.dirname(WB_DB), "initial-admin-password.txt"), "r", encoding="utf-8") as fh:
                    pw = fh.read().strip()
            except Exception:
                return ""
        if not pw:
            return ""
        body = json.dumps({"username": "admin", "password": pw}).encode("utf-8")
        status, _data, sc = req("POST", "/api/login", body=body, timeout=3.0)
        if status != 200 or not sc:
            return ""
        got = sc.split(";")[0].strip()
        try:
            os.makedirs(os.path.dirname(WB_COOKIE), exist_ok=True)
            with open(WB_COOKIE, "w", encoding="utf-8") as fh:
                fh.write(got)
            os.chmod(WB_COOKIE, 0o600)
        except Exception:
            pass
        return got

    if not cookie:
        cookie = login()
    if not cookie:
        return
    status, _data, sc = req("POST", "/api/accounts/refresh-credits?force=true", body=b"", cookie=cookie)
    if status in (401, 403):
        cookie = login()
        if not cookie:
            return
        status, _data, sc = req("POST", "/api/accounts/refresh-credits?force=true", body=b"", cookie=cookie)
    if status != 200:
        return
    if sc:
        got = sc.split(";")[0].strip()
        if got.startswith("wb_session="):
            try:
                with open(WB_COOKIE, "w", encoding="utf-8") as fh:
                    fh.write(got)
                os.chmod(WB_COOKIE, 0o600)
            except Exception:
                pass
    try:
        with open(LIVE_STATE, "w", encoding="utf-8") as fh:
            json.dump({"fetched_at": int(time.time()), "max_req_id": max_id}, fh)
        os.chmod(LIVE_STATE, 0o600)
    except Exception:
        pass


def main():
    raw = sys.stdin.read()
    try:
        payload = json.loads(raw) if raw.strip() else {}
        if not isinstance(payload, dict):
            payload = {}
    except Exception:
        payload = {}
    local_sid = str(payload.get("session_id") or "")
    pm = payload.get("model") or {}
    model_id = str(pm.get("id") or "")
    model_display = str(pm.get("display_name") or "")

    t0 = midnight()
    try:
        _refresh_live_credits()
    except Exception as e:
        ERRS.append("live:%r" % (e,))
    cli = cli_session(local_sid)
    turn_start = last_user_prompt_ts(cli)

    # ---------- cc-switch: model mapping, session rows, today estimate ----------
    sess_model = ""
    model_hint = ""
    sess_cc = None        # (n, usd, tokens, cache_read)
    sess_rows = []        # (ts, model, in, out, cache_read, cache_creation, usd)
    today_cc = None       # (n, usd)
    today_rows = []       # (ts, model, in, out, cache_read, cache_creation, usd)
    try:
        con = ro(CC_DB)
        cur = con.cursor()
        if model_id:
            r = cur.execute(
                "SELECT model FROM proxy_request_logs WHERE app_type='claude' AND request_model=?"
                " AND model IS NOT NULL AND model<>'' ORDER BY created_at DESC LIMIT 1",
                (model_id,),
            ).fetchone()
            if r:
                model_hint = r[0]
        if cli:
            r = cur.execute(
                "SELECT model FROM proxy_request_logs WHERE app_type='claude' AND session_id=?"
                " AND model IS NOT NULL AND model<>'' ORDER BY created_at DESC LIMIT 1",
                (cli,),
            ).fetchone()
            if r:
                sess_model = r[0]
            r = cur.execute(
                "SELECT COUNT(*), COALESCE(SUM(CAST(total_cost_usd AS REAL)),0),"
                " COALESCE(SUM(input_tokens+output_tokens+cache_read_tokens+cache_creation_tokens),0),"
                " COALESCE(SUM(cache_read_tokens),0) FROM proxy_request_logs"
                " WHERE app_type='claude' AND session_id=?",
                (cli,),
            ).fetchone()
            if r and r[0]:
                sess_cc = (int(r[0]), float(r[1] or 0), int(r[2] or 0), int(r[3] or 0))
                sess_rows = cur.execute(
                    "SELECT created_at, COALESCE(model,''), COALESCE(input_tokens,0),"
                    " COALESCE(output_tokens,0), COALESCE(cache_read_tokens,0),"
                    " COALESCE(cache_creation_tokens,0), COALESCE(CAST(total_cost_usd AS REAL),0)"
                    " FROM proxy_request_logs WHERE app_type='claude' AND session_id=?",
                    (cli,),
                ).fetchall()
        r = cur.execute(
            "SELECT COUNT(*), COALESCE(SUM(CAST(total_cost_usd AS REAL)),0)"
            " FROM proxy_request_logs WHERE app_type='claude' AND created_at>=?",
            (t0,),
        ).fetchone()
        if r and r[0]:
            today_cc = (int(r[0]), float(r[1] or 0))
            today_rows = cur.execute(
                "SELECT created_at, COALESCE(model,''), COALESCE(input_tokens,0),"
                " COALESCE(output_tokens,0), COALESCE(cache_read_tokens,0),"
                " COALESCE(cache_creation_tokens,0), COALESCE(CAST(total_cost_usd AS REAL),0)"
                " FROM proxy_request_logs WHERE app_type='claude' AND created_at>=?",
                (t0,),
            ).fetchall()
        con.close()
    except Exception as e:
        ERRS.append("cc:%r" % (e,))

    # ---------- workbuddy-manager: real credits / CNY / balance ----------
    real = None           # (mapped_model, realm, account) — 真正发往上游的模型
    bal_by_realm = {}     # realm -> credits
    wrows_today = []      # (id, ts, model, prompt_tokens, completion_tokens, credit, cost)
    try:
        con = ro(WB_DB)
        cur = con.cursor()
        wrows_today = cur.execute(
            "SELECT id, ts, COALESCE(model,''), COALESCE(prompt_tokens,0),"
            " COALESCE(completion_tokens,0), COALESCE(credit,0), cost,"
            " COALESCE(cache_hit_tokens,0), COALESCE(cache_miss_tokens,0), COALESCE(cache_write_tokens,0)"
            " FROM request_logs WHERE ts>=? AND (COALESCE(prompt_tokens,0)+COALESCE(completion_tokens,0))>0"
            " ORDER BY ts",
            (t0,),
        ).fetchall()
        if sess_rows:
            lo = int(min(r[0] for r in sess_rows)) - 5
            hi = int(max(r[0] for r in sess_rows)) + 30
            # 本会话最后一次请求：找对应 request_logs 行的 mapped_model（含模型映射 / global: 路由结果）
            last_s = max(sess_rows, key=lambda r: r[0])
            row = cur.execute(
                "SELECT COALESCE(mapped_model,''), COALESCE(realm,''), COALESCE(account,'')"
                " FROM request_logs WHERE model=? AND ts BETWEEN ? AND ? AND status=200"
                " ORDER BY ts DESC LIMIT 1",
                (str(last_s[1]), int(last_s[0]) - 5, hi),
            ).fetchone()
            if row:
                real = row
        # uid 前 8 位 -> realm（由 request_logs 的 account 形如 '昵称(uid8)' 推断）
        uid_realm = {}
        for acc, rlm in cur.execute(
            "SELECT COALESCE(account,''), COALESCE(realm,'') FROM request_logs"
            " WHERE COALESCE(account,'')<>'' ORDER BY ts DESC LIMIT 500"
        ).fetchall():
            if rlm not in ("cn", "global"):
                continue
            m = re.search(r"\(([0-9a-fA-F]{8})\)", acc)
            if m:
                uid_realm[m.group(1).lower()] = rlm
        r = cur.execute("SELECT value FROM settings WHERE key='credits_snapshot'").fetchone()
        if r and r[0]:
            snap = json.loads(r[0])
            if isinstance(snap, str):
                snap = json.loads(snap)
            if isinstance(snap, dict):
                for uid, ent in snap.items():
                    if not isinstance(ent, dict):
                        continue
                    cr = ent.get("credits")
                    if not isinstance(cr, (int, float)):
                        continue
                    rlm = uid_realm.get(str(uid)[:8].lower()) or _uid_realm_file(uid)
                    bal_by_realm[rlm] = bal_by_realm.get(rlm, 0.0) + float(cr)
        con.close()
    except Exception as e:
        ERRS.append("wb:%r" % (e,))

    # ---------- 今日：本会话（该 cli session）今天的真实花费 ----------
    # request_logs 没有 session_id，只能靠 cc-switch 的 proxy_request_logs 做会话归属；
    # 没装 cc-switch（直连）时退化为网关今日合计（所有客户端/会话之和）。
    today_cost = None
    if not any(e.startswith("cc:") for e in ERRS):
        sess_today = [r for r in sess_rows if r[0] >= t0]
        if sess_today and wrows_today:
            tw = _localize(sess_today, wrows_today)
            today_cost = tw[2] if tw else sum(float(r[6] or 0) * USD_CNY for r in sess_today)
        elif sess_today:
            today_cost = sum(float(r[6] or 0) * USD_CNY for r in sess_today)
        else:
            today_cost = 0.0
    elif wrows_today:
        today_cost = sum(float(r[6] or 0) for r in wrows_today)
    elif today_cc:
        today_cost = today_cc[1] * USD_CNY

    # ---------- 本轮：最近一次用户提问（turn_start）之后的真实花费（本会话） ----------
    turn_cost = None
    if turn_start is not None:
        tt = int(turn_start)
        if sess_rows:
            tw = _localize(sess_rows, wrows_today, since=tt) if wrows_today else None
            if tw:
                turn_cost = tw[2]
            else:
                st = [r for r in sess_rows if r[0] >= tt]
                turn_cost = sum(float(r[6] or 0) * USD_CNY for r in st)
        elif wrows_today:
            turn_cost = sum(float(r[6] or 0) for r in wrows_today if r[1] >= tt)
        elif today_rows:
            turn_cost = sum(float(r[6] or 0) * USD_CNY for r in today_rows if r[0] >= tt)

    # ---------- 缓存命中率：本会话 cache_read / (input + cache_read + cache_write) ----------
    cache_rate = None
    if sess_rows:
        tot_in = sum(int(r[2] or 0) for r in sess_rows)
        tot_cr = sum(int(r[4] or 0) for r in sess_rows)
        tot_cw = sum(int(r[5] or 0) for r in sess_rows)
        denom = tot_in + tot_cr + tot_cw
        if denom > 0:
            cache_rate = 100.0 * tot_cr / denom
    elif wrows_today and len(wrows_today[0]) >= 10:
        # 直连（无 cc-switch）：用面板今日的 cache_hit / miss / write 汇总
        tot_hit = sum(int(r[7] or 0) for r in wrows_today)
        denom = tot_hit + sum(int(r[8] or 0) for r in wrows_today) + sum(int(r[9] or 0) for r in wrows_today)
        if denom > 0:
            cache_rate = 100.0 * tot_hit / denom

    # ---------- compose ----------
    model_name = ""
    if real:
        rm, rr, _ra = real
        cur_realm = rr if rr in ("cn", "global") else ("global" if str(rm).lower().startswith("global:") else "cn")
        model_name = str(rm or "").strip()
    else:
        model_name = str(model_hint or sess_model or model_display or model_id or "未知模型").strip()
        cur_realm = ""
    for pre, rlm in (("global:", "global"), ("cn:", "cn")):
        if model_name.lower().startswith(pre):
            model_name = model_name[len(pre):]
            cur_realm = cur_realm or rlm
            break

    # New, unused conversation: show nothing at all.
    if local_sid and not sess_rows and not any(e.startswith("cc:") for e in ERRS):
        print("")
        return

    def p_cny(v, est=False):
        # 用户要求去掉估算前缀 ~
        return col("93", fmt_cny(v))

    parts = [col("94", pretty_model(model_name))]

    # 今日（本会话今日；无 cc-switch 的直连模式为网关今日合计）
    if today_cost is not None:
        parts.append("今日 " + p_cny(today_cost))

    # 本轮
    if turn_cost is not None:
        parts.append("本轮 " + p_cny(turn_cost))

    # 缓存命中率（本会话）
    if cache_rate is not None:
        parts.append(col("96", "缓存命中 " + fmt_pct(cache_rate) + "%"))

    # 积分（国内 / 国际分开；没登录国际版账号就不显示「国际」及其分隔符）
    acct_realms = _accounts_realms()
    realms = acct_realms if acct_realms else set(bal_by_realm.keys())
    bal = []
    if "cn" in realms:
        bal.append(col("92", "国内 " + fmt_credit(bal_by_realm.get("cn", 0))))
    if "global" in realms:
        bal.append(col("92", "国际 " + fmt_credit(bal_by_realm.get("global", 0))))
    if bal:
        # 「积分」标签不染色（与「今日」「本轮」「缓存命中」一致），只给后面的数值上绿色
        parts.append("积分 " + " · ".join(bal))

    line = " │ ".join(parts)
    if dwidth(ANSI_RE.sub("", line)) > MAX_VISIBLE:
        line = ANSI_RE.sub("", line)[:MAX_VISIBLE - 1] + "…"
    try:
        with open(DEBUG, "w") as f:
            f.write("%s %s\n=> %s\nERR %s\n" % (
                time.strftime("%Y-%m-%d %H:%M:%S"), raw.strip()[:400],
                ANSI_RE.sub("", line), "; ".join(ERRS)))
    except Exception:
        pass
    print(line)


if __name__ == "__main__":
    main()
