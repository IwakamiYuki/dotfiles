"""tmux-agent-web のテスト。

実行: cd tmux/tests && PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v

結合テストは専用ソケット（tmux -S <一時ファイル>）の別 tmux サーバーだけを使う。
普段使っている tmux のサーバーには触れない（kill-server も、その一時ソケットを明示して呼ぶ）。
"""

import http.client
import importlib.machinery
import importlib.util
import json
import os
import shutil
import socket
import ssl
import stat
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "tmux-agent-web"
_loader = importlib.machinery.SourceFileLoader("tmux_agent_web", str(SCRIPT))
_spec = importlib.util.spec_from_loader("tmux_agent_web", _loader)
aw = importlib.util.module_from_spec(_spec)
sys.modules["tmux_agent_web"] = aw  # dataclass が型注釈を解決するのに必要
_loader.exec_module(aw)


def pane(**kw):
    base = dict(
        session="default", window_id="@1", window=1, index=0, pane_id="%1", pid=100,
        sidebar=False, window_active=True, active=False, window_name="w",
        origin_window=None, origin_name="", origin_index=None, slot=False,
        command="zsh", cols=100, rows=30, path="/work/repo",
    )
    base.update(kw)
    return aw.Pane(**base)


GIT = lambda cwd: aw.GitInfo(repo_key="/work/repo", repo="repo", worktree=cwd, branch="main")  # noqa: E731


class ParseTest(unittest.TestCase):
    def test_parse_panes_reads_fields_and_keeps_pipe_in_path(self):
        line = "default|@1|2|1|%26|99175||1|1|name|||||2.1.295|514|137|/tmp/a|b"
        # sidebar, origin_*, slot は空。最後の path に '|' が入っていても壊れない
        panes = aw.parse_panes(line + "\n\n")
        self.assertEqual(len(panes), 1)
        p = panes[0]
        self.assertEqual((p.session, p.window, p.index, p.pane_id, p.pid), ("default", 2, 1, "%26", 99175))
        self.assertEqual((p.cols, p.rows, p.command), (514, 137, "2.1.295"))
        self.assertEqual(p.path, "/tmp/a|b")
        self.assertFalse(p.sidebar)
        self.assertIsNone(p.origin_window)

    def test_parse_panes_reads_cockpit_origin(self):
        line = "default|@3|9|0|%5|200|1|1|1|cockpit|4|origin|2|%7|zsh|80|24|/x"
        p = aw.parse_panes(line)[0]
        self.assertTrue(p.sidebar)
        self.assertEqual((p.origin_window, p.origin_name, p.origin_index), (4, "origin", 2))
        self.assertTrue(p.slot)

    def test_parse_panes_skips_malformed_lines(self):
        self.assertEqual(aw.parse_panes("garbage\nfoo|bar"), [])

    def test_parse_ps(self):
        procs = aw.parse_ps("  10     1 /sbin/launchd\n 20 10 node /opt/x/codex --flag\nbad line\n")
        self.assertEqual(procs[20], (10, "node /opt/x/codex --flag"))
        self.assertNotIn("bad", procs)


class DetectTest(unittest.TestCase):
    def setUp(self):
        self.panes = [
            pane(pane_id="%1", pid=100, window=1, index=0),
            pane(pane_id="%2", pid=200, window=1, index=1),
            pane(pane_id="%3", pid=300, window=2, index=0, sidebar=True),
            pane(pane_id="%4", pid=400, window=2, index=1, slot=True),
        ]
        self.procs = {
            100: (1, "-zsh"),
            110: (100, "claude"),
            200: (1, "-zsh"),
            210: (200, "node /opt/homebrew/bin/codex"),
            300: (1, "bash tmux-agent-sidebar"),
            310: (300, "claude"),  # sidebar の下の process は拾わない
        }

    def agents(self, claude, alerts=None, **kw):
        return aw.build_agents(
            self.panes, self.procs, claude, alerts or {}, now=1000,
            title_of=kw.get("title_of", lambda sid: ""), meta_of=kw.get("meta_of", lambda pid: (None, "")),
            git_of=GIT,
        )

    def test_pane_of_walks_up_ancestors(self):
        by_pid = {100: self.panes[0]}
        self.assertEqual(aw.pane_of(110, by_pid, self.procs).pane_id, "%1")
        self.assertIsNone(aw.pane_of(999, by_pid, self.procs))

    def test_claude_and_codex_are_mapped_to_panes(self):
        out = self.agents([{"pid": 110, "status": "busy", "cwd": "/work/repo", "name": "n", "sessionId": "s"}])
        by_type = {a["type"]: a for a in out}
        self.assertEqual(by_type["Claude"]["pane"], "%1")
        self.assertEqual(by_type["Claude"]["status"], "working")
        self.assertEqual(by_type["Claude"]["sessionId"], "s")  # 予定表の作業のクリックが、動いているセッションを探すのに使う
        self.assertEqual(by_type["Codex"]["pane"], "%2")
        self.assertEqual(by_type["Codex"]["status"], "unknown")

    # --- Codex のスレッド(状態・名前・モデル)。pane とは cwd で一意に対応するときだけ使う ---

    def thread(self, cwd="/work/repo", status="idle", flags="", name="設計書の確認", since=900):
        return {"id": "t", "cwd": cwd, "status": status, "flags": flags, "name": name, "model": "gpt-6-astra",
                "effort": "low", "since": since}

    def codex_agent(self, threads, panes=None, procs=None, pane_titles=None):
        out = aw.build_agents(
            panes or self.panes, procs or self.procs, [], {}, now=1000, title_of=lambda sid: "",
            meta_of=lambda pid: (None, ""), git_of=GIT, codex_threads=threads, pane_titles=pane_titles,
        )
        return [a for a in out if a["type"] == "Codex"]

    def two_codex_panes(self):
        """同じ cwd の Codex が 2 つ(%2 と %5)。"""
        panes = self.panes + [pane(pane_id="%5", pid=500, window=3, index=0)]
        procs = {**self.procs, 500: (1, "-zsh"), 510: (500, "codex")}
        return panes, procs

    def test_codex_は_スレッドが一意なら_状態と名前とモデルが付く(self):
        (a,) = self.codex_agent([self.thread()])
        self.assertEqual((a["status"], a["name"], a["detail"], a["elapsed"]), ("idle", "設計書の確認", "gpt-6-astra low", 100))

    def test_codex_再起動用に_プロセスの_pid_とスレッド_ID_を持つ(self):
        (a,) = self.codex_agent([self.thread()])
        self.assertEqual((a["pid"], a["threadId"]), (210, "t"))  # スレッドが決まらなければ空
        (a,) = self.codex_agent([self.thread(cwd="/elsewhere")])
        self.assertEqual(a["threadId"], "")

    def test_codex_のセッション_ID_は_スレッド_ID(self):
        (a,) = self.codex_agent([self.thread()])
        self.assertEqual(a["sessionId"], "t")
        (a,) = self.codex_agent([self.thread(cwd="/elsewhere")])
        self.assertEqual(a["sessionId"], "")

    def test_codex_作業中と待ちの状態(self):
        (a,) = self.codex_agent([self.thread(status="active")])
        self.assertEqual((a["status"], a["detail"]), ("working", "gpt-6-astra low"))
        (a,) = self.codex_agent([self.thread(status="active", flags="waitingOnApproval")])
        self.assertEqual((a["status"], a["detail"]), ("waiting", "approval"))
        (a,) = self.codex_agent([self.thread(status="active", flags="waitingOnUserInput")])
        self.assertEqual((a["status"], a["detail"]), ("waiting", "input"))

    def test_codex_ロードされていないスレッドは_unknown(self):
        (a,) = self.codex_agent([self.thread(status="notLoaded")])
        self.assertEqual(a["status"], "unknown")
        self.assertIsNone(a["elapsed"])

    def test_codex_スレッドが無い_cwd_が違う_なら_unknown(self):
        for threads in (None, [], [self.thread(cwd="/elsewhere")]):
            (a,) = self.codex_agent(threads)
            self.assertEqual(a["status"], "unknown", threads)

    def test_codex_同じ_cwd_に複数あれば_推測せず_unknown(self):
        # スレッドが 2 つ
        (a,) = self.codex_agent([self.thread(name="一つ目"), self.thread(name="二つ目")])
        self.assertEqual((a["status"], a["name"]), ("unknown", "repo"))
        # pane が 2 つ(同じ cwd)でスレッドが 1 つ
        panes = self.panes + [pane(pane_id="%5", pid=500, window=3, index=0)]
        procs = {**self.procs, 500: (1, "-zsh"), 510: (500, "codex")}
        out = self.codex_agent([self.thread()], panes, procs)
        self.assertEqual(len(out), 2)
        self.assertEqual({a["status"] for a in out}, {"unknown"})

    # 同じ cwd に複数あっても、pane のタイトル(Codex の TUI は「スレッド名 | ディレクトリ」にする)で見分けられる

    def test_codex_同じ_cwd_でも_pane_のタイトルで見分ける(self):
        panes, procs = self.two_codex_panes()
        threads = [self.thread(name="一つ目", status="active", flags="waitingOnApproval"), self.thread(name="二つ目")]
        # 表示の順(%2, %5)とスレッドの順が逆のタイトル
        titles = {"%2": "二つ目 | repo...", "%5": "一つ目 | repo..."}
        by_pane = {a["pane"]: a for a in self.codex_agent(threads, panes, procs, titles)}
        self.assertEqual((by_pane["%5"]["name"], by_pane["%5"]["status"]), ("一つ目", "waiting"))
        self.assertEqual((by_pane["%2"]["name"], by_pane["%2"]["status"]), ("二つ目", "idle"))

    def test_codex_pane_が_1_つでスレッドが複数でも_タイトルが一致すれば使う(self):
        threads = [self.thread(name="一つ目"), self.thread(name="別のスレッド", status="active")]
        (a,) = self.codex_agent(threads, pane_titles={"%2": "別のスレッド | repo..."})
        self.assertEqual((a["name"], a["status"]), ("別のスレッド", "working"))

    def test_codex_タイトルで決まらなければ_unknown(self):
        panes, procs = self.two_codex_panes()
        threads = [self.thread(name="同名"), self.thread(name="別名")]
        for titles in (
            {"%2": "同名 | repo...", "%5": "同名 | repo..."},  # 同じタイトルの pane が複数
            {"%2": "codex", "%5": "zsh"},  # 「名前 | ディレクトリ」の形ではない
            {"%2": "存在しない名前 | repo...", "%5": "別の名前 | repo..."},  # 一致するスレッドが無い
            None,
        ):
            out = self.codex_agent(threads, panes, procs, titles)
            self.assertEqual({a["status"] for a in out}, {"unknown"}, titles)

    def test_pane_のタイトルの出力を読む(self):
        titles = aw.parse_pane_titles("%1|設計書 | repo...\n%2|zsh\nbad\n")
        self.assertEqual(titles, {"%1": "設計書 | repo...", "%2": "zsh"})
        self.assertEqual(aw.codex_title_name("設計書 | repo..."), "設計書")
        self.assertEqual(aw.codex_title_name("zsh"), "")

    def test_codex_スレッドの出力を読む(self):
        text = "X|t1|/work/repo/|active|waitingOnApproval|a b|gpt|high|1790000000|1790000001\nbad\nX|short\n"
        threads = aw.parse_codex_threads(text)
        self.assertEqual(len(threads), 1)
        self.assertEqual((threads[0]["cwd"], threads[0]["flags"], threads[0]["since"]), ("/work/repo", "waitingOnApproval", 1790000000))

    def test_sidebar_panes_are_not_agents(self):
        out = self.agents([{"pid": 310, "status": "idle", "cwd": "/w", "name": "", "sessionId": ""}])
        self.assertNotIn("%3", [a["pane"] for a in out])

    def test_status_mapping(self):
        f = aw.claude_status
        self.assertEqual(f("busy", False), "working")
        self.assertEqual(f("waiting", False), "waiting")
        self.assertEqual(f("idle", False), "idle")
        self.assertEqual(f("idle", True), "done")
        self.assertEqual(f("???", False), "unknown")

    def test_done_comes_from_alerting_parent_pid(self):
        # 状態ファイルは claude の親 pid(シェル) をキーにする（sidebar と同じ）
        out = self.agents([{"pid": 110, "status": "idle", "cwd": "/w", "name": "", "sessionId": ""}], {100: True})
        self.assertEqual([a["status"] for a in out if a["type"] == "Claude"], ["done"])

    def test_name_falls_back_to_title_then_session_name_then_project(self):
        c = {"pid": 110, "status": "idle", "cwd": "/work/proj", "name": "sess", "sessionId": "abc"}
        titled = self.agents([c], title_of=lambda sid: "会話タイトル")
        self.assertEqual(titled[0]["name"], "会話タイトル")
        named = self.agents([c], meta_of=lambda pid: (None, "user"))
        self.assertEqual(named[0]["name"], "sess")
        derived = self.agents([c], meta_of=lambda pid: (None, "derived"))
        self.assertEqual(derived[0]["name"], "proj")

    def test_elapsed_uses_status_updated_at(self):
        c = {"pid": 110, "status": "busy", "cwd": "/w", "name": "", "sessionId": ""}
        out = self.agents([c], meta_of=lambda pid: (990_000, ""))
        self.assertEqual(out[0]["elapsed"], 10)

    def test_ordering_groups_by_repo_then_window_and_uses_cockpit_origin(self):
        panes = [
            pane(pane_id="%1", pid=100, window=5, index=0),
            pane(pane_id="%2", pid=200, window=1, index=0),
            # cockpit 内(window 9)に入っているが、元は window 2
            pane(pane_id="%3", pid=300, window=9, index=0, origin_window=2, origin_index=0),
        ]
        procs = {p.pid + 1: (p.pid, "claude") for p in panes}
        procs.update({p.pid: (1, "zsh") for p in panes})
        repos = {"/a": ("/r/a", "a"), "/b": ("/r/b", "b")}

        def git_of(cwd):
            key, name = repos[cwd]
            return aw.GitInfo(repo_key=key, repo=name, worktree=cwd, branch="")

        claude = [
            {"pid": 101, "status": "idle", "cwd": "/a", "name": "", "sessionId": ""},  # window 5 / repo a
            {"pid": 201, "status": "idle", "cwd": "/b", "name": "", "sessionId": ""},  # window 1 / repo b
            {"pid": 301, "status": "idle", "cwd": "/a", "name": "", "sessionId": ""},  # 元 window 2 / repo a
        ]
        out = aw.build_agents(panes, procs, claude, {}, now=0, title_of=lambda s: "",
                              meta_of=lambda p: (None, ""), git_of=git_of)
        # repo b が最も若い window(1) → 先。repo a の中は元の window 順(2 → 5)
        self.assertEqual([a["pane"] for a in out], ["%2", "%3", "%1"])


