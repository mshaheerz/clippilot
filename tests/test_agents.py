"""AI agents: Claude Code, Codex, Antigravity, OpenCode CLIs, backup agent, Settings validation (no real CLI is run)."""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from clipper import ai, agents


def done(code=0, out="", err=""):
    return subprocess.CompletedProcess([], code, out, err)


class AgentKeyTests(unittest.TestCase):
    def test_keys_and_names(self):
        self.assertEqual(agents.agent_key("claude"), "claude-code")
        self.assertEqual(agents.agent_key("AGY"), "antigravity")
        self.assertEqual(agents.agent_key("codex"), "codex")
        self.assertIsNone(agents.agent_key("anthropic/claude-sonnet-5.5"))
        self.assertEqual(ai.ai_name("codex"), "Codex")
        self.assertEqual(ai.ai_name("antigravity"), "Antigravity")
        self.assertEqual(ai.ai_name("claude-code"), "Claude")
        self.assertEqual(ai.ai_name("openai/gpt-5"), "gpt-5")
        self.assertEqual(agents.agent_key("opencode-ai"), "opencode")
        self.assertEqual(ai.ai_name("opencode"), "OpenCode")


class CodexTests(unittest.TestCase):
    def test_prompt_on_stdin_answer_from_file(self):
        def fake(cmd, **kw):
            self.assertEqual(cmd[:2], ["/bin/codex", "exec"])
            self.assertIn("read-only", cmd)
            self.assertEqual(kw["input"], "PROMPT")
            Path(cmd[cmd.index("-o") + 1]).write_text('{"a": 1}', encoding="utf-8")
            self.assertEqual(cmd[cmd.index("-o") + 2], "-")
            self.assertEqual(cmd[-2:], ["-i", "x.jpg"])
            return done(out="progress lines")
        with mock.patch.object(ai, "find_exe", return_value="/bin/codex"), \
                mock.patch.object(ai.subprocess, "run", side_effect=fake):
            self.assertEqual(ai.chat_codex("PROMPT", images=["x.jpg"]), '{"a": 1}')

    def test_failure_raises(self):
        with mock.patch.object(ai, "find_exe", return_value="/bin/codex"), \
                mock.patch.object(ai.subprocess, "run", return_value=done(1, err="Not logged in")):
            with self.assertRaisesRegex(RuntimeError, "Not logged in"):
                ai.chat_codex("x")

    def test_missing_cli_says_how_to_install(self):
        with mock.patch.object(ai, "find_exe", return_value=None):
            with self.assertRaisesRegex(RuntimeError, "npm i -g @openai/codex"):
                ai.chat_codex("x")


class AntigravityTests(unittest.TestCase):
    def run_agy(self, prompt, result, exe="/bin/agy"):
        seen = {}
        def fake(cmd, **kw):
            seen["cmd"], seen["cwd"] = cmd, kw["cwd"]
            seen["file"] = (Path(kw["cwd"]) / "prompt.md").read_text(encoding="utf-8") \
                if (Path(kw["cwd"]) / "prompt.md").exists() else None
            self.assertIs(kw["stdin"], subprocess.DEVNULL)
            return result
        with mock.patch.object(ai, "find_exe", return_value=exe), \
                mock.patch.object(ai.subprocess, "run", side_effect=fake):
            return ai.chat_antigravity(prompt), seen

    def test_json_envelope(self):
        text, seen = self.run_agy("short", done(out=json.dumps({"status": "SUCCESS", "response": "hello"})))
        self.assertEqual(text, "hello")
        self.assertEqual(seen["cmd"][1:3], ["-p", "short"])
        self.assertIsNone(seen["file"])

    def test_long_prompt_or_cmd_shim_goes_to_a_file(self):
        _, seen = self.run_agy("x" * (ai.AGY_INLINE_MAX + 1), done(out='{"response": "ok"}'))
        self.assertEqual(len(seen["file"]), ai.AGY_INLINE_MAX + 1)
        self.assertIn("prompt.md", seen["cmd"][2])
        _, seen = self.run_agy("a & b", done(out='{"response": "ok"}'), exe="C:/npm/agy.cmd")
        self.assertEqual(seen["file"], "a & b")

    def test_error_status_raises(self):
        with self.assertRaisesRegex(RuntimeError, "quota"):
            self.run_agy("x", done(out=json.dumps({"status": "ERROR", "response": "", "error": {"message": "quota"}})))

    def test_silent_stdout_reads_saved_answer(self):
        with tempfile.TemporaryDirectory() as home:
            base = Path(home) / ".gemini" / "antigravity-cli"
            def fake(cmd, **kw):
                (base / "cache").mkdir(parents=True)
                (base / "cache" / "last_conversations.json").write_text(json.dumps({kw["cwd"]: "c1"}))
                logs = base / "brain" / "c1" / ".system_generated" / "logs"
                logs.mkdir(parents=True)
                (logs / "transcript.jsonl").write_text(json.dumps({"type": "PLANNER_RESPONSE", "content": "saved"}) + "\n")
                return done(out="")
            with mock.patch.object(ai, "find_exe", return_value="/bin/agy"), \
                    mock.patch.object(ai.subprocess, "run", side_effect=fake), \
                    mock.patch.object(ai.Path, "home", return_value=Path(home)):
                self.assertEqual(ai.chat_antigravity("x"), "saved")


