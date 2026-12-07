# AI setup (picks the moments and writes titles)

The clipper sends the video's transcript to Claude, which picks the best moments and writes
the hook, title, description and hashtags. There are two ways to connect it. Choose one.

## Option A: Claude Code with your Claude plan (default, no API key)

Uses your existing Claude subscription (Pro or Max). In `config.yaml`: `llm_model: claude-code`.

1. Install Claude Code: https://code.claude.com/docs/en/setup
   - Windows (PowerShell): `irm https://claude.ai/install.ps1 | iex`
   - Linux / macOS: `curl -fsSL https://claude.ai/install.sh | bash`
2. Open a new terminal and run `claude` once, sign in, then type `/exit`.
3. Check: `claude -p "say hi"` prints a reply.

The daily run calls `claude -p` for you in the background. Each clip uses one short request.

## Option B: an API key

Pay per use instead of using a plan. In `config.yaml` set a model name, for example
`llm_model: anthropic/claude-sonnet-5.5`, and put the key in the `.env` file:

```
AI_GATEWAY_API_KEY=your-key
```

The default endpoint is the Vercel AI Gateway (any OpenAI-compatible endpoint works: set
`AI_GATEWAY_BASE_URL` in `.env`).