class TitleTest(unittest.TestCase):
    def test_title_priority_and_ai_title_from_transcript(self):
        with tempfile.TemporaryDirectory() as d:
            titles, projects = Path(d, "titles"), Path(d, "projects", "p1")
            titles.mkdir()
            projects.mkdir(parents=True)
            sid = "0123abcd-0000-4000-8000-000000000001"
            cfg = aw.Config(title_dir=str(titles), projects_dir=str(Path(d, "projects")))
            res = aw.TitleResolver(cfg)
            self.assertEqual(res.title_of(sid), "")
            Path(projects, f"{sid}.jsonl").write_text(
                '{"type":"user"}\n{"type":"ai-title","aiTitle":"古いタイトル"}\n{"type":"ai-title","aiTitle":"新しいタイトル"}\n'
            )
            res = aw.TitleResolver(cfg)
            self.assertEqual(res.title_of(sid), "新しいタイトル")
            Path(titles, f"claude-title-{sid}.txt").write_text("statusline のタイトル\n")
            res = aw.TitleResolver(cfg)
            self.assertEqual(res.title_of(sid), "statusline のタイトル")

    def test_title_of_rejects_unsafe_session_id(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "claude-title-x.txt").write_text("secret")
            res = aw.TitleResolver(aw.Config(title_dir=d, projects_dir=d))
            self.assertEqual(res.title_of("../x"), "")


class SecurityTest(unittest.TestCase):
    def test_bind_address_accepts_only_specific_private_ipv4(self):
        ok = aw.validate_bind_host
        for host in ("192.168.11.10", "10.0.0.5", "172.16.3.4", "127.0.0.1", "100.101.102.103", "169.254.1.1"):
            self.assertIsNone(ok(host), host)
        for host in ("0.0.0.0", "::", "::1", "8.8.8.8", "203.0.113.5", "example.com", "", "192.168.11.0/24"):
            self.assertIsNotNone(ok(host), host)

    def test_client_ip_allowlist(self):
        ok = aw.client_ip_allowed
        for ip in ("192.168.1.2", "10.1.2.3", "127.0.0.1", "100.64.0.9", "::ffff:192.168.1.2", "fe80::1"):
            self.assertTrue(ok(ip), ip)
        for ip in ("8.8.8.8", "203.0.113.9", "::ffff:8.8.8.8", "2001:db8::1", "bogus"):
            self.assertFalse(ok(ip), ip)

    def test_host_header_must_be_an_allowed_name(self):
        allowed = frozenset({"192.168.11.10", "localhost", "ca-1.local"})
        self.assertTrue(aw.host_allowed("192.168.11.10:8765", allowed))
        self.assertTrue(aw.host_allowed("CA-1.local:8765", allowed))
        self.assertTrue(aw.host_allowed("localhost", allowed))
        for bad in (None, "", "evil.example.com", "evil.example.com:8765", "192.168.11.11:8765", "[::1]:8765"):
            self.assertFalse(aw.host_allowed(bad, allowed), bad)

    def test_origin_must_match_host(self):
        self.assertTrue(aw.origin_ok("http://192.168.11.10:8765", "192.168.11.10:8765"))
        self.assertFalse(aw.origin_ok("http://evil.example.com", "192.168.11.10:8765"))
        self.assertFalse(aw.origin_ok("https://192.168.11.10:8765", "192.168.11.10:8765"))
        self.assertFalse(aw.origin_ok("null", "192.168.11.10:8765"))

    def test_token_compare_and_sessions(self):
        auth = aw.Auth("secret-token-0123456789")
        self.assertTrue(auth.check_token("secret-token-0123456789"))
        self.assertFalse(auth.check_token("secret-token-012345678"))
        self.assertFalse(auth.check_token(""))
        self.assertFalse(auth.check_token(None))
        sid = auth.new_session()
        self.assertTrue(auth.valid_session(sid))
        self.assertFalse(auth.valid_session("nope"))
        self.assertFalse(auth.valid_session(None))

    def test_session_expires(self):
        auth = aw.Auth("secret-token-0123456789", session_ttl=-1)
        self.assertFalse(auth.valid_session(auth.new_session()))

    def test_rate_limiter_blocks_after_repeated_failures_and_resets(self):
        rl = aw.RateLimiter(max_failures=3)
        for _ in range(2):
            rl.fail("1.2.3.4")
        self.assertEqual(rl.blocked("1.2.3.4"), 0)
        rl.fail("1.2.3.4")
        self.assertGreater(rl.blocked("1.2.3.4"), 0)
        self.assertEqual(rl.blocked("5.6.7.8"), 0)
        rl.reset("1.2.3.4")
        self.assertEqual(rl.blocked("1.2.3.4"), 0)

    def test_key_whitelist(self):
        self.assertEqual(aw.tmux_key("Enter"), ("Enter", False))
        self.assertEqual(aw.tmux_key("C-c"), ("C-c", False))
        self.assertEqual(aw.tmux_key("y"), ("y", True))
        self.assertEqual(aw.tmux_key("1"), ("1", True))
        self.assertEqual(aw.tmux_key("/"), ("/", True))  # Claude Code のスラッシュコマンドのメニューを開く
        for bad in ("rm", "C-x", "; kill-server", "", "ab", None, 5, "-l"):
            self.assertIsNone(aw.tmux_key(bad), bad)

    def test_pane_number_validation(self):
        self.assertEqual(aw.pane_number("26"), 26)
        self.assertEqual(aw.pane_number(26), 26)
        for bad in ("", "-1", "%26", "1;2", "x", None, True, 10**9, "1 "):
            self.assertIsNone(aw.pane_number(bad), bad)

    def test_token_min_length(self):
        self.assertIsNotNone(aw.validate_token("short"))
        self.assertIsNone(aw.validate_token("x" * 20))


def http_call(port, method, path, body=None, cookie=None, host=None, origin=True, xrw=True, context=None):
    """ブラウザ相当のリクエストを送り、(status, JSON, response) を返す。context を渡すと HTTPS で繋ぐ。"""
    if context is not None:
        conn = http.client.HTTPSConnection("127.0.0.1", port, timeout=10, context=context)
    else:
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    headers = {"Host": host or f"127.0.0.1:{port}"}
    if body is not None:
        headers["Content-Type"] = "application/json"
    if method == "POST":
        if origin is True:
            headers["Origin"] = f"{'https' if context is not None else 'http'}://{headers['Host']}"
        elif origin:
            headers["Origin"] = origin
        if xrw:
            headers["X-Requested-With"] = "tmux-agent-web"
    if cookie:
        headers["Cookie"] = cookie
    conn.request(method, path, json.dumps(body) if body is not None else None, headers)
    res = conn.getresponse()
    raw = res.read()
    conn.close()
    try:
        data = json.loads(raw) if raw else None
    except ValueError:
        data = raw
    return res.status, data, res


