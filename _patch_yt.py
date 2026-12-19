p = 'link_fetcher.py'
s = open(p, encoding='utf-8').read()
old = '''    if "sign in" in low or "confirm you're not a bot" in low or "not a bot" in low:
        return ("YouTube asked for a sign-in check. Wait a minute and try again, "
                "or use the optional cookies option below to sign in with your browser.")
'''
new = '''    if "could not copy" in low and "cookie" in low:
        return ("Could not read cookies from the browser. Close that browser completely, then try again. "
                "Or export cookies to a text file and use the Cookie file button.")
    if "failed to decrypt" in low or "dpapi" in low:
        return ("Could not decrypt the browser cookies. Try a different browser, or export cookies to a "
                "text file and use the Cookie file button.")
    if "sign in" in low or "confirm you're not a bot" in low or "not a bot" in low:
        return ("YouTube asked for a sign-in check. Close the browser you chose, then try again. "
                "Or wait a minute and retry. You can also export cookies to a text file and use the "
                "Cookie file button.")
'''
if old not in s:
    print("MISSING")
s = s.replace(old, new, 1)
open(p, 'w', encoding='utf-8').write(s)
print("done")
'''
p = 'app_gui.py'
s = open(p, encoding='utf-8').read()
old = '''        tk.Label(ck_row, text="Use only if YouTube asks for sign-in.", font=_font(7), fg=t["muted"],
                 bg=t["card"]).pack(side="left", padx=(8, 0))'''
new = '''        tk.Label(ck_row, text="If asked for sign-in: close that browser first, or export cookies to a .txt file.",
                 font=_font(7), fg=t["muted"], bg=t["card"]).pack(side="left", padx=(8, 0))'''
if old not in s:
    print("MISSING UI")
s = s.replace(old, new, 1)
open(p, 'w', encoding='utf-8').write(s)
print("done2")
