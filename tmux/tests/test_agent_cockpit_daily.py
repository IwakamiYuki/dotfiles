"""cockpit の「Daily ダッシュボード表示」(tmux-agent-cockpit view / tmux-agent-cockpit-slot) のテスト。

専用ソケット（tmux -S <一時ソケット>）の別 tmux サーバーだけを使い、本物の tmux-agent-cockpit と slot を動かす。
普段使っている tmux のサーバーには触れない（kill-server も一時ソケットを明示する）。
ソケットのパスは長いと接続できないので、短い /tmp 直下の一時ディレクトリに置く。
"""
import json
import os
import shutil
import subprocess
import tempfile
import time
import unittest

SCRIPTS = os.path.join(os.path.dirname(__file__), "..", "scripts")
COCKPIT = os.path.join(SCRIPTS, "tmux-agent-cockpit")
SLOT = os.path.join(SCRIPTS, "tmux-agent-cockpit-slot")
TIMEOUT_SEC = 8


class CockpitDailyTest(unittest.TestCase):
    WIDTH = 100

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="cpd.", dir="/tmp")
        self.sock = os.path.join(self.dir, "s")
        self.addCleanup(self.cleanup)
        self.make_daily_fixture()
        self.make_fake_icalbuddy()
        env = dict(os.environ)
        env.pop("TMUX", None)
        env.update(
            AGENT_DAILY_DIR=os.path.join(self.dir, "daily"),
            AGENT_DAILY_CLAUDE_PROJECTS=os.path.join(self.dir, "claude"),
            AGENT_DAILY_CODEX_SESSIONS=os.path.join(self.dir, "codex"),
            AGENT_DAILY_TITLE_DIR=os.path.join(self.dir, "titles"),
            AGENT_DAILY_NO_TMUX="1",
            AGENT_DAILY_TIMELINE_CACHE=os.path.join(self.dir, "timeline-cache.json"),  # 本物のキャッシュを書き換えない
            AGENT_CALENDAR_ICALBUDDY=os.path.join(self.dir, "fake-icalbuddy"),
            AGENT_CALENDAR_CACHE=os.path.join(self.dir, "calendar-cache.txt"),
        )
        env.update(self.extra_env())
        os.makedirs(env["AGENT_DAILY_TITLE_DIR"])
        # サーバーは最初のクライアントの環境を引き継ぐ。slot（ダッシュボードを描く）はこの環境で動く
        subprocess.run(
            ["tmux", "-S", self.sock, "-f", "/dev/null", "new-session", "-d", "-s", "t", "-x", str(self.WIDTH), "-y", "30",
             "-n", "cockpit", f"'{SLOT}'"],
            check=True, env=env,
        )
        self.slot = self.tmux("display-message", "-p", "-t", "t:cockpit.0", "#{pane_id}").stdout.strip()
        self.tmux("set-option", "-w", "-t", "t:cockpit", "@agent_cockpit", "1")
        self.tmux("set-option", "-w", "-t", "t:cockpit", "@agent_cockpit_slot", self.slot)
        self.tmux("set-option", "-p", "-t", self.slot, "@agent_cockpit_slot_pane", "1")
        # Agent の代わりの pane（別 window）
        self.tmux("new-window", "-d", "-t", "t:", "-n", "work", "cat")
        self.agent = self.tmux("display-message", "-p", "-t", "t:work.0", "#{pane_id}").stdout.strip()

    def extra_env(self):
        """サーバー(slot)の環境へ足すもの。サブクラスが差し替える。"""
        return {}

    def cleanup(self):
        subprocess.run(["tmux", "-S", self.sock, "kill-server"], capture_output=True)  # 一時ソケットのサーバーだけ
        shutil.rmtree(self.dir, ignore_errors=True)

    def make_daily_fixture(self):
        """4 時間前に更新したノートと、10 分前に動いた Claude のセッション 1 つ。"""
        daily = os.path.join(self.dir, "daily")
        os.makedirs(daily)
        note = os.path.join(daily, time.strftime("%Y-%m-%d") + ".md")
        with open(note, "w") as f:
            f.write("## やったこと\n\n- 朝のメモ\n")
        old = time.time() - 4 * 3600
        os.utime(note, (old, old))
        proj = os.path.join(self.dir, "claude", "p")
        os.makedirs(proj)
        session = os.path.join(proj, "s1.jsonl")
        with open(session, "w") as f:
            f.write(json.dumps({"type": "user", "cwd": "/w/myrepo"}) + "\n")
            f.write(json.dumps({"type": "ai-title", "aiTitle": "ダッシュボード検証用の作業"}) + "\n")
        recent = time.time() - 600
        os.utime(session, (recent, recent))

    def make_fake_icalbuddy(self):
        """明日の 10:00 の予定が 1 つだけ返る、偽の icalBuddy(予定表の画面の確認用。本物のカレンダーには触れない)。"""
        tomorrow = time.strftime("%Y-%m-%d", time.localtime(time.time() + 86400))
        path = os.path.join(self.dir, "fake-icalbuddy")
        with open(path, "w") as f:
            f.write(f"#!/bin/sh\necho '{tomorrow} at 10:00 - 11:00 ¦ カレンダー検証用の予定'\n")
        os.chmod(path, 0o755)

    def tmux(self, *args):
        return subprocess.run(["tmux", "-S", self.sock, *args], capture_output=True, text=True)

    def cockpit(self, *args):
        """tmux-agent-cockpit を、サーバーの中(run-shell。TMUX が設定される)で実行する。"""
        return self.tmux("run-shell", f"'{COCKPIT}' " + " ".join(args))

    def view_option(self):
        return self.tmux("show-options", "-wqv", "-t", "t:cockpit", "@agent_cockpit_view").stdout.strip()

    def shown_option(self):
        return self.tmux("show-options", "-wqv", "-t", "t:cockpit", "@agent_cockpit_shown").stdout.strip()

    def pane_window(self, pane):
        return self.tmux("display-message", "-p", "-t", pane, "#{window_name}").stdout.strip()

    def wait_for(self, pane, text):
        deadline = time.time() + TIMEOUT_SEC
        screen = ""
        while time.time() < deadline:
            screen = self.tmux("capture-pane", "-p", "-t", pane).stdout
            if text in screen:
                return screen
            time.sleep(0.2)
        self.fail(f"{text!r} が {pane} に出ませんでした:\n{screen}")

    def test_view_daily_で_slot_が_ダッシュボードを描く(self):
        self.cockpit("view", "daily")
        self.assertEqual(self.view_option(), "daily")
        screen = self.wait_for(self.slot, "Daily Note")
        self.assertIn("ダッシュボード検証用の作業", screen)
        self.assertIn("myrepo", screen)
        self.assertIn("4h", screen)

    def test_view_calendar_で_slot_が_予定表を描く(self):
        self.cockpit("view", "calendar")
        self.assertEqual(self.view_option(), "calendar")
        screen = self.wait_for(self.slot, "カレンダー検証用の予定")
        self.assertIn("10:00-11:00", screen)
        self.assertIn("会議を開く", screen)

    def test_view_calendar_も_表示中の_Agent_を元の_window_へ戻し_show_で解除される(self):
        self.cockpit("show", self.agent)
        self.cockpit("view", "calendar")
        self.assertEqual(self.shown_option(), "")
        self.assertEqual(self.pane_window(self.agent), "work")
        self.wait_for(self.slot, "カレンダー検証用の予定")
        self.cockpit("show", self.agent)
        self.assertEqual(self.view_option(), "")

    def test_ダッシュボードには_操作のヒントが出る(self):
        self.cockpit("view", "daily")
        screen = self.wait_for(self.slot, "Daily Note")
        self.assertIn("Obsidian", screen)

    def test_view_daily_は_表示中の_Agent_を元の_window_へ戻す(self):
        self.cockpit("show", self.agent)
        self.assertEqual(self.pane_window(self.agent), "cockpit")
        self.assertEqual(self.shown_option(), self.agent)
        self.cockpit("view", "daily")
        self.assertEqual(self.shown_option(), "")
        self.assertEqual(self.pane_window(self.agent), "work")
        self.assertEqual(self.pane_window(self.slot), "cockpit")
        self.wait_for(self.slot, "Daily Note")

    def test_show_で_Agent_を出すと_ダッシュボード表示は解除される(self):
        self.cockpit("view", "daily")
        self.wait_for(self.slot, "Daily Note")
        self.cockpit("show", self.agent)
        self.assertEqual(self.view_option(), "")
        self.assertEqual(self.pane_window(self.agent), "cockpit")

    def test_view_none_で_ダッシュボードを閉じる(self):
        self.cockpit("view", "daily")
        self.wait_for(self.slot, "Daily Note")
        self.cockpit("view", "none")
        self.assertEqual(self.view_option(), "")
        self.wait_for(self.slot, "Agent cockpit")

    def test_ダッシュボードの後の_slot_は_cockpit_を出たら_通常の目印に戻る(self):
        self.cockpit("view", "daily")
        self.wait_for(self.slot, "Daily Note")
        self.cockpit("show", self.agent)  # slot は Agent の元の window へ移る
        screen = self.wait_for(self.slot, "cockpit に表示中")
        self.assertNotIn("Daily Note", screen)