@unittest.skipUnless(shutil.which("tmux"), "tmux が必要")
class ServerIntegrationTest(unittest.TestCase):
    """専用ソケットの別 tmux サーバー + 偽の claude で、HTTP の入口から出口までを通す。"""

    TOKEN = "integration-token-0123456789"

    @classmethod
    def tmux(cls, *args):
        return subprocess.run(["tmux", "-S", cls.sock, *args], capture_output=True, text=True, check=True).stdout

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="taw-")
        cls.sock = os.path.join(cls.tmp, "sock")
        env = {k: v for k, v in os.environ.items() if k != "TMUX"}
        subprocess.run(["tmux", "-S", cls.sock, "-f", "/dev/null", "new-session", "-d", "-s", "t",
                        "-x", "100", "-y", "30", "cat"], check=True, env=env)
        cls.tmux("split-window", "-t", "t", "cat")  # 2 つ目の pane（Agent ではない）
        # 「新規に Agent を起動」のテスト用: 新しい pane のシェルを固定し、起動コマンドは echo に差し替える（本物の Claude / Codex は起動しない）
        cls.tmux("set-option", "-g", "default-shell", "/bin/sh")
        cls.tmux("set-option", "-g", "@agent_sidebar_claude_cmd", "echo STARTED-claude")
        cls.tmux("set-option", "-g", "@agent_sidebar_codex_cmd", "echo STARTED-codex")
        panes = cls.tmux("list-panes", "-t", "t", "-F", "#{pane_id} #{pane_pid}").split("\n")
        (cls.agent_pane, cls.agent_pid), (cls.other_pane, _) = [p.split() for p in panes if p][:2]
        fake = Path(cls.tmp, "claude")
        fake.write_text("#!/bin/sh\n" + "cat <<'EOF'\n" + json.dumps([
            {"pid": int(cls.agent_pid), "status": "waiting", "waitingFor": "permission", "cwd": cls.tmp,
             "name": "fake", "sessionId": "0123abcd-0000-4000-8000-0000000000aa"}]) + "\nEOF\n")
        fake.chmod(fake.stat().st_mode | stat.S_IXUSR)
        cls.cfg = aw.Config(
            tmux_socket=cls.sock, claude_bin=str(fake), sessions_dir=cls.tmp, projects_dir=cls.tmp,
            alert_state=os.path.join(cls.tmp, "none"), title_dir=cls.tmp, token=cls.TOKEN, quiet=True,
            codex_threads_bin="",  # 本物の Codex のデーモンへは問い合わせない
        )
        cls.start_server(read_only=False)

    @classmethod
    def start_server(cls, read_only):
        cls.cfg.read_only = read_only
        cls.srv = aw.make_server("127.0.0.1", 0, cls.cfg, frozenset({"127.0.0.1", "localhost"}))
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def stop_server(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    @classmethod
    def tearDownClass(cls):
        cls.stop_server()
        subprocess.run(["tmux", "-S", cls.sock, "kill-server"], capture_output=True)  # 一時ソケットのサーバーだけ
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def request(self, method, path, body=None, cookie=None, host=None, origin=True, xrw=True):
        return http_call(self.port, method, path, body, cookie, host, origin, xrw)

    def login(self):
        status, _, res = self.request("POST", "/api/login", {"token": self.TOKEN})
        self.assertEqual(status, 204)
        return res.getheader("Set-Cookie").split(";")[0]

    def pane_id(self, pane):
        return int(pane.lstrip("%"))

    def capture(self, cookie, pane=None):
        pane = pane or self.agent_pane
        return self.request("GET", f"/api/pane?id={self.pane_id(pane)}", cookie=cookie)

    def test_healthz_and_static_need_no_login_and_carry_security_headers(self):
        status, data, _ = self.request("GET", "/healthz")
        self.assertEqual((status, data["ok"]), (200, True))
        status, _, res = self.request("GET", "/")
        self.assertEqual(status, 200)
        csp = res.getheader("Content-Security-Policy")
        self.assertIn("default-src 'none'", csp)
        # manifest の取得は manifest-src で制御され、未指定だと default-src 'none' に従って Chrome 自身に止められる
        # （そうなると「アプリをインストール」が出ない）。実機のログで、manifest が一度も取得されなかったことで発覚した
        self.assertIn("manifest-src 'self'", csp)
        self.assertIn("worker-src 'self'", csp)  # Service Worker（child-src → script-src の fallback に頼らず明示）
        self.assertEqual(res.getheader("Cache-Control"), "no-store")
        self.assertEqual(res.getheader("X-Content-Type-Options"), "nosniff")

    def test_manifest_and_icons_are_served_without_login(self):
        status, manifest, res = self.request("GET", "/manifest.webmanifest")
        self.assertEqual(status, 200)
        self.assertEqual(res.getheader("Content-Type"), "application/manifest+json")
        self.assertEqual((manifest["start_url"], manifest["display"]), ("/", "standalone"))
        self.assertTrue(manifest["name"] and manifest["short_name"])
        by_purpose = {}
        for icon in manifest["icons"]:
            by_purpose.setdefault(icon["purpose"], set()).add(icon["sizes"])
            status, png, res = self.request("GET", icon["src"])
            self.assertEqual(status, 200, icon["src"])
            self.assertEqual(res.getheader("Content-Type"), "image/png")
            width, height = struct.unpack(">II", png[16:24])  # PNG の IHDR（幅・高さ）
            self.assertEqual(f"{width}x{height}", icon["sizes"], icon["src"])
        # Chrome の installability の最低条件(192 と 512)と、Android のホーム画面向けの maskable
        self.assertTrue({"192x192", "512x512"} <= by_purpose["any"])
        self.assertIn("512x512", by_purpose["maskable"])

    def test_index_links_manifest_and_touch_icons(self):
        status, html, _ = self.request("GET", "/")
        self.assertEqual(status, 200)
        text = html.decode()
        for needle in ('rel="manifest"', 'rel="apple-touch-icon"', 'rel="icon"', 'name="theme-color"', "apple-mobile-web-app-title"):
            self.assertIn(needle, text)
        # Android の Chrome は、ソフトキーボードが画面に重なるだけでページが縮まず、入力欄が隠れる。縮めるよう宣言する
        self.assertIn("interactive-widget=resizes-content", text)
        status, css, _ = self.request("GET", "/app.css")
        self.assertIn("var(--vvh", css.decode())  # 縮まない端末（iOS Safari）用に visual viewport の高さを使う
        status, png, res = self.request("GET", "/apple-touch-icon.png")
        self.assertEqual((status, struct.unpack(">II", png[16:24])), (200, (180, 180)))
        self.assertEqual(self.request("GET", "/favicon.ico")[2].getheader("Content-Type"), "image/png")

    def test_service_worker_is_javascript_and_never_caches(self):
        status, body, res = self.request("GET", "/sw.js")
        self.assertEqual(status, 200)
        self.assertEqual(res.getheader("Content-Type"), "text/javascript; charset=utf-8")
        text = body.decode()
        self.assertIn("fetch", text)
        self.assertNotIn("caches", text)  # 画面や API の応答を端末に溜めない（認証済みの内容を残さない）

    def test_api_requires_login(self):
        self.assertEqual(self.request("GET", "/api/agents")[0], 401)
        self.assertEqual(self.request("GET", "/api/agents", cookie="tmux_agent_web=bogus")[0], 401)
        self.assertEqual(self.request("GET", f"/api/pane?id={self.pane_id(self.agent_pane)}")[0], 401)

    def test_login_cookie_is_httponly_samesite_strict(self):
        _, _, res = self.request("POST", "/api/login", {"token": self.TOKEN})
        cookie = res.getheader("Set-Cookie")
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Strict", cookie)
        self.assertNotIn(self.TOKEN, cookie)

    def test_rejects_unexpected_host_origin_and_missing_csrf_header(self):
        body = {"token": self.TOKEN}
        self.assertEqual(self.request("POST", "/api/login", body, host="evil.example.com")[0], 403)
        self.assertEqual(self.request("GET", "/api/agents", host="evil.example.com")[0], 403)
        self.assertEqual(self.request("POST", "/api/login", body, origin="http://evil.example.com")[0], 403)
        self.assertEqual(self.request("POST", "/api/login", body, origin=False)[0], 403)
        self.assertEqual(self.request("POST", "/api/login", body, xrw=False)[0], 403)

    def test_agents_lists_detected_agent_only(self):
        cookie = self.login()
        status, data, _ = self.request("GET", "/api/agents", cookie=cookie)
        self.assertEqual(status, 200)
        self.assertEqual([a["pane"] for a in data["agents"]], [self.agent_pane])
        agent = data["agents"][0]
        self.assertEqual((agent["type"], agent["status"], agent["detail"]), ("Claude", "waiting", "permission"))
        self.assertFalse(data["readOnly"])
        # pid・スレッド ID は tmux-agent-restart 用で、スマホへは渡さない
        self.assertNotIn("pid", agent)
        self.assertNotIn("threadId", agent)
        self.assertNotIn("sessionId", agent)

    def test_send_text_and_keys_reach_the_pane_and_capture_shows_them(self):
        cookie = self.login()
        n = self.pane_id(self.agent_pane)
        status, _, _ = self.request("POST", "/api/send", {"id": n, "text": "こんにちは hello", "enter": True}, cookie)
        self.assertEqual(status, 204)
        self.assertEqual(self.request("POST", "/api/key", {"id": n, "key": "y"}, cookie)[0], 204)
        deadline, text = time.time() + 3, ""
        while time.time() < deadline and "こんにちは hello" not in text:
            time.sleep(0.1)
            text = self.capture(cookie)[1]["text"]
        self.assertIn("こんにちは hello", text)
        # 同じ内容なら rev 一致で本文を返さない
        rev = self.capture(cookie)[1]["rev"]
        status, data, _ = self.request("GET", f"/api/pane?id={n}&rev={rev}", cookie=cookie)
        self.assertEqual((status, data.get("same")), (200, True))

    def pane_text_with(self, cookie, needle, count=1, timeout=3.0):
        deadline, text = time.time() + timeout, ""
        while time.time() < deadline:
            text = self.capture(cookie)[1]["text"]
            if text.count(needle) >= count:
                break
            time.sleep(0.1)
        return text

    def test_text_without_enter_is_typed_and_enter_is_a_separate_key(self):
        """補完（/ やスキル）を使えるよう、文字だけを入れて、Enter は別に押せる。"""
        cookie = self.login()
        n = self.pane_id(self.agent_pane)
        marker = "typed-only-7f3a"
        self.assertEqual(self.request("POST", "/api/send", {"id": n, "text": marker, "enter": False}, cookie)[0], 204)
        text = self.pane_text_with(cookie, marker)
        self.assertEqual(text.count(marker), 1)  # 端末のエコーだけ。まだ Enter されていない（cat の出力は無い）
        time.sleep(0.4)
        self.assertEqual(self.capture(cookie)[1]["text"].count(marker), 1)
        self.assertEqual(self.request("POST", "/api/key", {"id": n, "key": "Enter"}, cookie)[0], 204)
        self.assertEqual(self.pane_text_with(cookie, marker, count=2).count(marker), 2)  # Enter で cat が出力した

    def test_typed_text_is_not_mangled_by_tmux_argument_parsing(self):
        """行末の「;」は tmux の引数の区切りと解釈されうる。先頭の「-」はオプションに見える。どちらも、そのまま届く。"""
        cookie = self.login()
        n = self.pane_id(self.agent_pane)
        for text in ("semi-end-1c9d;", "-dash-start-2e4b --x", "back-end-3a7f\\;"):
            self.assertEqual(self.request("POST", "/api/send", {"id": n, "text": text, "enter": False}, cookie)[0], 204)
            self.assertIn(text, self.pane_text_with(cookie, text))
            self.request("POST", "/api/key", {"id": n, "key": "BSpace"}, cookie)

    def test_multiline_text_is_pasted_as_one_block(self):
        cookie = self.login()
        n = self.pane_id(self.agent_pane)
        self.assertEqual(self.request("POST", "/api/send", {"id": n, "text": "ml-one-5b2c\nml-two-5b2c", "enter": False}, cookie)[0], 204)
        text = self.pane_text_with(cookie, "ml-two-5b2c")
        self.assertIn("ml-one-5b2c", text)
        self.assertIn("ml-two-5b2c", text)

    def test_single_line_is_typed_but_multiline_is_a_bracketed_paste(self):
        """1 行の文字は「打った」形で届ける（Claude Code の / やスキルの補完メニューは、貼り付けでは出ないため）。
        改行を含む文字だけ、貼り付け（bracketed paste）の形にする。"""
        script = Path(self.tmp, "bracketed.sh")
        script.write_text("#!/bin/sh\nprintf '\\033[?2004h'\nexec cat -v\n")  # 貼り付けモードを有効にして、届いたものをそのまま見せる
        script.chmod(0o755)
        pane = self.tmux("new-window", "-d", "-P", "-F", "#{pane_id}", "-t", "t", str(script)).strip()
        time.sleep(0.5)
        collector = aw.Collector(self.cfg)
        number = self.pane_id(pane)

        collector.paste(number, "typed-line-8d1e", False)
        text = self.pane_text_for(collector, number, "typed-line-8d1e")
        self.assertIn("typed-line-8d1e", text)
        self.assertNotIn("[200~", text)  # 貼り付けの目印が付いていない = 打った形

        collector.paste(number, "pasted-a-8d1e\npasted-b-8d1e", False)
        text = self.pane_text_for(collector, number, "pasted-b-8d1e")
        self.assertIn("[200~", text)  # 貼り付けの開始の目印
        self.assertIn("[201~", text)  # 終了の目印

    @staticmethod
    def pane_text_for(collector, number, needle, timeout=3.0):
        deadline, text = time.time() + timeout, ""
        while time.time() < deadline:
            text = collector.capture(number, 0)
            if needle in text:
                break
            time.sleep(0.1)
        return text

    def test_page_has_a_sheet_to_start_a_new_agent(self):
        html = self.request("GET", "/")[1].decode()
        for needle in ('id="newSheet"', 'data-kind="claude"', 'data-kind="codex"'):
            self.assertIn(needle, html)

    def test_composer_has_a_text_button_and_a_separate_enter_button(self):
        html = self.request("GET", "/")[1].decode()
        self.assertIn('id="send"', html)
        self.assertIn('id="sendEnter"', html)  # 文字を入れて Enter まで押す、従来どおりの 1 回の操作

    def test_slash_key_reaches_the_pane_as_a_typed_character(self):
        cookie = self.login()
        n = self.pane_id(self.agent_pane)
        self.assertEqual(self.request("POST", "/api/key", {"id": n, "key": "/"}, cookie)[0], 204)
        text = ""
        deadline = time.time() + 3
        while time.time() < deadline and "/" not in text:
            time.sleep(0.1)
            text = self.capture(cookie)[1]["text"]
        self.assertIn("/", text)

    def pane_ids(self):
        return set(self.tmux("list-panes", "-a", "-F", "#{pane_id}").split())

    def wait_for_pane_text(self, pane, needle, timeout=5.0):
        deadline, text = time.time() + timeout, ""
        while time.time() < deadline:
            text = self.tmux("capture-pane", "-p", "-t", pane)
            if needle in text:
                break
            time.sleep(0.1)
        return text

    def test_new_agent_starts_in_a_new_pane_in_the_repo_directory_without_moving_focus(self):
        """sidebar の n と同じ: そのリポジトリのディレクトリで新しい pane を作り、Claude / Codex を起動する。Mac 側のフォーカスは動かさない。"""
        cookie = self.login()
        n = self.pane_id(self.agent_pane)
        for kind in ("claude", "codex"):
            before = self.pane_ids()
            active_before = self.tmux("display-message", "-p", "-t", "t", "#{window_id} #{pane_id}")
            status, data, _ = self.request("POST", "/api/new", {"id": n, "kind": kind}, cookie)
            self.assertEqual(status, 200, data)
            new = data["pane"]
            self.addCleanup(self.tmux, "kill-pane", "-t", new)  # 分割で、共有の agent pane が小さくなったままだと、他のテストの表示が押し出される
            self.assertEqual(self.pane_ids() - before, {new})  # 新しい pane が 1 つだけできた
            self.assertEqual(data["id"], self.pane_id(new))
            self.assertIn(f"STARTED-{kind}", self.wait_for_pane_text(new, f"STARTED-{kind}"))
            path = self.tmux("display-message", "-p", "-t", new, "#{pane_current_path}").strip()
            self.assertEqual(os.path.realpath(path), os.path.realpath(self.tmp))  # リポジトリ（この Agent の cwd）のディレクトリ
            self.assertEqual(self.tmux("display-message", "-p", "-t", "t", "#{window_id} #{pane_id}"), active_before)  # フォーカスは動かない

    def test_new_agent_rejects_bad_requests(self):
        cookie = self.login()
        n = self.pane_id(self.agent_pane)
        before = self.pane_ids()
        self.assertEqual(self.request("POST", "/api/new", {"id": n, "kind": "bash"}, cookie)[0], 400)
        self.assertEqual(self.request("POST", "/api/new", {"id": n, "kind": "; kill-server"}, cookie)[0], 400)
        self.assertEqual(self.request("POST", "/api/new", {"id": n}, cookie)[0], 400)
        self.assertEqual(self.request("POST", "/api/new", {"id": "%1;x", "kind": "claude"}, cookie)[0], 400)
        # 検出された Agent でない pane を足がかりにはできない
        self.assertEqual(self.request("POST", "/api/new", {"id": self.pane_id(self.other_pane), "kind": "claude"}, cookie)[0], 404)
        self.assertEqual(self.request("POST", "/api/new", {"id": n, "kind": "claude"}, None)[0], 401)
        self.assertEqual(self.pane_ids(), before)  # どれも、pane を作っていない

    def test_new_agent_takes_no_directory_from_the_client(self):
        """ディレクトリ・置き場所は、検出済みの Agent からサーバーが決める。クライアントが dir を送っても使わない。"""
        cookie = self.login()
        n = self.pane_id(self.agent_pane)
        status, data, _ = self.request("POST", "/api/new", {"id": n, "kind": "claude", "dir": "/etc", "anchor": "%999"}, cookie)
        self.assertEqual(status, 200, data)
        self.addCleanup(self.tmux, "kill-pane", "-t", data["pane"])
        path = self.tmux("display-message", "-p", "-t", data["pane"], "#{pane_current_path}").strip()
        self.assertEqual(os.path.realpath(path), os.path.realpath(self.tmp))

    def test_new_agent_reports_a_failure_of_the_launcher(self):
        cookie = self.login()
        failing = Path(self.tmp, "failing-new")
        failing.write_text("#!/bin/sh\necho 'pane を作れませんでした' >&2\nexit 1\n")
        failing.chmod(0o755)
        original, self.srv.cfg.new_bin = self.srv.cfg.new_bin, str(failing)
        try:
            status, data, _ = self.request("POST", "/api/new", {"id": self.pane_id(self.agent_pane), "kind": "claude"}, cookie)
        finally:
            self.srv.cfg.new_bin = original
        self.assertEqual(status, 502)
        self.assertIn("pane を作れませんでした", data["error"])

    def test_non_agent_pane_cannot_be_read_or_driven(self):
        cookie = self.login()
        n = self.pane_id(self.other_pane)
        self.assertEqual(self.capture(cookie, self.other_pane)[0], 404)
        self.assertEqual(self.request("POST", "/api/send", {"id": n, "text": "x", "enter": True}, cookie)[0], 404)
        self.assertEqual(self.request("POST", "/api/key", {"id": n, "key": "Enter"}, cookie)[0], 404)

    def test_invalid_input_is_rejected(self):
        cookie = self.login()
        n = self.pane_id(self.agent_pane)
        self.assertEqual(self.request("POST", "/api/key", {"id": n, "key": "; kill-server"}, cookie)[0], 400)
        self.assertEqual(self.request("POST", "/api/send", {"id": n, "text": "a" * 9000}, cookie)[0], 400)
        self.assertEqual(self.request("POST", "/api/send", {"id": "%1;x", "text": "a"}, cookie)[0], 400)
        self.assertEqual(self.request("GET", "/api/pane?id=abc", cookie=cookie)[0], 400)
        self.assertEqual(self.request("GET", "/api/nothing", cookie=cookie)[0], 404)

    def test_wrong_tokens_are_rate_limited(self):
        self.stop_server()
        self.start_server(read_only=False)
        try:
            statuses = [self.request("POST", "/api/login", {"token": "wrong"})[0] for _ in range(8)]
            self.assertEqual(statuses[0], 401)
            self.assertEqual(statuses[-1], 429)
            # ロック中は正しいトークンでも通らない
            self.assertEqual(self.request("POST", "/api/login", {"token": self.TOKEN})[0], 429)
        finally:
            self.stop_server()
            self.start_server(read_only=False)

    def test_read_only_mode_blocks_input_but_allows_viewing(self):
        self.stop_server()
        self.start_server(read_only=True)
        try:
            cookie = self.login()
            n = self.pane_id(self.agent_pane)
            self.assertEqual(self.request("POST", "/api/send", {"id": n, "text": "x"}, cookie)[0], 403)
            self.assertEqual(self.request("POST", "/api/key", {"id": n, "key": "Enter"}, cookie)[0], 403)
            before = self.pane_ids()
            self.assertEqual(self.request("POST", "/api/new", {"id": n, "kind": "claude"}, cookie)[0], 403)
            self.assertEqual(self.pane_ids(), before)
            self.assertEqual(self.capture(cookie)[0], 200)
            self.assertTrue(self.request("GET", "/api/agents", cookie=cookie)[1]["readOnly"])
        finally:
            self.stop_server()
            self.start_server(read_only=False)


class AuthStoreTest(unittest.TestCase):
    """ログイン済みの記録（Cookie のハッシュ）をファイルに残し、サーバーを起動し直しても有効にする。"""

    TOKEN = "store-token-0123456789"

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="taw-auth-")
        self.path = os.path.join(self.tmp, "sub", "sessions.json")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_session_survives_a_new_auth_instance(self):
        sid = aw.Auth(self.TOKEN, store_path=self.path).new_session()
        self.assertTrue(aw.Auth("another-token-0123456789", store_path=self.path).valid_session(sid))

    def test_store_holds_only_hashes_and_is_private(self):
        sid = aw.Auth(self.TOKEN, store_path=self.path).new_session()
        self.assertNotIn(sid, Path(self.path).read_text())
        self.assertEqual(stat.S_IMODE(os.stat(self.path).st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(os.stat(os.path.dirname(self.path)).st_mode), 0o700)

    def test_expired_sessions_are_not_restored(self):
        auth = aw.Auth(self.TOKEN, session_ttl=-1, store_path=self.path)
        sid = auth.new_session()
        self.assertFalse(aw.Auth(self.TOKEN, store_path=self.path).valid_session(sid))

    def test_corrupt_store_is_treated_as_empty(self):
        os.makedirs(os.path.dirname(self.path))
        Path(self.path).write_text("{broken")
        auth = aw.Auth(self.TOKEN, store_path=self.path)
        self.assertFalse(auth.valid_session("anything"))
        self.assertTrue(auth.valid_session(auth.new_session()))  # 壊れていても、新しいログインは保存できる

    def test_revoke_removes_the_store_and_a_running_auth_notices(self):
        running = aw.Auth(self.TOKEN, store_path=self.path)
        sid = running.new_session()
        self.assertTrue(running.valid_session(sid))
        aw.revoke_sessions(self.path)
        self.assertFalse(os.path.exists(self.path))
        self.assertFalse(running.valid_session(sid))
        self.assertFalse(aw.Auth(self.TOKEN, store_path=self.path).valid_session(sid))

    def test_drop_session_is_persisted(self):
        auth = aw.Auth(self.TOKEN, store_path=self.path)
        sid = auth.new_session()
        auth.drop_session(sid)
        self.assertFalse(aw.Auth(self.TOKEN, store_path=self.path).valid_session(sid))

    def test_oldest_sessions_are_evicted_beyond_the_limit(self):
        auth = aw.Auth(self.TOKEN, store_path=self.path)
        first = auth.new_session()
        for _ in range(aw.Auth.MAX_SESSIONS):
            auth.new_session()
        self.assertFalse(auth.valid_session(first))

    def test_revoke_without_a_store_is_harmless(self):
        aw.revoke_sessions(self.path)  # ファイルが無くてもエラーにしない

    def test_default_session_lifetime_is_30_days_and_configurable(self):
        self.assertEqual(aw.parse_args([]).session_days, 30)
        self.assertEqual(aw.parse_args(["--session-days", "7"]).session_days, 7)
        self.assertTrue(aw.parse_args(["--revoke-sessions"]).revoke_sessions)
        self.assertEqual(aw.SESSION_TTL, 30 * 86400)


class PersistentLoginTest(unittest.TestCase):
    """サーバーを止めて起動し直しても、ログイン済みの端末は再認証なしで使える（トークンは変わる）。"""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="taw-login-")
        self.sessions = os.path.join(self.tmp, "sessions.json")
        self.servers = []

    def tearDown(self):
        for srv in self.servers:
            srv.shutdown()
            srv.server_close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def serve(self, token):
        cfg = aw.Config(
            tmux_socket=os.path.join(self.tmp, "no-such-socket"), claude_bin="true", sessions_dir=self.tmp,
            projects_dir=self.tmp, alert_state=os.path.join(self.tmp, "none"), title_dir=self.tmp,
            token=token, quiet=True, sessions_path=self.sessions, codex_threads_bin="",
        )
        srv = aw.make_server("127.0.0.1", 0, cfg, frozenset({"127.0.0.1"}))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.servers.append(srv)
        return srv

    def stop(self, srv):
        srv.shutdown()
        srv.server_close()
        self.servers.remove(srv)

    def login(self, srv, token):
        status, _, res = http_call(srv.server_address[1], "POST", "/api/login", {"token": token})
        return status, res.getheader("Set-Cookie")

    def agents_status(self, srv, cookie):
        return http_call(srv.server_address[1], "GET", "/api/agents", cookie=cookie)[0]

    def test_login_survives_a_server_restart_with_a_new_token(self):
        first = self.serve("first-token-0123456789")
        status, set_cookie = self.login(first, "first-token-0123456789")
        self.assertEqual(status, 204)
        cookie = set_cookie.split(";")[0]
        self.assertEqual(self.agents_status(first, cookie), 200)
        self.stop(first)

        second = self.serve("second-token-0123456789")
        self.assertEqual(self.agents_status(second, cookie), 200)  # 再認証なし
        self.assertEqual(self.login(second, "first-token-0123456789")[0], 401)  # 古いトークンは使えない

    def test_cookie_lifetime_is_30_days(self):
        srv = self.serve("lifetime-token-0123456789")
        _, set_cookie = self.login(srv, "lifetime-token-0123456789")
        self.assertIn(f"Max-Age={30 * 86400}", set_cookie)

    def test_revoke_logs_out_a_running_server(self):
        srv = self.serve("revoke-token-0123456789")
        cookie = self.login(srv, "revoke-token-0123456789")[1].split(";")[0]
        self.assertEqual(self.agents_status(srv, cookie), 200)
        aw.revoke_sessions(self.sessions)
        self.assertEqual(self.agents_status(srv, cookie), 401)

    def test_logout_ends_the_session_for_good(self):
        first = self.serve("logout-token-0123456789")
        cookie = self.login(first, "logout-token-0123456789")[1].split(";")[0]
        self.assertEqual(http_call(first.server_address[1], "POST", "/api/logout", {}, cookie=cookie)[0], 204)
        self.stop(first)
        second = self.serve("logout-token-9876543210")
        self.assertEqual(self.agents_status(second, cookie), 401)