def oc_events(*evs):
    return "\n".join(json.dumps(e) for e in evs) + "\n"


class OpenCodeTests(unittest.TestCase):
    V1_HELP = "opencode run [message..]\n  --format  json\n  --dir  directory to run in\n  --port"
    V2_HELP = "USAGE opencode run\n  --archived  Create the session archived\n  --standalone  private server\n  --server"

    def setUp(self):
        ai._OPENCODE_FLAGS.clear()

    def run_oc(self, result, model=None, config=None, help_text=V1_HELP):
        seen = {}
        def fake(cmd, **kw):
            seen["cmd"], seen["kw"] = cmd, kw
            return result
        with mock.patch.object(ai, "find_exe", return_value="/bin/opencode"), \
                mock.patch.object(ai.subprocess, "run", return_value=done(out=help_text)), \
                mock.patch.object(ai, "_run_tree", side_effect=fake), \
                mock.patch("clipper.common.load_config", return_value=config or {}):
            return ai.chat_opencode("PROMPT", model=model), seen

    def test_prompt_on_stdin_read_only_answer_from_events(self):
        out = oc_events({"type": "step_start", "part": {"type": "step-start"}},
                        {"type": "text", "part": {"id": "p1", "type": "text", "text": '{"a": 1}'}},
                        {"type": "step_finish", "part": {"type": "step-finish"}})
        text, seen = self.run_oc(done(out=out), config={"opencode_model": "opencode/big-pickle"})
        self.assertEqual(text, '{"a": 1}')
        cmd, kw = seen["cmd"], seen["kw"]
        self.assertEqual(cmd[:4], ["/bin/opencode", "run", "--format", "json"])
        self.assertEqual(cmd[-2:], ["-m", "opencode/big-pickle"])
        self.assertEqual(kw["input"], "PROMPT")
        self.assertNotIn("PROMPT", cmd)
        self.assertEqual(cmd[cmd.index("--dir") + 1], kw["cwd"])
        perm = json.loads(kw["env"]["OPENCODE_CONFIG_CONTENT"])["permission"]
        self.assertEqual({perm[k] for k in ("edit", "write", "bash", "execute", "subagent", "webfetch")}, {"deny"})
        self.assertNotIn("*", perm)
        self.assertNotIn("read", perm)

    def test_opencode_2_uses_standalone_archived_and_no_dir(self):
        out = oc_events({"type": "step_start"}, {"type": "text", "part": {"id": "a", "text": "OK"}})
        text, seen = self.run_oc(done(out=out), config={}, help_text=self.V2_HELP)
        self.assertEqual(text, "OK")
        self.assertEqual(seen["cmd"], ["/bin/opencode", "run", "--standalone", "--archived", "--format", "json"])

    def test_opencode_2_error_message(self):
        out = oc_events({"type": "error", "error": {"type": "provider.free-limit", "message": "Free usage limit reached", "status": 429}})
        with self.assertRaisesRegex(RuntimeError, "Free usage limit reached"):
            self.run_oc(done(1, out=out), help_text=self.V2_HELP)

    def test_error_shows_stderr_not_help_text(self):
        with self.assertRaisesRegex(RuntimeError, "Unrecognized flag: --dir"):
            self.run_oc(done(1, out="USAGE ... long help ... --server string", err="ERROR\n  Unrecognized flag: --dir"))
        self.assertEqual(ai._OPENCODE_FLAGS, {})   # flags are read again next time

    def test_default_model_and_only_last_step(self):
        out = oc_events({"type": "step_start"}, {"type": "text", "part": {"id": "a", "text": "let me look"}},
                        {"type": "step_start"}, {"type": "text", "part": {"id": "b", "text": "final"}})
        text, seen = self.run_oc(done(out=out), config={"opencode_model": "not a model"})
        self.assertEqual(text, "final")
        self.assertNotIn("-m", seen["cmd"])

    def test_error_event_raises(self):
        out = oc_events({"type": "error", "error": {"name": "APIError", "data": {"message": "invalid token"}}})
        with self.assertRaisesRegex(RuntimeError, "invalid token"):
            self.run_oc(done(out=out))

    def test_missing_cli_says_how_to_install(self):
        with mock.patch.object(ai, "find_exe", return_value=None):
            with self.assertRaisesRegex(RuntimeError, "npm i -g opencode-ai"):
                ai.chat_opencode("x", model="")

    @unittest.skipIf(ai.os.name == "nt", "uses sh")
    def test_timeout_kills_the_whole_tree(self):
        import time
        t = time.time()
        # the shell starts a child that keeps stdout open (like opencode.cmd -> opencode.exe)
        with self.assertRaises(subprocess.TimeoutExpired):
            ai._run_tree(["sh", "-c", "sleep 30 & sleep 30"], input="", timeout=1)
        self.assertLess(time.time() - t, 15)

    def test_chat_routes_to_opencode(self):
        with mock.patch.object(ai, "chat_opencode", return_value="hi") as m:
            self.assertEqual(ai._chat_one("opencode", "p"), "hi")
        m.assert_called_once()