if __name__ == "__main__":
    unittest.main()


class CockpitWorkClickTest(CockpitDailyTest):
    """予定表の「作業」の列のブロックをクリックすると、そのセッションが動いていれば、その Agent を右の枠へ出す。"""

    WIDTH = 160
    SESSION = "sess-click-1"
    TITLE = "クリック検証の作業"

    def extra_env(self):
        now = int(time.time())
        with open(os.path.join(self.dir, "timeline.json"), "w") as f:
            json.dump([{"agent": "Claude", "repo": "proj", "title": self.TITLE, "session": self.SESSION, "start": now - 1800, "end": now - 300}], f)
        self.agents_file = os.path.join(self.dir, "agents.json")
        with open(self.agents_file, "w") as f:
            f.write("[]")
        for name, src in (("fake-timeline", "timeline.json"), ("fake-agents", "agents.json")):
            path = os.path.join(self.dir, name)
            with open(path, "w") as f:
                f.write(f"#!/bin/sh\ncat {os.path.join(self.dir, src)}\n")
            os.chmod(path, 0o755)
        return {"AGENT_CALENDAR_TIMELINE_CMD": os.path.join(self.dir, "fake-timeline"),
                "AGENT_CALENDAR_AGENTS_CMD": os.path.join(self.dir, "fake-agents")}

    def setUp(self):
        super().setUp()
        self.tmux("split-window", "-d", "-hb", "-l", "20", "-t", self.slot, "cat")  # sidebar の代わり(左端。slot の幅を削りすぎない)
        self.sidebar = self.tmux("list-panes", "-t", "t:cockpit", "-F", "#{pane_id}").stdout.split()[0]
        self.tmux("set-option", "-p", "-t", self.sidebar, "@agent_sidebar", "1")
        self.cockpit("view", "calendar")

    def run_agent(self, session):
        with open(self.agents_file, "w") as f:
            json.dump([{"pane": self.agent, "sessionId": session}], f)

    def block_position(self):
        """作業のブロックのタイトルの、画面の座標(行・桁。どちらも 1 始まり)。"""
        import unicodedata
        screen = self.wait_for(self.slot, self.TITLE)
        for i, line in enumerate(screen.splitlines()):
            if self.TITLE in line:
                head = line[:line.index(self.TITLE)]
                return i + 1, sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in head) + 1
        self.fail(screen)

    def click(self, row, col, release=True):
        self.tmux("send-keys", "-t", self.slot, "-l", f"\033[<0;{col};{row}M" + (f"\033[<0;{col};{row}m" if release else ""))

    def wait_shown(self, expected):
        deadline = time.time() + TIMEOUT_SEC
        while time.time() < deadline:
            if self.shown_option() == expected:
                return
            time.sleep(0.2)
        self.fail(f"@agent_cockpit_shown が {expected!r} になりませんでした(いま {self.shown_option()!r})")

    def test_動いているセッションのブロックをクリックすると_その_Agent_が右の枠に出てフォーカスされる(self):
        self.run_agent(self.SESSION)
        row, col = self.block_position()
        self.click(row, col)
        self.wait_shown(self.agent)
        self.assertEqual(self.pane_window(self.agent), "cockpit")
        self.assertEqual(self.view_option(), "")  # 予定表は解除される
        self.assertEqual(self.tmux("show-options", "-pqv", "-t", self.sidebar, "@agent_new_pane").stdout.strip(), self.agent)  # sidebar の選択が追従する
        self.assertEqual(self.tmux("display-message", "-p", "-t", "t:cockpit", "#{pane_id}").stdout.strip(), self.agent)  # フォーカス

    def test_もう動いていないセッションのブロックは_何も出さない(self):
        self.run_agent("another-session")
        row, col = self.block_position()
        self.click(row, col)
        time.sleep(2)
        self.assertEqual(self.shown_option(), "")
        self.assertEqual(self.view_option(), "calendar")
        self.assertEqual(self.pane_window(self.agent), "work")

    def test_ブロックの外のクリックと_ボタンを離す操作では_何もしない(self):
        self.run_agent(self.SESSION)
        row, col = self.block_position()
        self.click(row, 3)  # 時刻の欄の近く(ブロックの外)
        self.tmux("send-keys", "-t", self.slot, "-l", f"\033[<0;{col};{row}m")  # 離しただけ
        self.tmux("send-keys", "-t", self.slot, "-l", f"\033[<64;{col};{row}M")  # ホイール
        time.sleep(2)
        self.assertEqual(self.shown_option(), "")

    def test_予定表の間だけマウスを受け取る(self):
        self.wait_for(self.slot, self.TITLE)
        self.assertEqual(self.tmux("display-message", "-p", "-t", self.slot, "#{mouse_any_flag}").stdout.strip(), "1")
        self.cockpit("view", "none")
        deadline = time.time() + TIMEOUT_SEC
        while time.time() < deadline and self.tmux("display-message", "-p", "-t", self.slot, "#{mouse_any_flag}").stdout.strip() != "0":
            time.sleep(0.2)
        self.assertEqual(self.tmux("display-message", "-p", "-t", self.slot, "#{mouse_any_flag}").stdout.strip(), "0")


# 親のテストは、親のクラスで走らせる(ここでは「作業」の列のテストだけ)
for _name in [n for n in dir(CockpitDailyTest) if n.startswith("test_") and n not in vars(CockpitWorkClickTest)]:
    setattr(CockpitWorkClickTest, _name, None)