OPENSSL = shutil.which("openssl")


def openssl(*args):
    return subprocess.run([OPENSSL, *args], capture_output=True, text=True)


@unittest.skipUnless(OPENSSL, "openssl が必要")
class SelfSignedCertTest(unittest.TestCase):
    """HTTPS 用の自己署名の証明書（CA は作らない）。起動時に無ければ自動で作る。"""

    HOST = "ca-test.local"

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="taw-cert-")
        self.dir = os.path.join(self.tmp, "tls")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def ensure(self, **kw):
        return aw.ensure_self_signed_cert(self.dir, [self.HOST, "localhost"], ["127.0.0.1", "192.168.11.40"], **kw)

    def text(self, path):
        return openssl("x509", "-in", path, "-noout", "-text").stdout

    def test_creates_a_private_self_signed_cert_and_nothing_else(self):
        files = self.ensure()
        self.assertEqual(stat.S_IMODE(os.stat(files["server_key"]).st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(os.stat(self.dir).st_mode), 0o700)
        self.assertEqual(sorted(os.listdir(self.dir)), ["server.crt", "server.key"])  # CA も作業用ファイルも残さない
        names = openssl("x509", "-in", files["server_crt"], "-noout", "-subject", "-issuer").stdout.splitlines()
        subject, issuer = (line.split("=", 1)[1].strip() for line in names)
        self.assertEqual(subject, issuer)  # 自己署名

    def test_cert_covers_the_names_and_is_long_lived(self):
        files = self.ensure()
        text = self.text(files["server_crt"])
        for name in (f"DNS:{self.HOST}", "DNS:localhost", "IP Address:127.0.0.1", "IP Address:192.168.11.40"):
            self.assertIn(name, text)
        self.assertIn("TLS Web Server Authentication", text)
        # 作り直すと証明書が変わり、ブラウザの「続行」の記憶（証明書ごと）が無効になるので、長く使えるようにする
        self.assertEqual(openssl("x509", "-in", files["server_crt"], "-noout", "-checkend", str(3000 * 86400)).returncode, 0)

    def test_existing_cert_is_kept_so_the_browsers_continue_choice_stays_valid(self):
        before = Path(self.ensure()["server_crt"]).read_text()
        self.assertEqual(Path(self.ensure()["server_crt"]).read_text(), before)

    def test_cert_about_to_expire_is_replaced(self):
        before = Path(self.ensure(days=10)["server_crt"]).read_text()
        self.assertNotEqual(Path(self.ensure()["server_crt"]).read_text(), before)

    def test_python_ssl_can_serve_it(self):
        files = self.ensure()
        ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER).load_cert_chain(files["server_crt"], files["server_key"])

    def test_tls_ready_needs_both_files(self):
        self.assertFalse(aw.tls_ready(self.dir))
        self.ensure()
        self.assertTrue(aw.tls_ready(self.dir))

    def test_without_openssl_it_fails_with_a_clear_error(self):
        with mock.patch.object(aw.shutil, "which", return_value=None):
            with self.assertRaises(RuntimeError):
                self.ensure()


