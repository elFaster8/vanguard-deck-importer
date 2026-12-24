"""Render entry point for the proven Phase 17.2 Vanguard importer.

TTS communicates with the same /health, /start, /status, and /object API.
Single Python process intentionally keeps import job state in memory.
Note: this is a small-group beta, not a hardened public SaaS.
"""
import os
import phase17_bridge as bridge



def _test_missing_art_once():
    """One-time diagnostic: validate missing-art fallback without touching production."""
    try:
        import json
        import vgtop_missing_art as placeholder
        import vgtop_importer
        import phase165_importer as core
        code = "D-PR/415EN"
        sample_url = placeholder.make_url(code, "Missing Artwork Test", "Normal Unit")
        parsed = placeholder.parse_url(sample_url)
        data = placeholder.render_png(*parsed)
        assert data.startswith(bytes([137, 80, 78, 71, 13, 10, 26, 10]))
        core.ensure_deliverable_url(sample_url)
        print("VGTOP-PLACEHOLDER-PASS", code, "bytes", len(data), flush=True)
        path = vgtop_importer.create_tts_deck(
            "https://vgtopdecks.com/decks/keter-sanctuary-deck-53636790"
        )
        deck = json.loads(path.read_text(encoding="utf-8"))
        count = sum(1 for item in deck["ObjectStates"]
                    if item.get("Name") == "DeckCustom")
        urls = [face.get("FaceURL", "") for obj in deck["ObjectStates"]
                for face in obj.get("CustomDeck", {}).values()]
        missing = sorted({url for url in urls if "/placeholder?code=" in url})
        print("VGTOP-IMPORT-TEST-PASS", "piles", count,
              "missing_art_placeholders", len(missing),
              "first_missing", missing[0][:160] if missing else None, flush=True)
    except Exception as exc:
        import traceback
        print("VGTOP-IMPORT-TEST-FAIL", type(exc).__name__, str(exc)[:500], flush=True)
        traceback.print_exc()

def main():
    host = '0.0.0.0'  # Render must bind to all interfaces.
    port = int(os.environ.get('PORT', '10000'))
    print(f'VG Phase 18 online API listening on {host}:{port}', flush=True)
    print('GET /health to check it is online.', flush=True)
    server = bridge.ThreadingHTTPServer((host, port), bridge.Handler)
    import threading
    threading.Thread(target=_test_missing_art_once, daemon=True,
                     name="one-shot-missing-art-test").start()
    server.serve_forever()

if __name__ == '__main__':
    main()
