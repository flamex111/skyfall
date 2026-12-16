<p align="center"><img src="assets/logo.svg" alt="Skyfall logo" width="220"></p>

<p align="center"><strong>Skyfall — Talk, it clicks.</strong></p>

# Skyfall for Windows

**Bolo, click ho jayega.** Skyfall is a voice + screen agent built natively
for Windows: pick a window, say or type what you want, and Skyfall plans the
steps with the model you choose, shows you where it will act, and clicks —
only after the safety gate says yes.

Inspired by [Freefall](https://github.com/walidboulanouar/freefall) (MIT),
written from scratch for Windows with **zero dependencies** — pure Python
standard library + Win32 (`ctypes`). No pywin32, no pyautogui, no SDKs.

## Quick start (Windows 10/11, Python 3.11+)

```bat
run.bat                 :: opens the control panel
```

Or from a terminal:

```bat
pip install .
skyfall doctor          :: kya ready hai, kya missing hai
skyfall                 :: GUI
skyfall run --text "search for Jev in the browser" --provider openai:gpt-5-mini
skyfall run --text "scroll down" --mode drive     :: instant, no model/key
skyfall run --text "hi" --provider demo:demo      :: offline demo, dry-run
```

No Python? Build a single `Skyfall.exe` (see **Build** below) or grab it from
the GitHub Actions artifacts of this repo.

## Modes

| Mode | Kya hota hai |
|---|---|
| **Dry-run** (default) | Plan banta hai, marker dikhta hai, click **nahi** hota |
| **Guide** | Point karke samjhata hai, kabhi act nahi karta |
| **Background** | Window ko message bhej ke click/type — tumhara cursor hilta hi nahi |
| **Drive** | Asli mouse/keyboard chalata hai |

**Esc Esc** (do baar, ek second ke andar) = sab turant ruk jata hai, har mode mein.

## Safety first

- Sirf **chuni hui window** capture hoti hai. Window minimised/gayab ho toh
  koi frame bheja hi nahi jata (fail closed).
- **Password fields kabhi padhe nahi jate**, aur unmein type karna refuse hai.
- Send / delete / pay / submit jaisi cheezon se pehle hamesha confirmation.
- API key **Windows Credential Manager** mein save hoti hai — file/log mein kabhi nahi.
- Har run ka journal `~/.skyfall/runs/*.jsonl` mein local rehta hai.

## Any model

Ek `vendor:model` string: `openai:…`, `anthropic:…`, `gemini:…`,
`openrouter:…`, `ollama:…`, `lmstudio:…`, koi bhi OpenAI-compatible server
(`SKYFALL_BASE_URL`), ya `demo:demo` (bina key, bina network).
Local model = screenshot PC se bahar jata hi nahi.

## Voice

🎙 **Bolo** button Windows ki built-in speech recognition use karta hai
(Hindi/English — jo language Windows mein installed hai). Audio PC pe hi
rehta hai. "Speak replies" on karne se jawab bol ke bhi sunata hai.

Instant commands bina model ke chalte hain: *scroll down, next tab, zoom in,
press ctrl+t, type hello, open notepad, copy, paste, save…*

## Build (exe + installer)

```bat
build\build.bat         :: assets generate + dist\Skyfall.exe (PyInstaller, one file)
```

`build\installer.iss` Inno Setup script hai — `Skyfall-Setup.exe` banata hai.
`.github/workflows/windows.yml` har push pe Windows runner pe tests + exe +
installer bana ke artifact upload karta hai.

## How it works

```
Target window ──BitBlt capture (sirf wahi window)──┐
Child elements (#N list, password text hidden) ────┤
Voice (Windows speech) / typed task ───────────────┤
                                                   ▼
                              Planner model (one command per line)
                                                   ▼
                              Safety gate (confirm / refuse)
                                                   ▼
                    Executor: PostMessage (Background) ya SendInput (Drive)
                                                   ▼
                              Fresh frame ──► next step
```

Coordinates window ke andar 0–1000 normalised hain, isliye DPI scaling aur
multi-monitor pe bhi click sahi jagah padta hai.

## Tests

```bat
python -m pytest tests -q     :: ya bina pytest: python -m unittest discover tests
```

## License

MIT. Freefall ke idea se inspired; code original hai. Apne risk pe chalao —
Drive mode asli click karta hai, pehle Dry-run mein plan dekh lena.