@unittest.skipUnless(OPENSSL, "openssl が必要")
class DualProtocolServerTest(unittest.TestCase):
    """同じポートで、HTTP と HTTPS の両方を受け付ける（最初の 1 バイトで見分ける）。"""

    TOKEN = "dual-token-0123456789"

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="taw-dual-")
        self.files = aw.ensure_self_signed_cert(os.path.join(self.tmp, "tls"), ["ca-test.local", "localhost"], ["127.0.0.1"])
        self.servers = []

    def tearDown(self):
        for srv in self.servers:
            srv.shutdown()
            srv.server_close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def serve(self, tls=True):
        cfg = aw.Config(
            tmux_socket=os.path.join(self.tmp, "none"), claude_bin="true", sessions_dir=self.tmp, projects_dir=self.tmp,
            alert_state=os.path.join(self.tmp, "none"), title_dir=self.tmp, token=self.TOKEN, quiet=True, codex_threads_bin="",
            tls_cert=self.files["server_crt"] if tls else "", tls_key=self.files["server_key"] if tls else "",
        )
        srv = aw.make_server("127.0.0.1", 0, cfg, frozenset({"127.0.0.1"}))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.servers.append(srv)
        return srv.server_address[1]

    @staticmethod
    def browser_after_continue():
        """証明書の警告で「続行」したブラウザ（検証しない）。"""
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        return ctx

    def test_the_same_port_serves_plain_http_and_https(self):
        port = self.serve()
        self.assertEqual(http_call(port, "GET", "/healthz")[0], 200)
        self.assertEqual(http_call(port, "GET", "/healthz", context=self.browser_after_continue())[0], 200)

    def test_https_presents_the_generated_certificate(self):
        port = self.serve()
        with socket.create_connection(("127.0.0.1", port), timeout=5) as raw:
            with self.browser_after_continue().wrap_socket(raw, server_hostname="ca-test.local") as tls:
                presented = ssl.DER_cert_to_PEM_cert(tls.getpeercert(binary_form=True))
        self.assertEqual(presented.strip(), Path(self.files["server_crt"]).read_text().strip())

    def test_a_client_that_verifies_refuses_the_untrusted_cert(self):
        port = self.serve()
        with self.assertRaises(ssl.SSLCertVerificationError):
            http_call(port, "GET", "/healthz", context=ssl.create_default_context())

    def test_cookie_is_secure_only_on_https_connections(self):
        port = self.serve()
        body = {"token": self.TOKEN}
        _, _, over_https = http_call(port, "POST", "/api/login", body, context=self.browser_after_continue())
        _, _, over_http = http_call(port, "POST", "/api/login", body)
        self.assertIn("Secure", over_https.getheader("Set-Cookie"))
        self.assertNotIn("Secure", over_http.getheader("Set-Cookie"))

    def test_origin_must_match_the_scheme_of_the_connection(self):
        port = self.serve()
        body, ctx = {"token": self.TOKEN}, self.browser_after_continue()
        self.assertEqual(http_call(port, "POST", "/api/login", body, origin=f"http://127.0.0.1:{port}", context=ctx)[0], 403)
        self.assertEqual(http_call(port, "POST", "/api/login", body, origin=f"https://127.0.0.1:{port}")[0], 403)
        self.assertEqual(http_call(port, "POST", "/api/login", body, context=ctx)[0], 204)
        self.assertEqual(http_call(port, "POST", "/api/login", body)[0], 204)

    def test_a_silent_connection_does_not_block_other_clients(self):
        """ブラウザは、何も送らない予備の接続を張ることがある。それで他の接続が待たされてはいけない。"""
        port = self.serve()
        with socket.create_connection(("127.0.0.1", port), timeout=5):
            started = time.time()
            self.assertEqual(http_call(port, "GET", "/healthz", context=self.browser_after_continue())[0], 200)
            self.assertEqual(http_call(port, "GET", "/healthz")[0], 200)
            self.assertLess(time.time() - started, 3)

    def test_garbage_bytes_do_not_break_the_server(self):
        port = self.serve()
        with socket.create_connection(("127.0.0.1", port), timeout=5) as raw:
            raw.sendall(b"\x00\x01garbage\r\n\r\n")
            raw.settimeout(5)
            try:
                raw.recv(4096)
            except OSError:
                pass
        self.assertEqual(http_call(port, "GET", "/healthz")[0], 200)

    def test_http_only_server_refuses_https(self):
        port = self.serve(tls=False)
        self.assertEqual(http_call(port, "GET", "/healthz")[0], 200)
        with self.assertRaises(OSError):
            http_call(port, "GET", "/healthz", context=self.browser_after_continue())

    def test_there_is_no_ca_download_any_more(self):
        port = self.serve()
        self.assertEqual(http_call(port, "GET", "/ca.crt")[0], 404)


