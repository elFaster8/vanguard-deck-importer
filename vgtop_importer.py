"""VGTopDecks public deck reader (test branch).

Read a public, server-rendered Next.js deck once. Parse the actual selected
printing and effect included with each deck card. Do not search third-party
endpoints, guess printings, or make one page request per card.
"""
import json
import re
from urllib.parse import urlparse, urljoin
import phase165_importer as old
import vgtop_missing_art as missing_art

SOURCE_HOSTS = {"vgtopdecks.com", "www.vgtopdecks.com"}
CARD_IMAGE_HOST = "img.vgtopdecks.com"
CODE_RE = re.compile(r"[A-Z0-9-]+/[A-Z0-9-]+", re.I)
ZONE_ALIASES = {
    "MAIN_DECK": "Main deck", "MAIN": "Main deck",
    "RIDE_DECK": "Ride deck", "RIDE": "Ride deck",
    "G_ZONE": "G deck", "G_DECK": "G deck", "GDECK": "G deck",
    "CREST": "Crests", "CRESTS": "Crests",
}
MAX_FLIGHT = 3_500_000

def valid_url(url: str) -> str:
    u = urlparse(url.strip())
    if u.scheme != "https" or u.hostname not in SOURCE_HOSTS or u.username or u.password or u.port:
        raise ValueError("A public HTTPS VGTopDecks deck URL is required.")
    if not re.fullmatch(r"/decks/[a-z0-9][a-z0-9-]{2,95}/?", u.path, re.I):
        raise ValueError("Expected a public VGTopDecks URL like https://vgtopdecks.com/decks/example-12345678")
    if u.query or u.fragment:
        raise ValueError("Remove parameters and fragments from the VGTopDecks deck URL.")
    return "https://vgtopdecks.com" + u.path.rstrip("/")

def _extract_deck_cards(page_html: str, deck_url: str):
    deck_slug = urlparse(deck_url).path.split("/")[-1]
    match = re.search(r"(?:^|-)(\d{5,12})$", deck_slug)
    if not match:
        raise ValueError("Public deck link must end with its numeric deck identifier.")
    deck_id = match.group(1)
    payloads = old._deedee_flight_strings(page_html)
    if not payloads:
        raise ValueError("VGTopDecks did not provide server-rendered deck data.")
    decoder = json.JSONDecoder()
    candidates = {}
    for payload in payloads:
        if len(payload) > MAX_FLIGHT or '"deckCards"' not in payload:
            continue
        for hit in re.finditer(r'"deckCards"\s*:\s*\[', payload):
            try:
                records, _ = decoder.raw_decode(payload, hit.end() - 1)
            except (ValueError, json.JSONDecodeError):
                continue
            if not isinstance(records, list) or not records or len(records) > 140:
                continue
            if any(not isinstance(r, dict) for r in records):
                continue
            if any(str(r.get("deckId") or "") != deck_id for r in records):
                continue
            fingerprint = json.dumps(records, sort_keys=True, ensure_ascii=True)
            candidates[fingerprint] = records
    if len(candidates) != 1:
        raise ValueError(f"Could not uniquely identify the exact VGTopDecks deck: {len(candidates)} matching records.")
    return next(iter(candidates.values()))

def _image_from_print(image: str) -> str:
    if not image or not isinstance(image, str):
        return ""
    candidate = urljoin("https://img.vgtopdecks.com/", image)
    parsed = urlparse(candidate)
    if parsed.scheme != "https" or parsed.hostname != CARD_IMAGE_HOST or parsed.username or parsed.password:
        return ""
    if parsed.query or parsed.fragment or not re.fullmatch(r"/uploads/cards/[A-Za-z0-9._/-]+\.(?:png|jpg|jpeg|webp)", parsed.path, re.I):
        return ""
    return candidate

def parse_deck_html(page_html: str, deck_url: str):
    """Return a validated, strongly identified set of card records. No network."""
    deck_url = valid_url(deck_url)
    records = _extract_deck_cards(page_html, deck_url)
    zones = {name: [] for name in ("Main deck", "Ride deck", "G deck", "Crests")}
    by_code = {}
    for row in records:
        qty = row.get("quantity")
        if type(qty) is not int or not (1 <= qty <= 50):
            raise ValueError(f"Invalid VGTopDecks card quantity: {qty!r}")
        zone = ZONE_ALIASES.get(str(row.get("currentZone") or "").upper())
        if not zone:
            raise ValueError(f"Unknown VGTopDecks card zone: {row.get('currentZone')!r}")
        printing = row.get("cardPrint")
        if not isinstance(printing, dict):
            raise ValueError("Deck record missing its selected card printing.")
        code = str(row.get("cardNo") or "").upper()
        if not CODE_RE.fullmatch(code) or str(printing.get("cardNo") or "").upper() != code:
            raise ValueError("Card printing number mismatch in VGTopDecks page.")
        info = printing.get("cardInfo")
        if not isinstance(info, dict):
            raise ValueError(f"VGTopDecks card {code} is missing its embedded card information.")
        name = str(info.get("cardName") or "").strip()
        if not name or len(name) > 200:
            raise ValueError(f"VGTopDecks card {code} has an invalid name.")
        effect = info.get("effectText")
        effect = effect if isinstance(effect, str) else ""
        if len(effect) > 6500:
            raise ValueError(f"VGTopDecks effects too long for {code}.")
        image = _image_from_print(printing.get("imageUrl"))
        rec = {"qty":qty, "code":code, "name":name, "lang":"jp",
               "image":image, "effect":effect, "type":str(info.get("cardType") or ""),
               "card_url":"https://vgtopdecks.com/cards/"+str(info.get("id") or "")}
        old = by_code.get(code)
        if old and (old["image"] != image or old["effect"] != effect or old["name"] != name):
            raise ValueError(f"Conflicting card records for {code}; cannot choose a printing.")
        by_code[code] = rec
        zones[zone].append(rec)
    main = sum(x["qty"] for x in zones["Main deck"])
    ride = sum(x["qty"] for x in zones["Ride deck"])
    g = sum(x["qty"] for x in zones["G deck"])
    crests = sum(x["qty"] for x in zones["Crests"])
    return {"url":deck_url, "zones":zones, "cards":by_code,
            "counts":{"main":main,"ride":ride,"g":g,"crests":crests},
            "dualis":[x["code"] for x in by_code.values() if "dualis" in x["type"].lower()]}