class FallbackTests(unittest.TestCase):
    def test_backup_agent_gets_the_prompt(self):
        calls = []
        def one(model, prompt, timeout=ai.TIMEOUT):
            calls.append(model)
            if model == "claude-code":
                raise RuntimeError("usage limit")
            return "from " + model
        with mock.patch.object(ai, "_chat_one", side_effect=one), \
                mock.patch("clipper.common.load_config", return_value={"llm_fallback": "codex"}), \
                mock.patch.object(ai, "progress"), mock.patch.object(ai, "log"):  # log: never write to the real data/
            self.assertEqual(ai.chat("claude-code", "p"), "from codex")
        self.assertEqual(calls, ["claude-code", "codex"])

    def test_no_backup_or_same_agent_raises(self):
        for fb in ("", "claude-code"):
            with mock.patch.object(ai, "_chat_one", side_effect=RuntimeError("down")), \
                    mock.patch("clipper.common.load_config", return_value={"llm_fallback": fb}):
                with self.assertRaises(RuntimeError):
                    ai.chat("claude-code", "p")


class SettingsTests(unittest.TestCase):
    def test_validation(self):
        from clipper import webpanel
        self.assertEqual(webpanel.VALIDATE["llm_model"]("codex"), "codex")
        self.assertEqual(webpanel.VALIDATE["llm_model"]("agy"), "antigravity")
        self.assertEqual(webpanel.VALIDATE["llm_model"]("anthropic/claude-sonnet-5.5"), "anthropic/claude-sonnet-5.5")
        self.assertEqual(webpanel.VALIDATE["llm_fallback"]("none"), "")
        with self.assertRaises(ValueError):
            webpanel.VALIDATE["llm_model"]("rm -rf /")
        with self.assertRaises(ValueError):
            webpanel.VALIDATE["llm_fallback"]("gpt")
        self.assertEqual(webpanel.VALIDATE["llm_fallback"]("opencode"), "opencode")
        self.assertEqual(webpanel.VALIDATE["opencode_model"](" opencode/big-pickle "), "opencode/big-pickle")
        self.assertEqual(webpanel.VALIDATE["opencode_model"](""), "")
        with self.assertRaises(ValueError):
            webpanel.VALIDATE["opencode_model"]("big pickle; rm")

    def test_agents_info_lists_all_four(self):
        with mock.patch.object(agents, "find_exe", return_value=None):  # whatever this PC has installed
            info = agents.agents_info()
        self.assertEqual([a["key"] for a in info], ["claude-code", "codex", "antigravity", "opencode"])
        self.assertFalse(any(a["installed"] for a in info))


class FrameCheckTests(unittest.TestCase):
    def test_codex_sees_the_stills(self):
        from clipper.create import stylekit
        with mock.patch.object(ai, "find_exe", return_value="/bin/codex"), \
                mock.patch.object(ai, "chat_codex", return_value='{"ok": false, "problems": ["text cut off"]}') as cx, \
                mock.patch("clipper.common.progress"):
            r = stylekit.check({"llm_model": "codex"}, ["a.jpg", "b.jpg"])
        self.assertEqual(r, {"ok": False, "problems": ["text cut off"], "by": "Codex"})
        self.assertEqual(cx.call_args.kwargs["images"], ["a.jpg", "b.jpg"])

    def test_antigravity_skips_it(self):
        from clipper.create import stylekit
        with mock.patch.object(ai, "find_exe", return_value="/bin/agy"):
            self.assertIsNone(stylekit.check({"llm_model": "antigravity"}, ["a.jpg"]))
            self.assertIsNone(stylekit.check({"llm_model": "opencode"}, ["a.jpg"]))


if __name__ == "__main__":
    unittest.main()