@unittest.skipUnless(OPENSSL, "openssl が必要")
class TlsCommandLineTest(unittest.TestCase):
    """プロセスとして起動したときの、HTTPS の自動選択と URL。"""

    TOKEN = "cli-token-0123456789"

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="taw-cli-")
        self.state = os.path.join(self.tmp, "state.json")
        self.tls_dir = os.path.join(self.tmp, "tls")
        self.procs = []

    def tearDown(self):
        for p in self.procs:
            if p.poll() is None:
                p.terminate()
                p.wait(5)
            p.stderr.close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def start(self, *extra):
        cmd = [sys.executable, str(SCRIPT), "--host", "127.0.0.1", "--port", "0", "--state-file", self.state,
               "--tls-dir", self.tls_dir, *extra]
        p = subprocess.Popen(cmd, env=dict(os.environ, TMUX_AGENT_WEB_TOKEN=self.TOKEN, TMUX_AGENT_WEB_CODEX_THREADS_BIN=""),
                             stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        self.procs.append(p)
        state = wait_for(lambda: (aw.read_state(self.state) or {}).get("pid") == p.pid and aw.read_state(self.state))
        self.assertTrue(state, "状態ファイルが書かれませんでした")
        return p, state

    def test_https_is_on_by_default_with_an_automatic_certificate(self):
        _, state = self.start()
        self.assertEqual(state["scheme"], "https")
        self.assertTrue(aw.tls_ready(self.tls_dir))

    def test_the_main_url_uses_the_local_name_and_the_ip_url_is_kept_separately(self):
        _, state = self.start()
        self.assertRegex(state["url"], r"^https://[^/:]+\.local:\d+/#token=")  # w でコピーされるのは、この .local の URL
        self.assertTrue(state["ipUrl"].startswith(f"https://127.0.0.1:{state['port']}/#token="))

    def test_no_tls_means_plain_http_and_creates_no_certificate(self):
        _, state = self.start("--no-tls")
        self.assertEqual(state["scheme"], "http")
        self.assertTrue(state["url"].startswith("http://"))
        self.assertFalse(aw.tls_ready(self.tls_dir))

    def test_the_certificate_is_reused_across_restarts(self):
        p, _ = self.start()
        first = Path(aw.tls_paths(self.tls_dir)["server_crt"]).read_text()
        p.terminate()
        p.wait(10)
        self.start()
        self.assertEqual(Path(aw.tls_paths(self.tls_dir)["server_crt"]).read_text(), first)

    def test_the_ca_commands_are_gone(self):
        for flag in ("--make-cert", "--cert-ip", "--no-name-constraints"):
            with self.assertRaises(SystemExit):
                aw.parse_args([flag])


def wait_for(predicate, timeout=8.0, step=0.05):
    deadline = time.time() + timeout
    while time.time() < deadline:
        value = predicate()
        if value:
            return value
        time.sleep(step)
    return None


def pid_alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


class StateFileTest(unittest.TestCase):
    """sidebar が読む状態ファイル（pid・ポート・URL）。トークンを含むので本人だけが読めること。"""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="taw-state-")
        self.path = os.path.join(self.tmp, "sub", "state.json")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_write_state_is_private(self):
        aw.write_state(self.path, {"pid": 1234, "port": 8765, "url": "http://x/#token=t"})
        self.assertEqual(stat.S_IMODE(os.stat(self.path).st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(os.stat(os.path.dirname(self.path)).st_mode), 0o700)
        self.assertEqual(aw.read_state(self.path)["port"], 8765)

    def test_read_state_returns_none_for_missing_or_broken_file(self):
        self.assertIsNone(aw.read_state(self.path))
        os.makedirs(os.path.dirname(self.path))
        Path(self.path).write_text("{broken")
        self.assertIsNone(aw.read_state(self.path))
        Path(self.path).write_text("[1, 2]")
        self.assertIsNone(aw.read_state(self.path))

    def test_instance_running_needs_a_live_process_that_is_ours(self):
        state = {"pid": 4242}
        self.assertTrue(aw.instance_running(state, is_ours=lambda pid: True))
        self.assertFalse(aw.instance_running(state, is_ours=lambda pid: False))
        self.assertFalse(aw.instance_running(None, is_ours=lambda pid: True))
        self.assertFalse(aw.instance_running({"pid": "x"}, is_ours=lambda pid: True))

    def test_process_is_ours_rejects_other_and_dead_processes(self):
        self.assertFalse(aw.process_is_ours(os.getpid()))  # このテストの実行プロセスは tmux-agent-web ではない
        done = subprocess.Popen(["true"])
        done.wait()
        self.assertFalse(aw.process_is_ours(done.pid))

    def test_remove_state_only_removes_the_owners_file(self):
        aw.write_state(self.path, {"pid": 1234})
        aw.remove_state(self.path, 9999)
        self.assertIsNotNone(aw.read_state(self.path))
        aw.remove_state(self.path, 1234)
        self.assertIsNone(aw.read_state(self.path))


class RunningServerTest(unittest.TestCase):
    """実際にプロセスとして起動し、状態ファイル・二重起動の拒否・SIGTERM での後片付けを確かめる。"""

    TOKEN = "process-token-0123456789"

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="taw-proc-")
        self.state = os.path.join(self.tmp, "state.json")
        self.procs = []

    def tearDown(self):
        for p in self.procs:
            if p.poll() is None:
                p.terminate()
                p.wait(5)
            p.stderr.close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def command(self, *extra):
        return [sys.executable, str(SCRIPT), "--host", "127.0.0.1", "--port", "0", "--state-file", self.state, *extra]

    def env(self):
        return dict(os.environ, TMUX_AGENT_WEB_TOKEN=self.TOKEN, TMUX_AGENT_WEB_CODEX_THREADS_BIN="")

    def start(self, *extra):
        p = subprocess.Popen(self.command(*extra), env=self.env(), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        self.procs.append(p)
        state = wait_for(lambda: (aw.read_state(self.state) or {}).get("pid") == p.pid and aw.read_state(self.state))
        self.assertTrue(state, "状態ファイルが書かれませんでした")
        return p, state

    def test_writes_state_serves_and_cleans_up_on_sigterm(self):
        p, state = self.start("--read-only")
        self.assertEqual((state["host"], state["readOnly"]), ("127.0.0.1", True))
        self.assertIn(f"#token={self.TOKEN}", state["url"])
        conn = http.client.HTTPConnection("127.0.0.1", state["port"], timeout=5)
        conn.request("GET", "/healthz", headers={"Host": f"127.0.0.1:{state['port']}"})
        res = conn.getresponse()
        res.read()
        conn.close()
        self.assertEqual(res.status, 200)
        p.send_signal(15)  # SIGTERM（toggle の OFF と同じ）
        self.assertEqual(p.wait(10), 0)
        self.assertIsNone(aw.read_state(self.state))

    def test_second_instance_is_refused_and_first_keeps_running(self):
        first, _ = self.start()
        second = subprocess.run(self.command(), env=self.env(), capture_output=True, text=True, timeout=20)
        self.assertEqual(second.returncode, 1)
        self.assertIn("すでに起動", second.stderr)
        self.assertIsNone(first.poll())
        self.assertEqual(aw.read_state(self.state)["pid"], first.pid)

    def test_state_left_by_a_dead_process_is_replaced(self):
        done = subprocess.Popen(["true"])
        done.wait()
        aw.write_state(self.state, {"pid": done.pid, "port": 1, "host": "127.0.0.1", "url": "x"})
        p, state = self.start()
        self.assertEqual(state["pid"], p.pid)


TOGGLE = SCRIPT.with_name("tmux-agent-web-toggle")


@unittest.skipUnless(shutil.which("jq"), "jq が必要")
class ToggleScriptTest(unittest.TestCase):
    """sidebar の w から呼ばれる入り切りスクリプト。--notify を付けないので tmux にもクリップボードにも触れない。"""

    TOKEN = "toggle-token-0123456789"

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="taw-toggle-")
        self.state = os.path.join(self.tmp, "state.json")
        self.env = dict(
            os.environ, TMUX_AGENT_WEB_STATE=self.state, AGENT_WEB_BIN=str(SCRIPT),
            AGENT_WEB_ARGS="--host 127.0.0.1 --port 0 --read-only", TMUX_AGENT_WEB_TOKEN=self.TOKEN,
        )
        self.env.pop("TMUX", None)

    def tearDown(self):
        self.toggle("stop")
        shutil.rmtree(self.tmp, ignore_errors=True)

    def toggle(self, *args):
        return subprocess.run([str(TOGGLE), *args], env=self.env, capture_output=True, text=True, timeout=30)

    def test_toggle_starts_then_stops(self):
        on = self.toggle("toggle")
        self.assertEqual(on.returncode, 0, on.stderr)
        self.assertIn("ON", on.stdout)
        state = aw.read_state(self.state)
        self.assertTrue(pid_alive(state["pid"]))
        status = self.toggle("status")
        self.assertEqual(status.returncode, 0)
        self.assertIn("ON", status.stdout)
        self.assertIn(str(state["port"]), status.stdout)
        self.assertNotIn(self.TOKEN, status.stdout)  # status にトークンは出さない

        off = self.toggle("toggle")
        self.assertEqual(off.returncode, 0, off.stderr)
        self.assertIn("OFF", off.stdout)
        self.assertTrue(wait_for(lambda: not pid_alive(state["pid"])))
        self.assertIsNone(aw.read_state(self.state))
        self.assertEqual(self.toggle("status").returncode, 1)

    def test_url_prints_the_tokenized_url_only_when_running(self):
        self.assertNotEqual(self.toggle("url").returncode, 0)
        self.toggle("start")
        url = self.toggle("url")
        self.assertEqual(url.returncode, 0)
        self.assertIn(f"#token={self.TOKEN}", url.stdout)

    def test_start_twice_does_not_start_a_second_server(self):
        self.toggle("start")
        pid = aw.read_state(self.state)["pid"]
        again = self.toggle("start")
        self.assertEqual(again.returncode, 0)
        self.assertEqual(aw.read_state(self.state)["pid"], pid)

    def test_copy_with_notify_puts_the_url_on_the_clipboard_command(self):
        clip_out = os.path.join(self.tmp, "clip.txt")
        fake = Path(self.tmp, "fakeclip")
        fake.write_text(f'#!/bin/sh\ncat > "{clip_out}"\n')
        fake.chmod(0o755)
        self.env.update(AGENT_WEB_CLIP_CMD=str(fake), TMUX_TMPDIR=self.tmp)  # tmux のサーバーも本物には繋がらない
        self.assertEqual(self.toggle("copy", "--notify").returncode, 1)  # 止まっているので何もコピーしない
        self.assertFalse(os.path.exists(clip_out))
        self.toggle("start")
        self.assertEqual(self.toggle("copy", "--notify").returncode, 0)
        self.assertIn(f"#token={self.TOKEN}", Path(clip_out).read_text())
        self.assertEqual(self.toggle("copy").returncode, 2)  # --notify なしではクリップボードに触れない

    @unittest.skipUnless(OPENSSL, "openssl が必要")
    def test_status_says_https_and_url_is_the_local_name_when_the_server_runs_with_tls(self):
        self.assertEqual(self.toggle("start").returncode, 0)
        self.assertIn("https", self.toggle("status").stdout)
        url = self.toggle("url").stdout.strip()
        self.assertRegex(url, r"^https://[^/:]+\.local:\d+/#token=")  # w でコピーされるのは .local の URL

    def test_revoke_subcommand_removes_the_session_store(self):
        sessions = os.path.join(self.tmp, "sessions.json")  # 状態ファイルと同じディレクトリ
        Path(sessions).write_text('{"sessions": {"abc": 9999999999}}')
        res = self.toggle("revoke")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertFalse(os.path.exists(sessions))

    def test_stale_state_counts_as_off(self):
        done = subprocess.Popen(["true"])
        done.wait()
        aw.write_state(self.state, {"pid": done.pid, "port": 1, "host": "127.0.0.1", "url": "x"})
        self.assertEqual(self.toggle("status").returncode, 1)
        self.assertIn("ON", self.toggle("toggle").stdout)  # 古い状態は無視して起動する



