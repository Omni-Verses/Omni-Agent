# Web interface

`omni-agent web` starts a local web interface for the standalone agent. You add files, look at what Sense reads
from them, ask questions in a conversation and follow each step of the agent. The server uses only the Python
standard library, and the page loads nothing from other hosts.

![The web interface: an answer with the plot the agent made, and a follow-up question](assets/web_ui.png)

## Start

```bash
omni-agent web
```

This serves the interface at <http://127.0.0.1:3080> and opens it in your browser. Conversations are saved
under `./runs` (one run directory each, as with `omni-agent chat`). Stop the server with Ctrl-C.

| option | default | meaning |
|---|---|---|
| `--host` | `127.0.0.1` | address to bind; see [Remote use](#remote-use) before changing it |
| `--port` | `3080` | port |
| `--no-open` | off | do not open a browser window |
| `--token` | none | access token; also `$OMNI_AGENT_WEB_TOKEN` |
| `--runs-dir` | `runs` | parent of the conversation run directories |
| `--lang` | `en` | interface and prompt language at start (`en` or `zh`); can be changed in the page |
| `--python`, `--experts-python` | | interpreters for `run_python` and the Sense workers, and for the experts (as for `run`) |
| `--max-upload-mb` | `1024` | size limit of one uploaded file |
| `--env` | `./.env` | `.env` file to load |

The model backend is configured as for the other commands (see [Model backend](guide.md#3-model-backend)):
`OPENAI_API_KEY` and `OPENAI_BASE_URL` (or the key of another provider) from the environment or `.env` are
used without any setting in the page. `$OMNI_AGENT_MODEL` sets the default model.

## Walkthrough

**1. Settings.** The page starts empty. Settings (bottom left) holds the provider, model, base URL, API key,
the preset for new conversations and the language. When a key is found in the environment, the API key field
can stay empty.

![Empty page with the settings dialog](assets/usage_1_settings.png)

**2. Add files and open them.** Drop files or whole folders anywhere on the page, or use Add files and Add
folder (a DICOM series is added as its folder). *Open with Sense* shows the format and perception cards and
the overview images of each file. It calls no model and needs no API key, so it is also a quick check of what
the agent will see.

![Three files after Open with Sense: format cards and overview images](assets/usage_2_open.png)

**3. Ask.** Type a question and press Enter. The answer card shows the overview images that Sense attached,
the cards given to the model, and each step: the tool calls with their arguments, the Python code and its
output, and the images the agent looked at. Stop ends the turn after the current step.

![A run in progress: the overview image attached by Sense and the Python code of the running step](assets/usage_3_run.png)

**4. Read the answer and continue.** The answer is rendered below the steps, followed by the images the agent
made or viewed in that turn. Follow-up questions go to the same conversation: the agent keeps the history,
the run directory and its files, and files added later are opened for the next question. Each answer card
lists the steps, tool calls, tokens (input / output) and time of its turn.

![A follow-up question in the same conversation](assets/usage_4_followup.png)

![Dark theme: the answer of a run on an audio file, with the plot the agent made](assets/web_dark.png)

The same steps from a terminal:

![`omni-agent open` on a video file](assets/usage_5_cli_open.png)

![`omni-agent run` with the sense preset](assets/usage_6_cli_run.png)

## Features

- **Conversations.** The sidebar lists the conversations in `--runs-dir`, newest first. Conversations from an
  earlier server session open read only (question, steps, answer, images); *New conversation with these files*
  starts a new one on copies of their inputs.
- **Files.** Several files and folders per upload, with progress. Files added after the first question are
  marked *new* until the next question takes them into the run directory; until then they can be removed.
- **Presets.** Tools only (`tools`), Sense (`sense`) and Sense + Mind (`omni`). The preset is chosen per
  conversation and fixed after its first question. Sense + Mind cross-checks the first question with two blind
  replicas and, on disagreement, a judge; it uses about three to eight times the tokens of Sense.
- **Steps.** Each step can be folded open: arguments, code, output (long outputs are clipped, with a link to
  the full text), and images. Click an image to enlarge it.
- **Run directory.** The chip at the top right copies the path of the conversation's run directory, which holds
  `events.jsonl`, `result.json`, the inputs and everything the agent wrote (see
  [The run directory](guide.md#6-the-run-directory)).
- **Language and theme.** English and Chinese (the switch also sets the prompt language of new conversations),
  light and dark theme (follows the system until you pick one).

## Settings and keys

Settings are kept in the server process. The API key is sent to the server once and never back to the page;
the page shows only where the key comes from and its last four characters. With *Remember these settings on
this computer*, the settings (with the key) are written to `~/.config/omni-agent/web.json` with mode 600, and
loaded at the next start; `$OMNI_AGENT_CONFIG_DIR` changes the directory. Without it, everything entered in the
page is lost when the server stops. A key entered in the page takes precedence over the environment;
*Remove the key* falls back to the environment again.

## Remote use

By default the server binds `127.0.0.1` and accepts only requests addressed to a loopback host name, so other
machines and other web sites cannot reach it. To use it from another machine:

```bash
omni-agent web --host 0.0.0.0 --no-open
```

On a non-loopback address the server always requires a token. If you give none, it generates one and prints
the URL with it, for example `http://my-server:3080/?token=...`. Opening that URL once stores the token in a
cookie for that browser. Scripts can send it as `Authorization: Bearer TOKEN`. Set a fixed token with `--token`
or `$OMNI_AGENT_WEB_TOKEN`.

The server speaks plain HTTP. Across networks you do not control, put it behind a reverse proxy with TLS or
reach it through an SSH tunnel:

```bash
ssh -L 3080:127.0.0.1:3080 my-server     # then open http://127.0.0.1:3080 locally
```

## Security notes

- Anyone who can use the interface can make the agent run Python code on the server, under the same rules as
  `omni-agent run` (see [Privacy and sandbox](guide.md#8-privacy-and-sandbox)). Treat access to the interface
  like shell access to the run directory.
- With a token, every request is checked (header, cookie or `?token=`). Without one, only loopback host names
  are accepted, which also blocks DNS rebinding. Requests that change state need the `X-Omni-Agent` header,
  which other sites cannot set.
- Files are served only from inside a conversation's run directory. Paths with `..`, absolute paths and
  symbolic links that point outside are rejected, and uploaded names are checked the same way. Served files
  get a sandboxing Content-Security-Policy; types other than images and plain text are sent as downloads.
- Uploads are limited by `--max-upload-mb`. Each conversation runs one question at a time.
- The page has a strict Content-Security-Policy (only its own scripts and styles) and loads nothing from other
  hosts.
