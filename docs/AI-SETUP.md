# AI setup (picks the moments and writes titles)

ClipPilot sends the video's transcript to an AI, which picks the best moments and writes
the hook, title, description and hashtags. Pick it in the panel under **Settings > AI agent**
(or `llm_model` in `config.yaml`). Claude is the default. You can also set a **Backup AI**
(`llm_fallback`): when the main one fails or hits its limit, the same request goes to the backup.
Each agent row has a **Test** button that sends a tiny prompt.

## Option A: Claude Code with your Claude plan (default, no API key)

Uses your existing Claude subscription (Pro or Max). In `config.yaml`: `llm_model: claude-code`.

1. Install Claude Code: https://code.claude.com/docs/en/setup
   - Windows (PowerShell): `irm https://claude.ai/install.ps1 | iex`
   - Linux / macOS: `curl -fsSL https://claude.ai/install.sh | bash`
2. Open a new terminal and run `claude` once, sign in, then type `/exit`.
3. Check: `claude -p "say hi"` prints a reply.

The daily run calls `claude -p` for you in the background. Each clip uses one short request.

## Option C: OpenAI Codex CLI with your ChatGPT plan

`llm_model: codex`

1. Install: `npm i -g @openai/codex` (needs Node.js).
2. Run `codex` once in a terminal, choose **Sign in with ChatGPT**, then exit.
3. Check: `codex exec --skip-git-repo-check "say hi"` prints a reply.

ClipPilot runs `codex exec` with a read-only sandbox and saves no sessions. It can also do the
Create frame check (the stills are attached as images).

## Option D: Google Antigravity CLI (agy)

`llm_model: antigravity`

1. Install the Antigravity CLI from https://antigravity.google (the command is `agy`).
2. Run `agy` once in a terminal and sign in with Google.
3. Check: `agy -p "say hi"` prints a reply.

ClipPilot runs `agy -p --output-format json`; long prompts are saved to a temp file that agy is asked
to read. Known issue: agy sometimes prints nothing when another program runs it; ClipPilot then reads
agy's saved answer from `~/.gemini/antigravity-cli`. If it still fails, set a Backup AI. The Create
frame check is skipped with Antigravity.

## Option E: OpenCode CLI (any provider, or free OpenCode Zen models)

`llm_model: opencode`

1. Install: `npm i -g opencode-ai` (needs Node.js), or see https://opencode.ai.
2. Sign in to a provider with `opencode auth login` (Anthropic, OpenAI, GitHub Copilot, OpenRouter
   and many more), or skip this and use one of OpenCode Zen's free models.
3. Optional: pick the model in **Settings > AI agent > OpenCode model** (`opencode_model` in
   `config.yaml`), written as `provider/model`, e.g. `opencode/big-pickle`. `opencode models` lists
   what you can use. Empty = OpenCode's own default model.
4. Check: `opencode run "say hi"` prints a reply.

ClipPilot runs `opencode run --format json` in an empty temp folder with the prompt on stdin, and
denies file edits, shell commands, web access and subagents for that run (reading files stays allowed). OpenCode 2.x is run with
`--standalone --archived` (its background service ignores per-run permissions); 1.x with `--dir`. OpenCode keeps its own session
history (`opencode session list`). The Create frame check is skipped with OpenCode.

## Option B: an API key

Pay per use instead of using a plan. In `config.yaml` set a model name, for example
`llm_model: anthropic/claude-sonnet-5.5`, and put the key in the `.env` file:

```
AI_GATEWAY_API_KEY=your-key
```

The default endpoint is the Vercel AI Gateway (any OpenAI-compatible endpoint works: set
`AI_GATEWAY_BASE_URL` in `.env`).