@unittest.skipUnless(shutil.which("jq"), "jq が必要")
class ToggleAutoTest(unittest.TestCase):
    """auto モード(自宅のネットワークなら ON、離れたら OFF)と、自宅の登録。ネットワークの指紋は偽物のコマンドで差し替える。
    本物の tmux・クリップボードには触れない(TMUX は存在しないソケット、コピーは偽物のコマンド)。"""

    HOME_MAC = "4c:85:8a:4a:25:80"
    OTHER_MAC = "aa:bb:cc:dd:ee:01"

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="taw-auto-")
        self.state = os.path.join(self.tmp, "state.json")
        self.home = os.path.join(self.tmp, "config", "home-networks")
        self.clip = os.path.join(self.tmp, "clip.txt")
        clip_cmd = os.path.join(self.tmp, "fake-clip")
        with open(clip_cmd, "w") as f:
            f.write(f"#!/bin/bash\ncat > {self.clip}\n")
        os.chmod(clip_cmd, 0o755)
        self.net_file = os.path.join(self.tmp, "net")
        self.set_network(self.HOME_MAC)
        self.env = dict(
            os.environ, TMUX_AGENT_WEB_STATE=self.state, AGENT_WEB_BIN=str(SCRIPT),
            AGENT_WEB_ARGS="--host 127.0.0.1 --port 0 --read-only", TMUX_AGENT_WEB_TOKEN="auto-token-0123456789abc",
            AGENT_WEB_HOME_FILE=self.home, AGENT_WEB_CLIP_CMD=clip_cmd,
            AGENT_WEB_NETWORK_CMD=f"cat {self.net_file}",
            TMUX=os.path.join(self.tmp, "no-such-socket") + ",0,0",  # --notify の display-message が、普段の tmux に届かないように
        )

    def tearDown(self):
        self.run_toggle("stop")
        shutil.rmtree(self.tmp, ignore_errors=True)

    def set_network(self, *macs):
        with open(self.net_file, "w") as f:
            f.write("".join(m + "\n" for m in macs))

    def run_toggle(self, *args):
        return subprocess.run([str(TOGGLE), *args], env=self.env, capture_output=True, text=True, timeout=30)

    def running(self):
        return self.run_toggle("status").returncode == 0

    def register_home(self, *macs):
        os.makedirs(os.path.dirname(self.home), exist_ok=True)
        with open(self.home, "w") as f:
            f.write("# 自宅\n" + "".join(m + "  # test\n" for m in macs))

    # --- モード ---

    def test_モードの既定は_auto_で_next_は_auto_on_off_の順(self):
        self.assertEqual(self.run_toggle("mode").stdout.strip(), "auto")
        order = []
        for _ in range(4):
            self.run_toggle("mode", "next")
            order.append(self.run_toggle("mode").stdout.strip())
        self.assertEqual(order, ["on", "off", "auto", "on"])

    def test_モード_on_で起動して_off_で止まる(self):
        proc = self.run_toggle("mode", "on")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertTrue(self.running())
        self.run_toggle("mode", "off")
        self.assertFalse(self.running())

    def test_モード_on_は_自宅でなくても起動する(self):
        self.set_network(self.OTHER_MAC)
        self.run_toggle("mode", "on")
        self.assertTrue(self.running())

    def test_モードの値と引数が不正なら_使い方を出す(self):
        for args in (("mode", "bogus"), ("home", "bogus"), ("start", "extra"), ("nope",), ("mode", "on", "extra")):
            self.assertEqual(self.run_toggle(*args).returncode, 2, args)

    # --- auto ---

    def test_auto_自宅なら起動する(self):
        self.register_home(self.HOME_MAC)
        self.run_toggle("mode", "auto")
        self.assertTrue(self.running())  # 切り替えた直後にすぐ判定する
        self.run_toggle("stop")
        self.assertTrue(self.run_toggle("auto").returncode == 0 and self.running())  # 周期の判定でも起動する

    def state_json(self):
        with open(self.state) as f:
            return json.load(f)

    def write_state_host(self, host):
        data = self.state_json()
        data["host"] = host
        with open(self.state, "w") as f:
            json.dump(data, f)

    def auto_env(self, lan_ip="127.0.0.1"):
        """--host を付けない(= LAN 側の IP を自動で選ぶ)起動。選ばれる IP は TMUX_AGENT_WEB_LAN_IP で差し替える(テストでは loopback)。"""
        self.env["AGENT_WEB_ARGS"] = "--port 0 --read-only"
        self.env["TMUX_AGENT_WEB_LAN_IP"] = lan_ip

    def test_auto_自宅のままで_LAN_の_IP_が変わったら_起動し直す(self):
        self.auto_env()
        self.register_home(self.HOME_MAC)
        self.run_toggle("auto")
        self.assertTrue(self.running())
        old_pid = self.state_json()["pid"]
        self.assertTrue(self.state_json()["hostAuto"])
        # 有線 ↔ Wi-Fi などで、起動したときの IP が、いまの IP と違ってしまった(サーバーは古い IP に結びついたまま)
        self.write_state_host("10.9.9.9")
        self.run_toggle("auto")
        state = self.state_json()
        self.assertNotEqual(state["pid"], old_pid, "IP が変わったのに起動し直さなかった")
        self.assertEqual(state["host"], "127.0.0.1")
        self.assertTrue(self.running())

    def test_auto_IP_が同じなら_起動し直さない(self):
        self.auto_env()
        self.register_home(self.HOME_MAC)
        self.run_toggle("auto")
        old_pid = self.state_json()["pid"]
        self.run_toggle("auto")
        self.assertEqual(self.state_json()["pid"], old_pid)

    def test_auto_host_を指定して起動したものは_IP_が違っても触らない(self):
        # setUp の既定は --host 127.0.0.1(指定あり)
        self.register_home(self.HOME_MAC)
        self.env["TMUX_AGENT_WEB_LAN_IP"] = "10.9.9.9"
        self.run_toggle("auto")
        old_pid = self.state_json()["pid"]
        self.assertFalse(self.state_json()["hostAuto"])
        self.run_toggle("auto")
        self.assertEqual(self.state_json()["pid"], old_pid)

    # --- qr(W のポップアップに出す QR コード) ---

    def fake_qr(self):
        """qrencode の代わり。受け取った引数を 1 行目に、標準入力(URL)を 2 行目に、そのまま出す。"""
        fake = os.path.join(self.tmp, "fake-qrencode")
        with open(fake, "w") as f:
            f.write('#!/bin/bash\necho "ARGS: $*"\necho "URL: $(cat)"\n')
        os.chmod(fake, 0o755)
        self.env["AGENT_WEB_QR_CMD"] = fake

    def test_qr_は_IP_版の_URL_を_qrencode_へ渡す(self):
        self.fake_qr()
        self.run_toggle("start")
        out = self.run_toggle("qr")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("URL: " + self.state_json()["ipUrl"], out.stdout)
        self.assertIn("-t ANSIUTF8", out.stdout)  # 白地に黒(端末の配色に左右されない)

    def test_qr_size_は_桁数と行数を出す(self):
        self.fake_qr()
        self.run_toggle("start")
        out = self.run_toggle("qr", "--size")
        cols, rows = out.stdout.split()
        self.assertTrue(int(cols) > 0 and int(rows) == 2, out.stdout)

    def test_qr_check_は_出せるかだけ調べる(self):
        self.fake_qr()
        self.run_toggle("start")
        out = self.run_toggle("qr", "--check")
        self.assertEqual((out.returncode, out.stdout), (0, ""))

    def test_qr_は_サーバーが止まっていれば_何も出さず失敗する(self):
        self.fake_qr()
        for args in (("qr",), ("qr", "--check")):
            out = self.run_toggle(*args)
            self.assertEqual((out.returncode, out.stdout), (1, ""), args)

    def test_qr_は_qrencode_が無ければ_失敗する(self):
        self.env["AGENT_WEB_QR_CMD"] = "no-such-qrencode-command"
        self.run_toggle("start")
        out = self.run_toggle("qr", "--check")
        self.assertEqual(out.returncode, 1)
        self.assertIn("qrencode", out.stderr)

    def test_qr_の引数が不正なら_使い方を出す(self):
        self.assertEqual(self.run_toggle("qr", "--bogus").returncode, 2)

    def test_print_host_は_いまの_LAN_側_IP_を出す(self):
        self.env["TMUX_AGENT_WEB_LAN_IP"] = "192.168.9.9"
        out = subprocess.run([str(SCRIPT), "--print-host"], env=self.env, capture_output=True, text=True, timeout=30)
        self.assertEqual(out.stdout.strip(), "192.168.9.9")

    def test_auto_自宅を離れたら_2回続けたときに止める(self):
        self.register_home(self.HOME_MAC)
        self.run_toggle("mode", "auto")
        self.assertTrue(self.running())
        self.set_network(self.OTHER_MAC)
        self.run_toggle("auto")
        self.assertTrue(self.running(), "1 回の判定だけでは止めない(ARP の一時的な欠落で落とさない)")
        self.run_toggle("auto")
        self.assertFalse(self.running())

    def test_auto_一時的に自宅でなくなっても_戻れば数え直す(self):
        self.register_home(self.HOME_MAC)
        self.run_toggle("mode", "auto")
        self.set_network(self.OTHER_MAC)
        self.run_toggle("auto")
        self.set_network(self.HOME_MAC)
        self.run_toggle("auto")  # 自宅に戻った: 数え直し
        self.set_network(self.OTHER_MAC)
        self.run_toggle("auto")
        self.assertTrue(self.running())

    def test_auto_離れた状態へモードを切り替えたら_すぐ止める(self):
        self.register_home(self.HOME_MAC)
        self.run_toggle("mode", "on")
        self.set_network(self.OTHER_MAC)
        self.run_toggle("mode", "auto")
        self.assertFalse(self.running())

    def test_auto_自宅が未登録なら_起動しない(self):
        proc = self.run_toggle("mode", "auto")
        self.assertIn("未登録", proc.stdout)
        self.assertFalse(self.running())
        self.run_toggle("auto")
        self.assertFalse(self.running())

    def test_auto_ネットワークを取得できなければ_自宅ではない(self):
        self.register_home(self.HOME_MAC)
        self.set_network()  # デフォルト経路が無い
        self.run_toggle("mode", "auto")
        self.assertFalse(self.running())

    def test_auto_は_モードが_auto_でなければ何もしない(self):
        self.register_home(self.HOME_MAC)
        self.run_toggle("mode", "off")
        self.run_toggle("auto")
        self.assertFalse(self.running())
        self.run_toggle("mode", "on")
        self.set_network(self.OTHER_MAC)
        self.run_toggle("auto")
        self.run_toggle("auto")
        self.assertTrue(self.running(), "on のときは、自宅でなくても止めない")

    def test_auto_判定が同時に走らないよう_ロックを見る(self):
        self.register_home(self.HOME_MAC)
        self.run_toggle("mode", "off")
        self.run_toggle("mode", "auto")  # 起動する
        self.run_toggle("stop")
        os.mkdir(os.path.join(self.tmp, "auto.lock"))  # 別のプロセスが判定中
        self.run_toggle("auto")
        self.assertFalse(self.running())

    def test_auto_の起動は_URL_をクリップボードへコピーしない(self):
        self.register_home(self.HOME_MAC)
        self.run_toggle("mode", "off")
        self.run_toggle("mode", "auto", "--notify")
        self.assertTrue(self.running())
        self.assertFalse(os.path.exists(self.clip), "auto の起動で、ほかのものをコピーしている最中のクリップボードを上書きしない")
        self.run_toggle("stop")
        self.run_toggle("auto", "--notify")
        self.assertTrue(self.running())
        self.assertFalse(os.path.exists(self.clip))

    def test_モード_on_の起動は_従来どおり_URL_をコピーする(self):
        self.run_toggle("mode", "on", "--notify")
        with open(self.clip) as f:
            self.assertTrue(f.read().startswith("http"))

    # --- 自宅の登録 ---

    def test_home_add_でいまのネットワークを登録して_status_で自宅と出る(self):
        self.assertIn("自宅ではありません", self.run_toggle("home").stdout)
        proc = self.run_toggle("home", "add")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("登録しました", proc.stdout)
        self.assertEqual(self.run_toggle("home", "list").stdout.split(), [self.HOME_MAC])
        self.assertIn("自宅です", self.run_toggle("home", "status").stdout)

    def test_home_登録ファイルは_本人だけが読める(self):
        self.run_toggle("home", "add")
        self.assertEqual(os.stat(self.home).st_mode & 0o777, 0o600)
        self.assertEqual(os.stat(os.path.dirname(self.home)).st_mode & 0o777, 0o700)

    def test_home_add_は何度やっても重複しない(self):
        self.run_toggle("home", "add")
        again = self.run_toggle("home", "add")
        self.assertIn("登録済み", again.stdout)
        self.assertEqual(self.run_toggle("home", "list").stdout.split(), [self.HOME_MAC])

    def test_home_remove_は_いまのネットワークだけ外す(self):
        self.register_home(self.HOME_MAC, self.OTHER_MAC)
        proc = self.run_toggle("home", "remove")
        self.assertIn("外しました", proc.stdout)
        self.assertEqual(self.run_toggle("home", "list").stdout.split(), [self.OTHER_MAC])
        self.assertIn("登録されていません", self.run_toggle("home", "remove").stdout)

    def test_home_toggle_は_登録済みなら外し_未登録なら登録する(self):
        self.assertIn("登録しました", self.run_toggle("home", "toggle").stdout)
        self.assertIn("外しました", self.run_toggle("home", "toggle").stdout)
        self.assertEqual(self.run_toggle("home", "list").stdout.split(), [])

    def test_home_複数の自宅を登録できて_どれかに一致すれば自宅(self):
        self.register_home(self.OTHER_MAC)
        self.assertIn("自宅ではありません", self.run_toggle("home", "status").stdout)
        self.run_toggle("home", "add")
        self.set_network(self.OTHER_MAC)
        self.assertIn("自宅です", self.run_toggle("home", "status").stdout)
        self.set_network(self.HOME_MAC)
        self.assertIn("自宅です", self.run_toggle("home", "status").stdout)

    def test_home_MAC_の書き方の違いをそろえる(self):
        # arp は先頭の 0 を省く(0:e0:4c:44:29:79)。大文字小文字も区別しない
        self.set_network("0:E0:4C:44:29:79")
        self.register_home("00:e0:4c:44:29:79")
        self.assertIn("自宅です", self.run_toggle("home", "status").stdout)

    def test_home_登録ファイルのコメントと空行は無視する(self):
        os.makedirs(os.path.dirname(self.home), exist_ok=True)
        with open(self.home, "w") as f:
            f.write(f"# メモ\n\n   {self.HOME_MAC.upper()}   # 自宅\n")
        self.assertEqual(self.run_toggle("home", "list").stdout.split(), [self.HOME_MAC])

    def test_home_ネットワークを取得できなければ_登録しない(self):
        self.set_network()
        proc = self.run_toggle("home", "add")
        self.assertEqual(proc.returncode, 1)
        self.assertFalse(os.path.exists(self.home))

    def test_home_末尾に改行の無い登録ファイルにも_行をつなげずに足す(self):
        os.makedirs(os.path.dirname(self.home), exist_ok=True)
        with open(self.home, "w") as f:
            f.write(self.OTHER_MAC)  # 改行なし
        self.run_toggle("home", "add")
        self.assertEqual(sorted(self.run_toggle("home", "list").stdout.split()), sorted([self.OTHER_MAC, self.HOME_MAC]))

    def test_本物のネットワークの取得でも_落ちない(self):
        env = {k: v for k, v in self.env.items() if k != "AGENT_WEB_NETWORK_CMD"}
        proc = subprocess.run([str(TOGGLE), "home", "status"], env=env, capture_output=True, text=True, timeout=30)
        self.assertIn(proc.returncode, (0, 1), proc.stderr)
        self.assertNotIn("command not found", proc.stderr)

if __name__ == "__main__":
    unittest.main()