def inspect_public_deck(url: str):
    url = valid_url(url)
    page = old.fetch(url, 2_500_000, accept="text/html,*/*;q=0.8", timeout=20).decode("utf-8", "replace")
    return parse_deck_html(page, url)

def validate_complete_deck(parsed):
    c = parsed["counts"]
    if c["main"] != 50 or c["ride"] not in (4,5):
        raise ValueError(f"VGTopDecks list is not a complete deck: {c['main']} main + {c['ride']} ride. We won't silently import a partial deck.")
    if c["g"] > 16 or c["crests"] > 8:
        raise ValueError("Unexpected VGTopDecks extra-deck size; review this list before import.")

def create_tts_deck(url: str):
    """Create a complete TTS deck, preserving the exact printed card identity."""
    parsed = inspect_public_deck(url)
    validate_complete_deck(parsed)
    card_info = {}
    crest_codes = {row["code"] for row in parsed["zones"]["Crests"]}
    for idx, (code, record) in enumerate(parsed["cards"].items(), 1):
        print(f"[{idx}/{len(parsed['cards'])}] VGTopDecks {code}", flush=True)
        image_url = record["image"]
        is_en = bool(re.search(r"EN(?:-[A-Za-z0-9]+)?$", code.split("/")[-1], re.I))
        try:
            en_source_failed = None
            if is_en:
                # Prioritize actual readable English printing for ALT zoom.
                # Keep the exact printing ID and preserve selected VGTop art
                # as a fallback if Bushiroad's CDN is temporarily unavailable.
                try:
                    delivered, quality, landscape = old.resolve_official_en_art(
                        {"code": code, "name": record["name"], "img": ""})
                    image_source = "Bushiroad English artwork (ALT-readable)"
                except Exception as exc:
                    en_source_failed = exc
                    if not image_url:
                        raise
                    print("    Official English image unavailable for", code,
                          type(exc).__name__, "- using exact VGTopDecks selected image.", flush=True)
            if not is_en or en_source_failed is not None:
                if image_url:
                    width, height = old.probe_image_url(image_url, allow_landscape=True)
                    delivered = old.source_to_public_delivery(image_url)
                    if height > width:
                        delivered, quality = old.improved_public_japanese_face(
                            image_url, delivered, width, height)
                    else:
                        quality = "Original landscape artwork"
                    landscape = width > height
                    image_source = "VGTopDecks exact selected printing"
                else:
                    # Japanese artwork is never guessed from Bushiroad filenames.
                    delivered, quality, landscape, image_source = old.resolve_official_jp_art(
                        code, "")
            delivered = old.normalized_landscape_face(delivered, landscape)
        except Exception as exc:
            print("    VGTopDecks artwork missing for", code, "-",
                  type(exc).__name__ + ":", str(exc)[:240], flush=True)
            kind = record["type"][:50]
            delivered = missing_art.make_url(code, record["name"], kind)
            # Existing Energy Generator/Crest orientation is left untouched.
            landscape = code in crest_codes
            quality = "ART UNAVAILABLE: labeled preview placeholder (not actual card art)"
            image_source = "Test importer fallback"
        effect = record["effect"].strip()
        ability = effect if effect else "No English effects available for this exact printing."
        desc = (
            "[VG_TOP_CARD]\n" + record["name"] + "\n"
            + "Card number: " + code + "\nCard type: " + record["type"]
            + "\n\nENGLISH ABILITIES (VGTopDecks community):\n" + ability
            + "\n\nArtwork: " + image_source + "; " + quality
            + "\nSource: " + record["card_url"]
        )
        card_info[code] = {"face": delivered, "landscape": landscape, "description": desc}
        old.LINK_REPORT.append({
            "lang": "vgtop", "code": code, "source": image_source,
            "url": delivered, "mode": old.PUBLIC_DELIVERY
        })
    zones = parsed["zones"]
    title = "Vanguard VGTopDecks - " + urlparse(url).path.split("/")[-1]
    obj = old.build_tts_output(
        title, "VGTopDecks import: " + parsed["url"],
        zones["Main deck"], zones["Ride deck"], list(parsed["cards"]), card_info,
        zones["G deck"], zones["Crests"]
    )
    destination = old.save_folder() / (title + ".json")
    destination.write_text(
        json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("READY - VGTopDecks saved:", destination, flush=True)
    return destination
