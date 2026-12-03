import json, re, sys
src, dst = sys.argv[1], sys.argv[2]
out = ["# Transkrypt rozmowy z AI", "",
       "- Narzędzie: Claude Code (aplikacja desktopowa Claude, zakładka Code)",
       "- Model: Claude Opus 5.5 (`claude-opus-5-5`)",
       "- Data: 2026-12-03",
       "- Zakres: implementacja środowiska (gry bazowej) drona; bez agenta i bez zmian w raporcie",
       "", "Treść wygenerowana automatycznie z pliku sesji (wiadomości użytkownika, odpowiedzi modelu, wywołania narzędzi). "
       "Kontekst systemowy i dane konta zostały pominięte.", ""]
def strip(t):
    t = re.sub(r"<system-reminder>.*?</system-reminder>", "", t, flags=re.S)
    return t.strip()
for line in open(src):
    try: e = json.loads(line)
    except: continue
    if e.get("type") not in ("user", "assistant") or e.get("isMeta"): continue
    msg = e.get("message", {}); c = msg.get("content")
    role = msg.get("role")
    blocks = [{"type":"text","text":c}] if isinstance(c,str) else (c or [])
    for b in blocks:
        t = b.get("type")
        if t == "text":
            txt = strip(b["text"])
            if not txt: continue
            out += [f"## {'Użytkownik' if role=='user' else 'Claude'}", "", txt, ""]
        elif t == "tool_use":
            inp = b.get("input", {})
            desc = inp.get("description") or inp.get("file_path") or inp.get("query") or ""
            if b["name"].startswith("mcp__ccd_turn"): continue
            out += [f"> narzędzie `{b['name']}`: {desc}", ""]
open(dst,"w").write("\n".join(out))
