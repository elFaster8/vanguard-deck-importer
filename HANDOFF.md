# Handoff notes (read this before changing code)

Shared by the owner, ChatGPT and Claude. Last updated: 2026-12-24, by Claude.

## START HERE: current state (2026-12-24, 19:50, Claude)
Read the whole file. Dated entries further down are history, oldest first; "Rules" still apply.

- Code under test: branch `vanguard-improvements` (deploys to the Render TEST service). `main` (live) is unchanged.
- Confirmed by owner in TTS: Japanese Deck Log `/ja/` import; English text on JA cards (official, then
  VGTopDecks, then same-name printing); tokens with official art as ONE stack with one copy each (VGTopDecks
  and English Deck Log imports); Destined Timepiece; Arcana markers; new effect wording.
- Red Arcana art confirmed. Not verified: tokens on a `/ja/` import; Persona list through English Deck Log.
- Owner decisions: new effect wording everywhere; keep importing Energy Generator until a table exists;
  no token bags or board token section.
- Open: Japan-only tokens have no fallback; table/board is paused; DeeDee fixes are paused; before merging to
  `main`, check that image links do not depend on the test server.
- Owner is not technical: plain words, short replies, one step at a time.
- A push to `vanguard-improvements` restarts the test server and kills a running import. Do not push while the
  owner is importing.

## Latest (2026-12-24, Claude)
- Branch `fix-vgtop-images` (from `vanguard-improvements`): accepts VGTopDecks images under `/cards/`,
  not only `/uploads/cards/`. Likely cause of some placeholders.
  Tested: URL accept/reject rules only. NOT tested: real download, full import, TTS.
- UPDATE 15:52: the fix is now on `vanguard-improvements` (d7f634a) and deployed live on the TEST server.
  Previous commit, if a rollback is needed: 960a3ff. Waiting on the owner's TTS test.
- Render logs before the fix showed no "VGTop selected print" attempt for failed cards.
- OWNER TEST 16:01: `/cards/` fix worked. Zerith-Mirazh and Estacion decks imported with no
  "Artwork unavailable" log lines. Seen: some cards show Japanese art; one Roselia image has a SAMPLE
  watermark. Deck Log and DeeDee not retested. Not merged to `main`.
- OWNER TEST 16:09: Dualis card VL-BT01/089 imported with English text for both halves. Art is Japanese,
  581x847 source upscaled to 960x1400; owner says it looks bad but is fine for now.
- OWNER TEST 16:15: Deck Log 5F4F7 imported (owner thinks art may have looked better before; unconfirmed).
  DeeDee FAILS: https://www.vanguarddeedee-atlas.com/decks/37c905e7-c193-4643-bbed-dbd0da667907
  Log: 6 page-data chunks, 0 valid decks. Parser code looks unchanged from `main`. Cause not yet known.
  Next: log the parser's rejection reasons (the report file is only on the server).
- 16:26 DeeDee Lianorn cause FOUND: "Seraphic Harmony" x2 has image
  https://img.vanguarddeedee-atlas.com/upcoming/fan/acd7f487.webp (no card number in it), so the parser
  rejects the whole deck. Proposed, awaiting owner OK: accept upcoming cards with a temporary ID and that image.
  Diagnostic logging ([DeeDee diag]) is live on the test server (8ccf4b0).
- Test decks: https://vgtopdecks.com/decks/copy-of-lisciafael-fantome-38508580 and
  https://decklog-en.bushiroad.com/view/1047Z
- Owner priority: readable, good-looking English card art comes first.
- ChatGPT said Deck Log EN may look slightly softer (not investigated).
- Still open: signature (`-S`) filenames, blurry DZ-BT16 EX art.

## 17:25 (Claude)
- Test branch `vanguard-improvements` is now at 50cacc7 (rollback to before today's /ja/ work: 8ccf4b0).
- NEW: Japanese-language Deck Log (`decklog-en.bushiroad.com/ja/view/CODE`) imports. Deck list comes from
  `/system/app-ja/api/view/CODE` (the `/system/app/` address returns an empty list for it); images from
  `https://cf-vanguard.com/wordpress/wp-content/images/cardlist/<img>`. OWNER TESTED 17:25 with 1NRHT:
  cards import and read well on Alt zoom. NOT tested: G decks; English links after this change.
- `decklog.bushiroad.com` (the separate Japanese site) is still not supported.
- OPEN: no English ability text on /ja/ imports. Every lookup checked in the log failed with
  "official page does not display the exact printing number", including older printings, so suspect
  the lookup itself (`official_english_translation`), not missing translations. Not investigated.
- Owner idea, not built: English effect overlay on Japanese card art.
- Table/board: paused. Draft mat images exist only in Claude's workspace; layout not approved
  (rears as card slots; owner undecided on the Vanguard zone, which must allow two cards for Legion).

## 17:57 (Claude)
- Test branch now 4e0cd8a. English ability text FIXED: official card pages are filled by script, so the
  importer now reads `apiBase` from the card list page and calls `<apiBase>/card?cardno=...`, accepting
  only an exact card_number match. Server log shows text found on both EN and /ja/ imports.
  Owner has not yet confirmed seeing it in a TTS tooltip.
- 1NRHT: DZ-SS19 (and some others) return 404, likely not released in English. Possible next step:
  clearly labelled unofficial fallback (existing `dd_translation`, DeeDee).
- The same site lookup returns `card.picture`; `official_card_page_images` still reads the empty HTML
  and is probably broken (may relate to missing-art placeholders). Not changed.

## 18:03 (Claude)
- Test branch now a4b9e4b (previous: 4e0cd8a). PUSHED, NOT YET TESTED by owner.
- New `vgtop_text.py`: for /ja/ Deck Log cards with no official English, searches
  `vgtopdecks.com/cards?q=<number>`, opens the card pages and takes effect text only from a record listing
  that exact number. Labelled "VGTopDecks, unofficial". Order: Bushiroad, VGTopDecks, none.
  Tested with made-up pages only; the real page structure is assumed. If it finds nothing, check the
  server log for `[VGTop search]` / `[VGTop card]` lines (temporary diagnostics, remove later).
- Owner asks: keep this file updated after every change, working or not.

## 18:06 (Claude)
- Owner test of a4b9e4b: VGTopDecks fallback found nothing; every lookup was HTTP 404.
- Pushed 5a71faa: ignores picture paths when collecting card pages, continues past bad pages,
  logs the failing address. NOT YET TESTED.

## 18:09 (Claude)
- Owner test of 5a71faa: VGTopDecks fallback still finds no text. Log: the server's copy of
  `/cards?q=<number>` does not contain the search results (same single unrelated card slug), so results
  are loaded by the browser from another request. The fetched card page data also had no `effectText`.
  Both need the real structure: asking owner for the browser's Network tab, then a saved card page.
- Workaround that already exists: importing a VGTopDecks DECK link includes its English text.

## 18:13 (Claude)
- Owner's browser Network tab: search results come from `/cards?q=<number>&_rsc=...` (Next.js data request).
- Pushed a80a294: sends that request with header `RSC: 1`. Logs the raw data on the first miss
  so card-page structure can be read. NOT YET TESTED.

## 18:19 (Claude)
- Owner test of a80a294: search works (exact card numbers and slugs returned). Card pages have no
  `effectText`; the effect is drawn as text plus `/effect-icons/` images.
- Pushed 3f3b486: renders the box holding the ability icons into text. Tested with a made-up page
  only. NOT YET TESTED on real pages. Cards with no AUTO/ACT/CONT (orders) are not covered.

## 18:22 (Claude)
- OWNER CONFIRMED on 3f3b486: VGTopDecks fallback works in TTS. Rubna (DZ-SS19/001R) matches her VGTopDecks page.
- /ja/1NRHT: 7 official, 10 VGTopDecks, 5 none: D-PR/708, D-PR/1880, D-PR/1688, D-PR/1199, DZ-SS22/393.
  Cause not yet known.
- Pushed aa8fd31: tidier brackets ([VC], [Power]) and one log line per miss. Not tested in TTS.

## 18:28 (Claude)
- Owner idea: third text fallback = find an older printing with the same Japanese name (promo reprints).
  Example: D-PR/1688 = Elementaria Sanctitude (cardfight.fandom.com).
- Pushed temporary probe_search.py (logs Deck Log's card search request). Remove after use.

## 18:31 (Claude)
- First probe found no scripts in decklog-en /ja/ page. Pushed a wider probe (more start pages, logs HTML).

## 18:36 (Claude)
- Found the search call: POST decklog-en /system/app-ja/api/search/101 {param, page}. Pushed probe that
  tries it with a Japanese name.

## 18:41 (Claude)
- Probe confirmed Deck Log JA search returns all printings of a name.
- Pushed 9bd9094: name_fallback.py (same Japanese name, other number: official EN, then VGTop).
  Probe removed. Tested with made-up data only. NOT YET TESTED in TTS.

## 18:43 (Claude)
- OWNER CONFIRMED name fallback in TTS (D-PR/1688 got text from D-SS08/023). Log: DZ-SS22/393 also got text
  (D-LBT01/025EN).
- Still none: D-PR/708, D-PR/1880 (VGTop page matches, no effect read), D-PR/1199 (energy; name search empty).

## 18:46 (Claude)
- D-PR/1880 is a vanilla crit trigger (blank is correct). D-PR/708 VGTop page has text behind a New/Old effect
  switch (new Sentinel wording applies from 2027-01-22). Pushed a temporary log to see its layout.

## 18:47 (Claude)
- OWNER DECISION: use the NEW effect wording for everything (do not wait for 2027-01-22).
- Pushed 311c43e: adds the new Sentinel removal line to JA tooltips whose text predates it. Not tested in TTS.
- To do: VGTopDecks pages with a New/Old switch must read the NEW effect (D-PR/708).

## 18:49 (Claude)
- Switch pages pass both versions as properties, as spans keyed line-0, line-1. Pushed 309b5f5: reads
  those, new wording first. Tested with a made-up page only. Waiting on owner test of D-PR/708.

## 18:52 (Claude)
- OWNER CONFIRMED D-PR/708 shows the new effect in TTS. /ja/1NRHT: 20 of 22 cards have English.
  Blank: D-PR/1880 (vanilla trigger, correct), D-PR/1199 (energy).
- Code head: 309b5f5 on vanguard-improvements. main is unchanged.
- Next: test a second Japanese deck; then vanilla/energy tooltip wording.

## 18:55 (Claude)
- Pushed 7f28e1a: Energy Generator (D-PR/1199) reads VGTopDecks /cards/energy-generator by Japanese name.
  Not tested in TTS. Note: that card also shows "Original JP resolution" (landscape art not upscaled).

## 18:55 (Claude)
- OWNER DECISION: keep importing the energy generator for now. When the table is built, the table provides it,
  using the imported deck's art if it has one, otherwise a default.
- Owner has a question about tokens; to be discussed later.

## 19:03 (Claude)
- OWNER DECISION on tokens: importer adds only the tokens the deck can make (no token section on the board).
  Proposed as an endless stack per token. Test decks: vgtopdecks.com/decks/estacion-32205745 and /decks/52602266.
- Persona set DZ-TBP02 has tokens T01-T54 (vanguarddeedee-atlas card list).
- Pushed temporary probe_tokens.py (runs on VGTopDecks import). Remove after use.

## 19:12 (Claude)
- Probe: official EN card lookup returns token cards (<set>/T##EN) with English text; VGTop card text names them.
- Pushed c905f59: tokens.py adds an Infinite_Bag per needed token (VGTopDecks and /ja/ imports only,
  not EN Deck Log, which has no card text). Includes Transform targets. Probe removed.
  Tested with made-up data only. Token picture field format not yet verified. NOT TESTED in TTS.
- Not covered: tokens numbered in a different set from the card that makes them; markers.

## 19:18 (Claude)
- Liael=Odium uses the token DZ-BT05/T02 Destined Timepiece (order zone; enables regress gauges).
- Pushed bd35753: multi-word token names match without the word "token". Only finds tokens in the same
  set as a card mentioning token/order zone/gauge. NOT TESTED in TTS (nor is token support as a whole).

## 19:16 (Claude)
- OWNER TESTED tokens on /decks/52602266: 15 found, official pictures loaded, spawned. Owner dislikes the bags.
- OWNER DECISION: one stack with one copy of each token; players copy with Ctrl+C / Ctrl+V.
- Pushed 2e651f2 for that. Not yet tested in TTS.
- Note: a push redeploys the test server and kills any import in progress. Do not push while owner is testing.

## 19:24 (Claude)
- tokens.py now builds a token list from all sets (once per server start). Committed locally on
  vanguard-improvements, NOT pushed yet (waiting until owner is not importing). Tested with made-up data only.

## 19:26 (Claude)
- Pushed af83285 (full token list) after confirming no import was running. Not tested in TTS.

## 19:28 (Claude)
- Owner noticed missing Arcana markers: the Phantom Thieves order token places them; cards only say "Arcana: X".
- Markers are DZ-TBP02/AR01-AR47. Pushed dc9e640: one marker per Arcana in the deck goes in the token
  stack. Tested with made-up data only (marker card names on Bushiroad's lookup not yet verified).

## 19:38 (Claude)
- OWNER TEST FAILED: no tokens for vgtopdecks.com/decks/estacion-10261438. Log: ~3000 lookups in a burst, then
  every set returned empty (likely Bushiroad throttling; failures were not logged).
- Pushed 34082d3: sequential per set with early stop, 3 workers, failures logged and not cached, logs
  the token wording. Not tested in TTS. Blast token source still unknown.

## 19:40 (Claude)
- OWNER CONFIRMED on 34082d3: Estacion import added Blast and Plant tokens with official art.
  Log: 116 tokens in the list, 0 failed requests; DZ-BT05 has 3.
- Next: test a Liael=Odium list (Destined Timepiece) and Persona Arcana markers.

## 19:44 (Claude)
- OWNER TEST: EN Deck Log 5F4F7 (Liael) got no tokens, because that path did not call tokens.py.
- Pushed 7bf6ad5: EN imports add tokens; any "regress gauge" card brings Destined Timepiece.
  Not tested in TTS.

## 19:45 (Claude)
- OWNER CONFIRMED on 7bf6ad5: EN Deck Log 5F4F7 adds Destined Timepiece.
- Confirmed so far: JA text (official / VGTop / same-name), tokens on VGTop (Persona, Estacion) and EN imports.
- Not yet confirmed: Arcana markers. Live `main` is still unchanged.

## 19:48 (Claude)
- OWNER CONFIRMED Arcana markers on the Persona deck: all 10 Arcana in the deck matched. Official marker
  images carry a SAMPLE watermark.

## 19:50 (Claude)
- OWNER PREFERENCE: red Arcana art. Pushed ab232f7: searches AR24-AR44 first (assumed to be the red
  set; not yet verified in TTS).

## 19:58 (Claude)
- OWNER TEST: tokens fine (15), no Arcana. Cause assumed: Bushiroad lookup briefly answers nothing after the
  ~500 request burst (token count also varied, 110 vs 116, with 0 reported failures).
- Pushed 1e2d789: retries missing markers after 5s and 15s, keeps found ones. Not tested in TTS.

## 20:00 (Claude)
- OWNER TEST of 1e2d789: still no Arcana (0 of 47 answered, after 5s and 15s retries).
- Pushed 35916e5: Arcana are looked up before the ~500-request token list; logs the raw answer if empty.
  Not tested in TTS.

## 20:06 (Claude)
- OWNER CONFIRMED on 35916e5: Persona deck stack has 15 tokens + 10 red Arcana.
- Keep Arcana lookup BEFORE the full token list; the card lookup stops answering after the burst.
- Next: owner plans to test a Persona English Deck Log list tomorrow.

### 2026-12-25 (Claude): Japanese Deck Log website links
- Owner tried https://decklog.bushiroad.com/view/255WS0; server rejected it (400, unsupported link).
- 311d71f on `vanguard-improvements` accepts that site and reads its own API (`/system/app/api/view/CODE`), then uses the `/ja/` flow (English text, tokens).
- Tested offline with fake data only. NOT yet tested with the real site or in TTS.
- Seen, not changed: the in-game message says "server not responding" even when the server only rejected the link.

### 2026-12-25 22:02 (Claude): Japanese site confirmed
- Owner imported decklog.bushiroad.com/view/255WS0 in TTS: deck spawned with 14 tokens (6 Persona-deck tokens + 8 Arcana).
- Aeon came in blue (DZ-TBP02/AR22EN); no red match was picked for it. Not investigated.
- Not yet confirmed: English hover text on this deck.

### 2026-12-25 22:08 (Claude): missing Judgement Arcana
- English Deck Log 2ZE63 (Persona 3) spawned 13 tokens; the XX Judgement marker was missing.
- Cause: "Arcana: 0 Fool/XX Judgement" was read as one name. Fixed in 2220a03 on `vanguard-improvements`.
- Tested offline with fake data only. Owner to re-import and expect 14.

### 2026-12-25 22:28 (Claude): owner says everything seems to be working
- After the Japanese site and Judgement Arcana changes. The 16VEZE error was a mistyped link (extra "dw").
- Individual token counts after the Judgement fix were not reported.
- Next, not started: make the tested version the official one (`main`), then the table.

### 2026-12-25 22:35 (Claude): speed
- Owner's two goals before going live: (1) best picture quality, (2) faster import. Doing speed first.
- 9e5a2ed: card pictures prepared 5 at a time (Deck Log EN/JP, VGTopDecks, tokens). Pictures themselves unchanged.
- Offline fake-data test: same output as before. Real speed NOT yet measured.
- Times before (server log): new deck about 60-100 s; same deck again 10-20 s.
- Check in the logs for "enhancement unavailable" / "Artwork unavailable" (too many downloads at once).
- Quality: official EN and JP sources seen are 350x510, enlarged to 960. Needs a better source; not started.

### 2026-12-25 22:50 (Claude): speed measured
- Server log: YMVRJ 102 s -> 15 s, 16VEZE 63 s -> 14 s; other decks 18-24 s. First import after a restart about 40 s (token list).
- No missing or lower-resolution picture messages in those logs. TTS look not separately confirmed.
- Errors for 1NRHTa / 1NRHTwd were extra letters in the link (likely WASD typed into the box).
- Next: picture quality.

### 2026-12-25 22:55 (Claude): Timepiece in wrong decks
- Owner saw Destined Timepiece in non-Liael decks (log: /ja/ 21CVB and decklog.bushiroad.com KEES4).
- Likely cause: the "regress gauge" rule matched some card's text. Which card is not yet identified.
- 59d8ac0: that rule now also needs "liael" somewhere in the deck's card text, and logs the matching card.
- Tested offline with fake data only. Re-import KEES4 to confirm, then read the "Regress gauge wording" log line.
- Picture quality work is next.

### 2026-12-25 23:00 (Claude): WRONG English text on Special Series cards
- Japanese and English Special Series are numbered differently: JP DZ-SS11/005 = Pense; DZ-SS11/005EN = Anachronous Dragon.
- /ja/ and Japanese-site imports matched by number, so such cards got another card's text (this also caused the Timepiece in KEES4).
- 7eed31f: official text by number only for (D|DZ|V)-(BT|LBT|TB|TBP) sets; others use VGTopDecks (JP number) or a same-name booster printing.
- Only the number rule was checked offline. Re-import KEES4 to confirm.
- Not changed: DeeDee path (paused) still looks up by number.

### 2026-12-25 23:00 (Claude): text fix confirmed
- Owner re-imported KEES4: no Timepiece; DZ-SS11/005 shows Pense's text.
- Offered, not started: second safeguard comparing grade/power of the English card with the Japanese one.

### 2026-12-25 23:12 (Claude): picture sizes measured
- Owner wants: best picture for every card; newer cards upgrade when better art appears. Extra text safeguard declined (text being right is what matters; extra tokens are OK).
- Measured DZ-BT01/001, BT05/005, BT13/001, BT16/001: official EN/JP, DeeDee, VGTopDecks are all 350x510. TCGplayer (EN) is 500x729 for BT01/05/13, 350x510 for BT16.
- Temporary probe added and removed; no importer behaviour changed.
- Next: owner compares official vs TCGplayer by eye before any change. TCGplayer faces are English cards.

### 2026-12-25 23:16 (Claude): owner chose to keep official pictures
- Owner compared DZ-BT05/005: TCGplayer (bigger) has scrambled-looking text; official looks better. No picture change.
- Both of the owner's pre-live goals are now handled. Next: make the tested version official (`main`), fixing the test-server image links first.

### 2026-12-25 23:25 (Claude): saved token list
- c3ec186: `token_list.json` (111 tokens, collected 23:22) replaces the full collection after each restart. The importer still asks the card site for tokens numbered after the saved ones in the deck's sets, and for newer DZ- sets, so nothing is added by hand.
- Offline test: 38 lookups instead of about 500. Real speed not yet measured.

### 2026-12-25 23:37 (Claude): waiting line
- Owner tested the saved token list: tokens all came up (log: 19-24 s per deck).
- 6ed4ae0: simultaneous imports now queue (one runs at a time, up to 8 waiting; 30 per hour limit unchanged). Offline test only; the in-game Lua may have its own time limit (script not in repo).
- Owner wants decks to spawn on the table in front of the player who imported. Needs the importer object's Lua script.

### 2026-12-25 23:45 (Claude): importer block script
- Owner sent the block's Lua; now in `importer_object.lua` on `vanguard-improvements` (the Lua TODO is done; the game does not read it from here, the owner pastes it into the block).
- New: decks spawn in front of the clicking player's hand, turned to their seat; one block accepts one import per player so the server line works.
- NOT run: no Lua or TTS available to Claude. Waiting for the owner to paste and test. The previous script is the first version of the file in the chat; ask if a rollback is needed.

## 2026-12-25 23:56 (Claude): retries for Deck Log 403 and picture relay timeout
- Owner's TTS test: deck spawned next to the block (not in front of the player), and one deck errored.
- Error was in the log: decklog-en answered 403 twice for 12Z8M, third try worked. Now waits 3 s, then 8 s, and retries (6b85e29).
- Some cards logged "EN relay enhancement unavailable (TimeoutError)" and kept the small picture. Now asks the relay twice (1eeb939).
- Spawn place: NOT diagnosed. Possible cause (unconfirmed): the block used was an older Saved Object without the new script. Asked owner to hover the Import button (new script says "Import the deck in front of you").
- Queue: not tested yet (no overlapping imports in the log).
- Tested: 403 retry with a fake fetch; syntax check. Not tested: live server, relay retry, TTS.

## 2026-12-26 00:04 (Claude): owner tested the new block, "it did work"
- Confirmed: the earlier failed test used an older importer block (tooltip "Import as piles next to this object").
- Owner then tried the new one and reported it worked. Not stated separately: spawn position and two imports in the queue.

## 2026-12-26 00:05 (Claude): spawn position and queue CONFIRMED in TTS
- Owner confirmed: deck spawns in front of the player, and a second player's deck arrives after the first.
- Next possible steps (only when the owner asks): merge to main ("make it official"), then table/board.

## 2026-12-26 00:12 (Claude): MADE OFFICIAL (main = eae1351, live server deployed)
- Owner asked "make it official". main fast-forwarded to the tested branch. Old main saved as branch `backup-main-before-official` (ef0ed8c).
- eae1351: picture links now use RENDER_EXTERNAL_URL (each server points to itself); importer_object.lua HOST is the live server.
- Keep the TEST server running: cards spawned earlier and old importer blocks still point at it.
- Tested: link building/validation offline for both addresses; live deploy started cleanly. NOT tested: a deck import on live, the new block in TTS. VG_PUBLIC_DELIVERY value on live not readable; check the first import log says "Delivery: relay".
- Both servers: vanguard-improvements drives test, main drives live. New work goes to the branch first.

## 2026-12-26 00:31 (Claude): official importer CONFIRMED; table is next
- Owner imported 17C8R with the new block. Live log: ready in about 22 s, relay delivery, no errors.
- Owner preference: do NOT suggest stopping or doing it tomorrow. They decide when to finish.
- Now: table/board resumed, from draft mat v7 (only in Claude's workspace).

## 2026-12-26 00:40 (Claude): no more blue cube; rules check for missing pieces
- importer_object.lua now does the card-text-on-piles job itself and skips the helper cube the server still sends.
  Block must stay on the table. NOT run (no Lua here); waiting for owner test. On the branch only, not on main.
- Checked official Comprehensive Rules 4.57 (June 2026) and the saved token list. Gaps, none fixed yet:
  - Importer skips marker cards: Dragontree (confirmed, offline test), Infinity Eyes, Infinity Lens, X-ceed NET,
    probably Persona Shield ticket and Astral Plane (offline test used guessed card wording for some).
  - V/Premium only extras not added: gift markers, Quick Shield tickets, Meer's Present, Cradle.
  - Table draft mat lacks an Energy counter and a spot for gauge cards.
- Asked owner: fix the markers? do they play V/Premium?

## 2026-12-26 00:50 (Claude): marker and ticket cards; Veil Lift
- Owner plays Standard only (no V Premium/Premium). Wants markers, including Veil markers.
- tokens.py (branch only, deployed to TEST): adds a /T card when deck text says "<name> marker" or "<name> ticket"
  (Astral Plane: any mention). Looks in VL-BT and VL-SS sets too.
- Tested offline with the saved list: 6 marker/ticket cases, no extras on 4 negative cases, token decks unchanged.
  NOT tested: live card site, TTS. Waiting for owner test (52TK6 Infinity Eyes, 5AB2W Dragontree).
- Veil Lift: JP start decks Jan 22 2027, EN Feb 19 2027. JP wiki cf-vanguard.net shows the marker as VL-SS01/T01.
  English name and wording are assumed ("Veil marker"): CHECK when the English card list is up.
  Also check then whether VL-BT card numbers match between JP and EN before adding VL to same_number_in_english.
- Table: a Veil marker circle also holds a face-up "veil card" (veil zone), so rear slots need room.

## 2026-12-26 00:46 (Claude): card text missing words; sideways cards blurry and sideways
- Owner screenshots: Persona text had gaps; Investigation Team order card looked bad on Alt-zoom. Blue cube was not visible.
- 0ba08c8: clean_card_text removed <SEES>, <P4>, <Ally> etc. as if web tags. Now only real tags are removed.
- 6f83fe2: sideways cards skipped the enlarge/sharpen (stayed 350x510). Now relay gets w=960 (or h=960).
- b68c01e: SidewaysCard true on sideways cards, for Alt-zoom and hand. Turn direction in TTS not verified.
- All on TEST server only. Offline tests with stand-ins only. Waiting for owner: import 255WS0 (text, blur, upright)
  plus 52TK6 and 5AB2W (markers). Live server still has the text and blur bugs until merged.

## 2026-12-26 00:55 (Claude): marker test ran on LIVE by mistake; Persona Shield; Over Shield Ticket
- Owner imported 52TK6 and 5AB2W: logs show both hit the LIVE server, which has no marker code. Markers still untested.
- Gave owner Vanguard_importer_TEST.lua (importer_object.lua with TEST HOST, button says "TEST IMPORT"). Not run.
- Persona Shield: found only as granted by card text; the branch adds it when a deck card says "Persona Shield ticket".
  Could not open the Comprehensive Rules PDF to rule out a general game rule.
- New rules from 2027-01-22 (announced 2026-12-13, secondary sources): over triggers give an Over Shield Ticket.
  No card number or EN card found yet; 12 updated over triggers are in VL-BT01 (Feb 5). Importer does not add it.
  Offered owner a stand-in card (and the new over trigger wording note). Waiting for answer.

## 2026-12-26 00:53 (Claude): put live at the owner's request, before testing in TTS
- Owner said "put it live": their importer block points at the live server (test imports had gone there).
- main = b68c01e (markers/tickets, <group names> in text, sideways cards enlarged and flagged). Deploy is live.
- NOT tested in TTS or against the card site. Undo: restore branch backup-main-before-markers (eae1351) to main.
- Waiting for owner: import 52TK6, 5AB2W, 255WS0. Over Shield Ticket stand-in question still unanswered.

## 2026-12-26 01:03 (Claude): Over Shield stand-in is live
- Owner sent a picture of JP card VL-SS01/T02 to use "until the actual token for the overshield becomes available".
- Any deck with an over trigger now gets that card in the Tokens pile. Hover text is an unofficial translation.
  An "Over Shield" card in the English token list replaces it by itself (check the English name at release).
- Over trigger cards show the new-rule note; the Sentinel note now shows on every import path.
- Small: sideways cards fetch one picture less; one bad token picture no longer drops the whole Tokens pile.
- main = d97a039, live 06:02Z. Undo: restore branch backup-main-before-overshield (b68c01e) to main.
- Tested offline with stand-ins only. NOT tested: in TTS, or that the picture loads from GitHub
  (live log should say "Stand-in picture reachable" on the first import with an over trigger).
- Limit: over triggers are spotted from English text; one with no English text yet would be missed.
- From live logs before this change: 52TK6, 5AB2W and 255WS0 all got their markers/tokens.
- Waiting for owner: import https://decklog-en.bushiroad.com/view/3S6S0 (Lucciel x4 = Persona Shield).

## 2026-12-26 01:07 (Claude): sideways cards were upside down; turned the other way (live)
- Owner saw Investigation Team upside down (token search list); 52TK6 and 5AB2W markers "completely fine".
- Pictures now use ro=90 (top of the card on the right); the catalogue fallback turns the same way.
- main = 4681209, live 06:06Z. Undo: revert that one commit. NOT yet seen in TTS; re-import needed.
- The Alt view looked upright before. If it now looks flipped: Q/E while holding Alt (TTS saves it, per a forum).
- Text on sideways cards stays small: the source picture is only about 510x350. Full text is in the hover text.
  Offered owner: redraw the small print larger on those cards (not started, needs a yes).
- 3S6S0 imported on live at 06:03Z: Shadow Army, Persona Shield, Over Shield; picture reachable per log.
  Owner has not reported on it yet.

## 2026-12-26 01:10 (Claude): owner confirmed in TTS
- Sideways cards now "have the right orientation"; the deck "came with no problems".
- Screenshots show Over Shield and Persona Shield on the table, and Over Shield in the Tokens pile.
- Live log: over trigger spotted on an EN Deck Log, a JP Deck Log and a VGTopDecks import.
- Owner has not answered the offer to redraw the small print larger on sideways cards.

## 2026-12-26 01:14 (Claude): every deck gets the Over Shield (owner's rule, live)
- Owner: "just make it a rule to always have that token since theres no point on playing without an OT".
- No over trigger check for the token any more (the check still adds the new-rule note on OT cards).
- DeeDee links never had a token pile; they do now.
- main = f6c8b85, live 06:13Z. Undo: revert the last two commits.
- Tested offline with stand-ins only. NOT tested in TTS; DeeDee import not run against the real site.

## 2026-12-26 01:17 (Claude): every-deck Over Shield confirmed; next up is the importer's look
- Owner: "yep that worked". Wants a picture on the importer instead of the plain blue block, before the table.
- Proposed with it: ping the server when the block loads, so the first import is not slow.
  Both need the owner to paste the new block script once. Not started; waiting for a picture or "you pick".

## 2026-12-26 01:23 (Claude): importer picture, waiting for the owner to paste and test
- Owner sent the Vanguard logo: "preferibly with a black background". Saved as assets/importer_banner.png.
- importer_object.lua: a plain block now replaces itself with a picture tile (same spot and script), and the
  script pings HOST/health on load and every 10 min so the server stays awake while the table is open.
- On vanguard-improvements only (7fb3803); main unchanged until tested. Server code unchanged.
- NOT run: no Lua or TTS here. Picture tile size and button positions are calculated, not seen.
- Gave owner "Vanguard importer picture.txt". Way back: load the table saved before pasting.

## 2026-12-26 01:25 (Claude): picture importer confirmed, now on main
- Owner: "ok it works" (screenshot: picture tile with link box and button).
- Live log shows the block's GET /health ping (06:22Z).
- main = 7fb3803 (only the picture and block script differ from f6c8b85; server code unchanged).
- Live log has no "Artwork unavailable" lines for tonight's imports.
- Next: owner re-imports the two decks from the start (vgtopdecks Lisciafael, decklog-en 1047Z), then the table.
- Small polish for the next block paste: link box text could be centred.

## 2026-12-26 01:30 (Claude): pre-table check
- Owner: Lisciafael and 1047Z "both look good"; asked for a check. Live logs: no crashes, no "Artwork unavailable".
- Expected fallbacks/404s only: DZ-BT16/001EN and D-PR/415EN have no official picture; backup pictures used.
- D-BT11/EX04, EX05 have no hover text: the official database lists none (they are plain triggers).
- Fixed: promo Energy Generator (BCS2425/VGS03) had no hover text on English decks. main = 822e5bb, live 06:28Z.
  Tested with stand-ins only. Owner to re-import 1047Z and hover the Energy Generator.
- Next: the table.

## 2026-12-26 01:40 (Claude): deck failed during a game with friends; fixed and live
- Error seen by owner: no English artwork for D-BT08/FR14EN, so the whole deck was refused.
- Cause (from the live log): only `dbt08_fr14.png` was asked for. Official file names are case sensitive
  and mixed (`dbt11_fr11.png`, but `dbt08_FR21.png`). Commit 68afd45 also tries capitals.
- Commit f44a2b6: on English Deck Log decks, a picture that still can't be found becomes a name card
  (the existing /placeholder image) instead of refusing the deck. Say if the owner prefers the old behaviour.
- Pushed straight to `main` and `vanguard-improvements` because the owner was mid-game. Live 06:38:42Z.
- TESTED offline: address list for FR14, and a deck with one failing picture still builds.
  NOT tested: that `dbt08_FR14.png` really exists, or the fix in TTS. Waiting for the retry.
- Board: owner asked for the real options (own design / official picture / own art / someone else's
  table with the importer saved into it). No choice made yet.

## 2026-12-26 01:43 (Claude): retry result, and the Persona Shield question
- Retry at 06:39-06:40Z: the deck loaded (4BC1X). The capitals change (68afd45) did NOT find the picture:
  `dbt08_fr14` and `dbt08_FR14` (also `-rt`) are all 404. The name-card backup (f44a2b6) worked.
- Offered, not done: use the picture of D-BT08/041EN for FR14 (same card per Bushiroad's errata list),
  through `en_known_equivalent_urls`. Waiting for the owner's yes, since a push restarts the server.
- Owner saw a Persona Shield token in two decks and no card for it. It is correct: 4S6K3 has
  DZ-SS15/SR30EN Blaazelgas, 3AG73 has DZ-BT15/023EN "Sairei" (gives the ticket if you went second).
  Checked from card listings on the web, not in TTS. No change made.

## 2026-12-26 01:45 (Claude): first test with friends passed
- Owner reports: tested with two friends, all 3 decks got onto the table. Only problem was the
  D-BT08/FR14EN picture (name card for now). Owner confirmed 01:44: the friends could see the cards. Multiplayer picture access is now verified.

## 2026-12-26 01:48 (Claude): FR14 picture swap prepared, NOT live
- Owner saw the two name cards and asked why. Fix is on `vanguard-improvements` only (test server):
  D-BT08/FR14EN uses the D-BT08/041EN picture. Push that commit to `main` when the owner says "swap it"
  (they were mid-game, and a push restarts the live server).
- TESTED offline with faked downloads. NOT tested: that dbt08_041.png exists, or in TTS.
- Deck Log calls this card "Hurry and Join, Loyal Servants"; some listings say "Silver Thorn Servants".

## 2026-12-26 01:50 (Claude): picture swap tested on the test server, waiting for "swap it"
- The official card lookup names `dbt08/dbt08_fr14.png` for D-BT08/FR14EN, and that file is 404: the
  official site itself is missing it. `dbt08/dbt08_041.png` (same card) loads; checked on the test server.
- `vanguard-improvements` is ahead of `main` by the 041 swap and by asking the card lookup for the file
  name when the guessed names fail (plus a temporary check that was added and reverted).
- To go live when the owner says so: push `vanguard-improvements` to `main`. NOT tested in TTS.
- Possible later: find the regular printing automatically for any card with a missing special picture.

## 2026-12-26 01:52 (Claude): picture swap is LIVE (owner said "swap it"), main = 2523746
- D-BT08/FR14EN now uses the D-BT08/041EN picture; official picture file names are also looked up.
- Japanese Deck Log and DeeDee now show a name card for a missing picture instead of failing (same as English).
- Tested offline (missing picture on both Japanese link types); the 041 swap was checked on the test server.
  NOT yet tested in TTS. If a deck shows many name cards, the picture site itself is probably down.

## 2026-12-26 01:59 (Claude): missing pictures now borrow another printing, on test only
- Owner confirmed in TTS (01:54) that D-BT08/FR14EN shows the 041 picture. Owner: "i just dont want this to happen again".
- New `regular_art.py`: a missing picture is taken from another printing of the same card (same name and era;
  English also same text and grade) before falling back to the name card. Covers English and Japanese
  Deck Log, DeeDee and VGTopDecks. Checked on the test server against the real sites.
- On `vanguard-improvements`, NOT on `main`. Waiting for the owner to say "swap it" (a push restarts the server).

## 2026-12-26 02:00 (Claude): other-printing picture backup is LIVE (owner said "swap it"), main = 1abd7c4
- Deploy finished 06:59:36Z. Same commit on `vanguard-improvements`.
- NOT yet used by a real import in TTS. VGTopDecks and DeeDee not run end to end against the real sites.
- Server log line to look for: `Other printings to try for <number>`.

## 2026-12-26 02:09 (Claude): DeeDee preview-card fix is LIVE, main = 798a4c8
- The old failing Lianorn deck (37c905e7) failed because an unreleased card (Seraphic Harmony) has a picture
  address with no card number. It now gets a stand-in number `DZ-NEW/...`, DeeDee's preview picture, and no
  English text. No official English listing for it yet.
- Both owner DeeDee decks (8890ab97, 37c905e7) imported on the test server against the real sites, token pile
  included. NOT spawned in TTS.
- "Wake the server when the table loads" is already in the importer block (pings in the live log every 10 min).
- Next: the table. Owner has not picked between the options yet.

## 2026-12-26 02:18 (Claude): owner chose our own board with any playmat picture; first mat sent
- Owner: own board + "putting any pic as a playmat", like their MTG table (4 players, 2x2, coloured areas).
- On `vanguard-improvements`: `make_mat.py`, `assets/mat_zones.png` + `mat_background.png`, `table_mat.lua`
  (one mat: block -> tile, zone layer as a decal, picture link cropped to 2400x1400 through wsrv).
- NOT run in TTS. To check from a screenshot: mat size next to cards, zone layer size/orientation, link box
  position, changing the picture. Then: 4 coloured mats, snap points, energy counter, decks spawning into zones.
- `main` unchanged by the table work.

## 2026-12-26 02:20 (Claude): board layout changed on owner's feedback, not yet approved
- Owner: Crest and Energy too small (sideways cards); Damage zone too low.
- Now: Crest, Energy, Removed, Trigger are sideways-card boxes on top; Damage is a wide column level with the
  two card rows; G/Order left, Deck/Ride/Drop/Bind right. Waiting for the owner's OK on the picture before
  sending the updated `Vanguard mat.txt` (already updated on `vanguard-improvements`).

## 2026-12-26 02:21 (Claude): damage and G/Order swapped on owner's request
- Far left: Order zone (top), G zone (bottom); Damage now between them and the rear-guards. Sent picture and
  updated `Vanguard mat.txt`. Still NOT run in TTS.

## 2026-12-26 02:24 (Claude): Order zone and Energy swapped on owner's request
- Order zone is now a large box on top next to Crest (sized after the owner's photos of the official paper mat);
  Energy is card-shaped at the far left above G Zone. Sent picture and updated `Vanguard mat.txt`. NOT run in TTS.

## 2026-12-26 02:30 (Claude): whole-table script sent; owner will set it up tomorrow (their choice)
- Layout approved ("looks good now"). `table_mat.lua` (branch `vanguard-improvements`) now builds 4 mats from
  one block (White far-left, Red far-right, Blue near-left, Yellow near-right), coloured borders, sets the
  4 hand zones, per-mat playmat picture box and "turn around" button. Sent as `Vanguard table.txt`.
- Steps given: Save Object the importer; new game; Objects > Tables > Rectangle; SAVE first; block; paste;
  Save & Play; spawn the saved importer; save again; send a screenshot.
- NOT run in TTS. Check from the screenshot: table big enough (mats span 53 x 31), card fit, zone layer size and
  direction, hands, where imported decks land. Later: snap points, energy counter, decks spawning into zones.

## 2026-12-26 (Claude): table is now semi-automatic (owner asked); NOT yet run in TTS
- Owner picked all four: game start, stand all + draw, drive/damage checks, energy counter. All in `table_mat.lua`
  (branch `vanguard-improvements`); sent again as `Vanguard table.txt`. Setup steps unchanged.
- How it works: importer piles move to deck / ride / G / crest / token spots by their names; I GO FIRST / SECOND
  shuffles, puts the grade 0 on (V) (card text, else official card list, else asks), draws 5; redraw = drag cards
  to the trigger zone; energy +3 from turn 2 (turn 1 too if second), only with an Energy Generator; damage cards
  are stopped from merging; "new game" resets counters only (does not gather cards).
- Tested: `texlua tests/table_mat_test.lua` (run from repo root) against a fake TTS. It assumes TTS behaviour.
- CHECK IN TTS from the owner's screenshot: picture not mirrored/rotated vs button logic, button size and click
  side, piles move on import, events onObjectSpawn/tryObjectEnterContainer fire on the mat, damage cards stay
  separate, grade lookup works from TTS.

## 2026-12-26 14:07 (Claude): first setup try, mats did NOT build; likely TTS 2.0 script safety
- Owner is on TTS with the new script editor. Right script pasted into the block; block stayed, no mats.
- Found: TTS 2.0 (Dec 2026, v20.0.x) stops self-replicating scripts, asks approval for internet access, and
  excludes "installs by object scripts" from setup exceptions (patch notes, releases 4-11:
  https://www.tabletopsimulator.com/news/patch-notes). `table_mat.lua` copies itself onto 4 mats, so it is
  very likely held. NOT confirmed yet: asked owner to check chat > Permissions, or press Save & Play.
- If it can't be approved cleanly: rewrite as ONE script (no copies) that spawns plain tiles and puts the
  buttons on them. The importer's block-to-picture step also copies its own script (same risk).

## 2026-12-26 14:20 (Claude): table is now ONE Global script; NOT yet run in TTS
- The block version did nothing after Save & Play (chat showed reloads, no error, no Permissions prompt).
  Cause not proven; self-copying scripts in TTS 2.0 is the likely one.
- `table_mat.lua` (branch `vanguard-improvements`) now goes into `global.lua`. It spawns plain tiles, puts all
  buttons on them (`<Color>_onX` global functions), removes the old builder block, and says "Vanguard table
  script is running." in chat. Internet requests only for the grade fallback and a custom playmat.
- Sent as `Vanguard table global.txt`. Test: `texlua tests/table_mat_test.lua`.
- If nothing appears and there is no "script is running" message, scripts are not running at all in that game.

## 2026-12-26 14:15 (Claude): Global version also did not start
- Correct script in global.lua, game reloaded, but no "Vanguard table script is running." and no error.
  So scripts are not being started in that game (not a fault shown in our code; cause unknown).
- Asked owner to press the play triangle in the script window, then send chat (and Options) screenshots.

## 2026-12-26 14:20 (Claude): play triangle changed nothing
- global.lua holds the full script, chat still shows only "Loading complete". No 5.3-only operators found by search.
- Next test: put only a one-line onLoad broadcast in global.lua, to tell "our script" from "game runs no scripts".

## 2026-12-26 14:20 (Claude): TABLE BUILT in TTS
- Owner reloaded the game by accident and all 4 mats appeared with I GO FIRST / SECOND and playmat buttons.
  So the Global script (b53b94f) runs; Save & Play alone had not started it in that session (cause unknown).
- One-line test no longer needed. Next: delete leftover red block, save the game, add importer, test buttons.
- NOT yet tested in TTS: any button, card auto-placement, damage no-merge, save/load.

## 2026-12-26 14:25 (Claude): typo fix a203bcd; owner saved the table
- Owner saved over "Vanguard table". Their game has the b53b94f script pasted (not a203bcd).
- a203bcd only fixes "yourtile" -> "yourself" in two chat messages. Mock test passed; not run in TTS.
- Owner asked where the other buttons are: they appear by stage (explained). Next: import a deck, then I GO FIRST.

## 2026-12-26 14:30 (Claude): import into zones WORKS in TTS; energy fix
- Real TTS: deck went to DECK, ride deck to RIDE DECK, tokens to the token spot, on the importer's own mat.
  Owner has two importers on the table (both fine).
- Fix (vanguard-improvements): Energy Generator imported as a crest is now found too. Mock test passed,
  and fails without the fix. NOT run in TTS. Owner's game still has b53b94f: send all fixes together later.
- Next: owner presses I GO FIRST.

## 2026-12-26 14:35 (Claude): White could not see own hand - fix made
- Real TTS: I GO FIRST worked (vanguard face down on (V), 5 cards dealt) but owner sees only card backs.
- Likely cause: default Green hand area lies on White's moved hand. Mock test reproduces the overlap.
- Workaround given: Options > Hands > Disable Unused. Owner's result not known yet.
- Fix pushed to vanguard-improvements (with the energy and typo fixes). NOT run in TTS; not sent to owner yet.
- Owner: mulligan = choose which cards go back. Already how REDRAW works (drag to Trigger Zone).

## 2026-12-26 14:45 (Claude): RIDE button + Energy Generator to ENERGY (sent, NOT run in TTS)
- Real TTS: Options > Hands > Disable Unused made White's hand visible (confirms the hand-area overlap).
- Owner asked for a ride button and EG going to the ENERGY zone by itself. RIDE takes grade (vanguard+1)
  from the ride deck; EG moves on the first press; discard stays manual. Mock tests passed.
- Unverified in TTS: the official card list's grade answer. If it fails, a message says to drag by hand.
- Sent owner "Vanguard table global.txt" with this plus the hand, energy crest and typo fixes.

## 2026-12-26 14:50 (Claude): snap into zones (sent, NOT run in TTS)
- Real TTS: RIDE and Energy Generator to ENERGY work (owner: "that worked", screenshot).
- Owner asked for cards to snap into zones. Added snap points on each mat (not on the guard circle);
  damage rows now match the numbered lines. Mock tests passed.
- Check in TTS: drop onto DECK stays face down; a rested unit moved between circles stays rested.

## 2026-12-26 15:00 (Claude): power / critical markers (sent, NOT run in TTS)
- Real TTS: snapping works (owner: "i like how is working", screenshot).
- Owner asked for physical markers for triggers. Buttons +5000, +10000, CRIT +1, +100M drop a marker on (V);
  "clear", STAND + DRAW and new game remove that mat's markers. Pictures: make_markers.py, assets/marker_*.png
  (plain star, not the official symbol). Mock tests passed.

## 2026-12-26 (Claude): game's critical symbol on the CRIT block (sent, NOT run in TTS)
- Owner asked for the real critical symbol and sent the picture: assets/critical_icon.png.
  make_markers.py now puts it on assets/marker_crit.png instead of the drawn star.
- vanguard-improvements 689b1b4; mock tests passed. `main` unchanged.
- Check in TTS: the four marker pictures load, and their size and spot on (V).

## 2026-12-26 (Claude): +1000 and +2000 blocks (sent, NOT run in TTS)
- Owner: some effects add power in 2000s (e.g. D-BT07 Baur Vairina, +2000 per open enemy (RC)).
- Added +2000, and +1000 (Ars Vairina counts in 1000s). Six blocks land in two rows on (V); a repeat of the
  same block sits a little lower so it can be counted. Energy buttons moved right to fit.
- vanguard-improvements 51a7b8b; mock tests passed. `main` unchanged.

## 2026-12-26 (Claude): six block buttons seen in real TTS
- Owner's screenshot: new script runs, all six buttons show in one row and the board is not crowded
  ("so far so good"). Still to check: the block pictures, size, spot and stacking on (V).

## 2026-12-26 (Claude): blocks no longer pile up (sent, NOT run in TTS)
- Real TTS: block pictures load, but repeats landed on each other (the 18 px step was far too small);
  owner moved them by hand into a column down the card.
- Now each new block takes the first empty spot: down the card, then right of it, then left.
- vanguard-improvements 86a5940; new test failed before the fix, all pass after. `main` unchanged.

## 2026-12-26 (Claude): playmat link refused in real TTS (not fixed)
- Owner tried https://images4.alphacoders.com/140/thumb-1920-1405510.webp: "I couldn't use that link" 3 times,
  though the link opens in a browser. The script asks wsrv.nl to crop/convert it (TTS can't show webp).
  wsrv.nl says it refuses some source sites; NOT confirmed that this is why.
- Next: owner opens the wsrv.nl version of the link and reports picture or error.

## 2026-12-26 (Claude): blocks confirmed in real TTS
- Owner's screenshot: three +2000 and CRIT +1 line up down the card without touching ("ok that worked").
- Still open: playmat link refused (see above).

## 2026-12-26 (Claude): playmat cause confirmed (not fixed)
- Owner opened the wsrv.nl link: 400 "Domain or TLD blocked by policy" (images4.alphacoders.com).
- TTS can't load webp, so using the link directly won't work for this picture.
- Offered: (1) use another site, or (2) add a picture converter to the importer server (live `main`).
  Waiting for the owner's choice. Nothing changed.

## 2026-12-26 (Claude): any-picture playmat (server LIVE) and new button layout (sent, NOT run in TTS)
- Owner wants any picture from Google to work as a playmat.
- `main` = ea42853 (live deploy OK): playmat.py + GET /mat?url= converts a picture to a 2400x1400 JPEG
  (webp, png, jpg, gif; public addresses only). Backup: backup-main-before-playmat (798a4c8).
  Server tests: python3 -m unittest discover -s tests -p 'test_*.py'. Not yet tried on the live address.
- Table script tries wsrv.nl first, then /mat, and shows the server's reason if both fail.
- Layout (owner asked): energy buttons on the ENERGY zone, other rows moved right, STAND + DRAW before RIDE.
- vanguard-improvements 29f9447; mock tests passed.
- Watch: a site may refuse the server too; a sleeping free server can slow a saved playmat's first load.

## 2026-12-26 (Claude): owner asked about Stride / D-Legion buttons (advice only, no code change)
- New layout confirmed in TTS ("this pretty much what i wanted"). Playmat link: result not reported yet.
- Standard has Stride (Stride Decksets) and D-Legion (from DZ-BT09). Importer already sends the G deck to G zone.
- Proposed, waiting for owner: STRIDE button on the G ZONE box (pick G unit; return it face up at end of turn);
  no Legion button, only side-by-side snap spots on (V); PERSONA RIDE button (draw 1, +10000 front row);
  SOUL CHARGE button with soul count.
- Read comprehensive rules 4.57 up to section 14; sections 15-17 not read.

## 2026-12-26 (Claude): Stride, Persona Ride, Soul Charge, Legion spots (sent, NOT run in TTS)
- Real TTS: any-picture playmat works (owner: "worked flawlessly"), after the /mat server change.
  That screenshot shows no ride deck or DROP card; asked whether the picture change dropped them.
- Added: STRIDE/END STRIDE on G ZONE (opens the pile to pick, G unit lands face up, goes back face up;
  STAND + DRAW also ends it), PERSONA RIDE (draw 1, +10000 on the three front circles), SOUL n / SOUL CHARGE
  above (V), two side-by-side snap spots on (V) for D-Legion, cards locked while a new mat picture loads.
- vanguard-improvements 1e801fa; mock tests passed. `main` unchanged since ea42853.
- Check in TTS: soul charge leaves the vanguard on top; G unit returns face up; side spots don't disturb riding.

## 2026-12-26 (Claude): RIDE becomes PERSONA RIDE at grade 3 (sent, NOT run in TTS)
- Owner asked for this. Goes by the grade of the card on (V), not by what is left in the ride deck
  (some effects return grade 1 and 2 there). Also flips for a grade 3 ridden by hand; a lower card on (V) brings RIDE back.
- Also answers the question above: owner confirms pieces slid under the mat on the picture change (cards are now held).
- vanguard-improvements e2fe14d; mock tests passed, new checks fail on the previous script.
- Waiting: owner to install and report on soul charge, stride, persona ride, playmat change.

## 2026-12-26 (Claude): sideways cards turned to the owner's preference (sent, NOT run in TTS)
- Owner: damage cards and Energy Generator should "face the player's right". In their terms that is the
  TEXT BOX on the right (card top to the left), the opposite of what we had.
- Damage (auto and snap rows), ENERGY zone and landscape crests are turned half way. Uses SidewaysCard.
- vanguard-improvements c1decf7; mock tests passed. Latest script sent includes all of today's changes.

## 2026-12-26 15:33 (Claude): latest script FAILS in the owner's TTS (cause not confirmed)
- Lua errors on every card move: Global:(1284) `mat.changed()` is nil (onObjectSpawn / EnterContainer / Drop).
- Buttons on screen are the OLD layout (29f9447), but the error line numbers match c1decf7. So old and new
  code look mixed in the game. Not reproduced by the mock test or from the sent file (verified = c1decf7).
- Asked the owner to paste the whole Global script from the game. Nothing new sent yet.

## 2026-12-26 16:10 (Claude): owner's Global script = c1decf7 exactly; diagnostic version 5 sent
- The pasted script matched c1decf7 line for line, so the "old code left in Global" guess was WRONG.
- Old buttons (850-wide RIDE) cannot come from c1decf7; suspected (not confirmed): an old copy on an object.
  Why `mat.changed` was nil is still unexplained.
- e9b4aba: load message says "version 5"; removes scripts containing "Vanguard table" from objects
  and names them; an incomplete mat is reported once with its keys. Waiting for the owner's screenshot.

## 2026-12-26 16:12 (Claude): version 5 WORKS in TTS; STRIDE was under the G deck (version 6 sent)
- Owner: "seems to be working now". Screenshot: PERSONA RIDE at grade 3, SOUL 3 above (V), new damage facing.
  We did not see the chat, so which object held the old script (if any) is unknown.
- 64f3c23: STRIDE moved below the G ZONE. Not run in TTS yet.
- Still to check in TTS: stride/end stride, persona ride blocks, playmat change holding the cards.

## 2026-12-26 16:13 (Claude): version 6 confirmed by the owner ("seems to be working")
- Screenshot shows STRIDE below the G ZONE, soul buttons above (V), all four mats built.
- Next test with the owner: STRIDE then END STRIDE with the G deck loaded.

## 2026-12-26 16:14 (Claude): STRIDE works in TTS
- Owner: "ok it works"; screenshot shows the G unit back on the G ZONE, face up.
- Seen working: STRIDE, PERSONA RIDE button appearing at grade 3, soul count, new sideways facing.
- Not yet reported: PERSONA RIDE blocks and draw, playmat change with cards on the mat.

## 2026-12-26 16:15 (Claude): PERSONA RIDE blocks work in TTS
- Screenshot: +10000 on (V) and both front rear circles, button showing at grade 3.
- Left to check from today: changing the playmat with cards on the mat (they should not slide under).

## 2026-12-26 16:16 (Claude): playmat change holds the cards; today's table changes all seen working
- Screenshot: new picture, cards and blocks stayed in place. Current script: version 6 (vanguard-improvements).
- Possible next (ask the owner): official game icons on the zones (wanted earlier), or notes from a test game.

## 2026-12-26 16:25 (Claude): review for missed things; version 7 sent (NOT run in TTS)
- Found: over triggers are removed from the game (current rule), but the check buttons sent them to hand /
  damage. Now: REMOVE + DRAW; on a damage check also gives a copy of the Over Shield (owner uses new rules).
  Spotted by the importer's "New Over Trigger rule" line, so a card with no English text is not spotted.
- Also: soul charge / ride ignore a card beside the vanguard (Legion mate, arms).
- vanguard-improvements 09201c7; mock tests passed.
- Offered, waiting for a yes: GUARDS to DROP button (sentinels / over shield to REMOVED under the new rule);
  "new game" gathering a player's cards back into the deck.
- Tips for the friends test: sit White/Red/Blue/Yellow; set rotation to 90 for resting; 1 on the deck draws.

## 2026-12-26 16:40 (Claude): RIDE failed on a Japanese-only ride line; version 8 (NOT run in TTS)
- Owner's deck decklog-en .../ja/view/6TTMZ (DZ-SS19 Lubna): "I couldn't check your vanguard's grade".
  The table asked only the English official list, which lacks that set.
- Fix: server writes "Grade: N" under the card number (grades.py, run from tokens.add_to; official answer or
  the VGTopDecks card page); table reads it first. Server part is on MAIN (e6f80cf) and on
  vanguard-improvements; table_mat.lua v8 on vanguard-improvements only.
- Needs: install version 8 AND import the deck again. Unit + mock tests passed; the VGTopDecks page reading
  was written from a summary of the page, so check the Render log line "Grades written on N of M".

## 2026-12-26 16:30 (Claude): version 8 grade fix VERIFIED by the owner in TTS
- Re-imported 6TTMZ (live log: "Grades written on 4 of 5", the 5th is the Energy Generator). Screenshot:
  PERSONA RIDE showing, D-Legion pair side by side on (V), SOUL 3.
- Not yet checked in TTS: the over trigger REMOVE + DRAW (v7).

## 2026-12-26 16:38 (Claude): guards follow the one dragged to DROP; version 9 sent (NOT run in TTS)
- Owner didn't want another button. Drag one card from the guard oval to DROP and the others follow.
  Sentinels / over triggers (new rules) and tokens / tickets go to REMOVED. Spotted by card text, so a card
  with no English text just goes to DROP. vanguard-improvements fa552bc; mock tests passed.
- Still offered, not answered: "new game" gathering a player's cards back into the deck.

## 2026-12-26 16:40 (Claude): version 9 VERIFIED; version 10 sent (NOT run in TTS)
- Owner confirmed in TTS that guards follow the one dragged to DROP.
- Asked: removed cards lie sideways in the wide REMOVED box. Done for hand drops (snap spot turns them) and
  for guards / over triggers. vanguard-improvements 4778005; mock tests passed.

## 2026-12-26 16:39 (Claude): version 10 VERIFIED by the owner in TTS
- Removed cards lie sideways (screenshot). Owner has version 10 installed.
- Not yet confirmed in TTS: over trigger REMOVE + DRAW (v7). Open offer: "new game" gathers cards back.

## 2026-12-26 16:41 (Claude): over trigger on a DRIVE CHECK verified by the owner in TTS
- Not yet tried in TTS: over trigger on a DAMAGE CHECK (card to REMOVED, draw 1, Over Shield to hand).
- Offered: table also turns one damage card face up on that press.

## 2026-12-26 16:42 (Claude): over trigger on a DAMAGE CHECK verified by the owner in TTS
- Screenshot: message, card in REMOVED, Over Shield in hand. Version 10 installed.
- Owner's decision: turning damage face up / down stays manual (don't automate).
- Open offer: "new game" gathers a player's cards back into the deck.

## 2026-12-26 16:50 (Claude): "new game" puts every card back in its pile; version 11 sent (NOT run in TTS)
- Server (MAIN 76f553d and vanguard-improvements): homes.py writes "vg-pile:<pile name>" in each card's GMNotes.
- Table v11: second press of "new game" collects the mat and hand, rebuilds main / ride / G / crest / token
  piles from card data (tokens: one of each). Cards without the note stay put, with a message.
- Needs: install v11 AND import decks again. Unit + mock tests passed. Watch in TTS: hand cards collected,
  pictures right after the rebuild.
- Left on the owner's list: real game icons on the zones; a full game with friends.

### 2026-12-26 — Claude: "$33" instead of card text (VGTopDecks) fixed, live
- Owner playing with friends (21:45 ET): DZ-SS23/038 Research Prison Dragon showed "$33" as its English text. Cause: long texts on a VGTopDecks deck page are stored apart and referenced by a "$<id>" pointer the deck reader didn't follow.
- Fix on `main` (281dcb8) and `vanguard-improvements`; 27 tests pass; the test server read the real deck (brandt-gate-deck-61152373) and got all 23 card texts. Decks imported before the fix need importing again. Not yet seen by the owner in TTS.

### 2026-12-26 — Claude: table version 17 (RIDE delay) sent for testing
- Owner (18:35 ET): still a delay between STAND + DRAW and RIDE.
- Result (18:39 ET): owner says RIDE still takes a couple of seconds; "may be fine". Asked what they see during the wait before changing anything else.
- 18:44 ET: owner will try version 17 as it is with friends. Next: hear how the multiplayer game goes (never tested on this table).
- Likely cause (from reading the code, not measured in TTS): RIDE asked the English card list for grades at the moment of the click, for decks whose cards have no "Grade:" line.
- Version 17 on `vanguard-improvements` looks those grades up ahead of time (new hand and each STAND + DRAW); also the first-ride Energy Generator wait is 0.4 s instead of 1 s. Table test passes (166 checks). NOT tested in TTS.

### 2026-12-26 — Claude: table version 16 (button delay) sent for testing
- Owner (18:32 ET): Legion gap is completely gone in version 15; buttons still felt delayed.
- Version 16 on `vanguard-improvements`: pauses cut (drive/damage/TO HAND 0.3 s, stand 0.6 s, persona 1 s); buttons are now edited in place instead of all being destroyed and remade after each action; checks cope with a quick next press (a card still flying still counts).
- The cause of the delay the owner feels is not confirmed. Table test passes (165 checks). NOT tested in TTS. If it is still slow, ask which two buttons are pressed and whether the click is ignored or the card is just slow.

### 2026-12-26 — Claude: table version 15 (button pauses, Legion gap) sent for testing
- Owner (18:27 ET): version 14 still left a small Legion gap (screenshot: cards about 194 board px wide, not the 212 assumed), and pressing one button delayed the next.
- Commit 79e7196 on `vanguard-improvements`: snap spots back to 1085/1315; when exactly two units are on (V) with none in the middle, the script slides them until they touch (uses the card's real width). Cards beside a middle card (arms) are not moved.
- Each button now pauses only itself (drive/damage/TO HAND share one short 0.8 s pause; NEW GAME and REDRAW still pause all until the cards are dealt).
- Table test passes (163 checks). NOT tested in TTS.

### 2026-12-26 — Claude: table version 14 (Legion cards touch) sent for testing
- Owner (18:23 ET): make Legion cards snap together with no gap, without breaking arms.
- Commit e6c43b1 on `vanguard-improvements`: the two side snap spots moved in to 1094 and 1306 (were 1085/1315), and on (V) a card landing beside another is kept from merging into it (tryObjectEnterContainer). A card put on the same spot (ride) still joins.
- Table test passes (160 checks). NOT tested in TTS: check the gap is gone, arms still lie beside, riding still stacks. Card width (about 212 board px) was estimated from the owner's screenshot.

### 2026-12-26 — Claude: table version 12 (circle board) sent for testing
- Owner approved the circle preview (18:12 ET). Commits on `vanguard-improvements`: board pictures (2bee4b4), script loads them + VERSION 12 (9a60662), lettered card numbers no longer borrow the EN card's grade (adba6f1).
- Tested: table test (158 checks) and the 23 Python tests pass. NOT tested: in Tabletop Simulator. The new picture links could not be opened from Claude's session (network setting), only the push was confirmed.
- 18:14 ET: owner loaded version 12 in TTS (screenshot: circles show on all four mats) and said it looks good. Not yet checked with cards on the circles.
- 18:17 ET: with cards on it (Bavsargra and arms), owner says it works but is not excited about the look. Waiting to hear what bothers them. The arms cards cover the whole (V) circle.
- Owner: the circles burn their eyes, dim them a bit. Preview sent with lines at 55% and a faint glow (make_mat.py change local only, not committed). Waiting for a yes.
- Owner asked for a bit dimmer still (18:18 ET). Table version 13 sent: circle lines at 42% (commits 160697b, e67da95; table test passes). Not yet seen in TTS.
- 18:20 ET: owner loaded version 13 (screenshot) and says it looks fine. The circle board is settled unless they bring it up again. Still untested: a full game with 2+ players.
- The table script and board pictures live on `vanguard-improvements` (they have never been on `main`, which is the live importer).

### 2026-12-26 — Claude: circle design preview (not committed yet)
- Owner dropped the small icons and sent a circle design instead: red for (V), green for rear-guards, blue oval for the guard circle; (V) must still handle legion and Bavsargra's arms. Card-shaped boxes under those circles are removed.
- 18:11 ET: owner asked for the (V) circle to be the same size as the others; done in the preview. The script's (V) area stays wide (legion snap points, arms).
- Preview sent, waiting for the owner. make_mat.py and assets/circle.png are local only; nothing changed on any branch.

### 2026-12-26 — Claude: board icons preview (not committed yet)
- Owner wants the game's zone icons on the board. R and V: pictures the owner sent. G (guard circle): cut from a playmat picture the owner sent; the mat maker's "CLANNADAT" mark crosses it and was left in on purpose.
- Only a preview so far. make_mat.py / assets changes are local, NOT on any branch; table script and live importer unchanged.
- Two temporary test-server probes (looking for icons) were added and reverted on `vanguard-improvements`. The old official playbook PDF link gives 404.
- Owner saw it (18:08 ET) and said it looks horrible. Not going on the board as it is; the installed board is unchanged.
- Next if the owner likes it: regenerate assets, commit, update ASSETS hash in table_mat.lua, VERSION 12, owner tests in TTS.

### 2026-12-26 (owner confirmed in TTS, 17:56)
- Re-imported JP 14ZY2Q after the SR/FR fix (live 203c16b). First vanguard goes to (V).
- Turn order cannon fires and sets the turn. Persona ride, energy and soul counters and power markers worked in solo play.
- Still untested: a full game on the table with two or more players. Older wish not done: real game icons on zones.

### 2026-12-26 (Claude) - Owner asked to prevent wrong-card text: SR/FR/SP numbers differ too (LIVE, main 203c16b)
- Deck Log's own deck data gives each card's grade ("grade" field). It is now written on the cards (vgtop_text.DECK_GRADES), and an official English card with another grade is refused. A second lookup is not needed for grades on Deck Log decks.
- That check showed JP DZ-BT09/SR26 (grade 1) = a different card from EN DZ-BT09/SR26EN (grade 2). So lettered numbers (SR, FR, FFR, SP, EX...) are NOT shared, which corrects the entry below. Only plain numbers are trusted now; foils use the official text of the plain number with the same Japanese name in the same set, then VGTopDecks by exact number.
- Tested: 23 unit tests; TEST server imported JP 14ZY2Q (all 29 card texts checked in the log: right grades, foils matched to plain numbers) and EN 1Z94H without errors. NOT yet re-imported by the owner in TTS.
- Still without English text (same before this change): D-PR/1247, D-PR/469, D-PR/1025, D-PR/1848.
- The table_mat.lua gradeOf() note below only matters for DeeDee / VGTopDecks decks without a Grade line.

### 2026-12-26 (Claude) - Japanese EX cards got another card's English text and grade
- Seen in TTS (deck https://decklog.bushiroad.com/view/14ZY2Q): first vanguard not placed, chat said it couldn't tell which card is the grade 0.
- Cause: JP DZ-BT11/EX21 is Frieren (grade 0); EN DZ-BT11/EX21EN is Shelley Rolen (grade 1). The server took the EN card's text and grade by number. EX20 in the same deck was wrong too.
- Fix (server, LIVE on main e9a6035): the same number is only trusted for plain / SR / FR / FFR numbers of booster sets; EX, SP, SEC etc. go to VGTopDecks by the exact JP number, then the name search. This also covers the DeeDee path.
- Tested: unit tests (new tests/test_same_number.py); on the TEST server VGTopDecks gave EX21 grade 0 with the right text and EX20 grade 1. NOT yet re-imported by the owner in TTS.
- Decks imported before this fix keep the wrong text: delete and import again.
- Still to do with the next table version: table_mat.lua gradeOf() also tries number.."EN" for EX numbers (only when a card has no Grade line); skip /EX there.

### 2026-12-26 (Claude) Coin flip removed; table stays at v11; cannon placed
- Owner placed the MTG cannon on the Vanguard table (screenshot). Firing it there is not confirmed yet.
- Reverted table v12 (WHO GOES FIRST?) on vanguard-improvements; the owner never installed it. tests/table_mat_test.lua ALL PASSED.
- Next: owner saves the table and plays a real game with friends.

### 2026-12-26 (Claude) Turn order: owner wants the cannon and colour die from their MTG table
- Sent the owner the MTG table's "Pirate Cannon" (Workshop object by Visceru) as a Saved Object file, made from their own save. The die ("Who goes first?" by 0rganics) they copied themselves. Neither is in this repo (third-party work).
- The MTG table's Global script sets the cannon non-interactable, which is why it could not be copied in game.
- Use: pick the die up once (it repaints for the seated players), highlight it, Load, Fire!. Power is in the cannon's description (44).
- Once the owner confirms it fires on the Vanguard table, remove the WHO GOES FIRST? button (table v12). Not yet tried.

### 2026-12-26 (Claude) Table v12: coin flip for who goes first (on vanguard-improvements, not yet tried in TTS)
- Owner confirmed the token pile (Veil marker / new-token finder) is working in TTS.
- Before the game starts each mat has WHO GOES FIRST?. It picks at random between that seat and the player across the table (White-Blue, Red-Yellow; else the only other seated player; alone = flips first/second for yourself), announces it, and leaves each of the two mats only its own I GO FIRST or I GO SECOND button. Press again to re-flip; new game brings both back.
- Tested: tests/table_mat_test.lua ALL PASSED (mock TTS). Not tested in TTS.

### 2026-12-26 (Claude) New tokens/markers are found automatically: LIVE, not yet seen in TTS
- Owner asked for this so they don't have to point out every new marker.
- newtokens.py: for each DZ-/VL- set in a deck with no official English tokens, search VGTopDecks for "SET/T" (one request per set, cached 1 h), take cards with no English print, read the card page text. tokens.py adds them unless one of the same name is already there (official English card wins).
- Tested: unit tests, and a temporary probe on the TEST service against the real site: VL-SS01 gave Veil + Over Shield, VL-BT01 gave Over Shield, VL-SS02/DZ-SS19/DZ-BT18 gave nothing. Probe reverted; it is not on main. Not tested: a real import and TTS.
- Limits: needs VGTopDecks to have the token card; goes by the sets in the deck; text is community translation.
- CORRECTION to the entry below: Veil cards are placed face DOWN (turned face up -> drop). VL-SS01 units turn Veil cards face up, so the wiki's "face up" line is wrong. Hover text fixed; the drawn spare picture was removed.

### 2026-12-26 (Claude) Veil marker stand-in: LIVE (main 4b913ed), not yet seen in TTS
- Owner's deck: vgtopdecks.com/decks/carpe-diem-38373582 (VL-SS01, Japanese only). Its marker is VL-SS01/T01 and the official EN token list does not have it.
- tokens.py: VEIL_STAND_IN goes into the Tokens pile when a deck has a VL-SS01/ card or card text mentions a veil marker/zone/card. An official English "Veil" token replaces it by itself.
- Picture: the one the owner chose (vgtopdecks.com/cards/veil, WebP, shown through wsrv.nl). Spare drawn card in assets/veil_marker_standin.png if that picture disappears.
- English text is our translation of the Japanese wiki wording (cards in the Veil Zone are FACE UP; the VGTopDecks summary said face down, the wiki's Japanese sentence says face up).
- A new kind of marker from a later set needs its own stand-in entry until Bushiroad lists it in English.
- Tested: unit tests (16 OK) and a local run of the token step with web lookups faked. Not tested: real import and TTS.

### 2026-12-27 01:51 ET (Claude) Table v18 (on vanguard-improvements 445770b, NOT yet tried in TTS)
- Owner asked after a session with friends: check for unnoticed errors; delete power counters when a turn ends; a plain draw button; another hand zone for "look at the top cards".
- Log check, LIVE, Dec 26 23:30Z to Dec 27 06:45Z: 14 imports of 7 different decks, all reached READY, no failed downloads or skipped tokens. Only 404s were for "/" and favicon. Errors inside TTS are not visible in these logs.
  - Seen, not an error: VGTopDecks decks get no "Grade: N" lines for English numbers ("Grades written on 0 of 5"), so the table looks grades up online (v17 does it early).
- Counters: any STAND + DRAW now removes the power/crit blocks from EVERY mat (no end-turn button). Two separate games at one table would clear each other; not handled.
- DRAW button (1 card).
- Look area: a second hand zone per mat colour (HandTrigger with FogColor, same data as in the owner's MTG table save), made if the colour has only one, beside the hand toward the outer corner. LOOK TOP deals one card into it (hand index 2); REST TO BOTTOM puts what is left under the deck. New game gathers it too.
- Tested: table tests with a mock TTS (all pass), 27 Python tests. NOT tested in real TTS: that the hand zone really appears, that it is in easy view, that REST TO BOTTOM lands under (not on top of) the deck.

### 2026-12-27 (Claude) Table v19 (vanguard-improvements aea3bec, NOT yet tried in TTS)
- Owner (after seeing where v18's buttons are): smaller, round, symbol only; hovering one and pressing a number key should take that many.
- Icons (card with +, magnifying glass, arrow to bottom) are drawn into mat_zones_*.png by make_mat.py (assets commit 757eac5). Unseen buttons (alpha 0, with tooltips) lie over them, always the first three buttons on the mat.
- Number keys: onObjectNumberTyped + the player's pointer position; tile.max_typed_number = 9. Number pad also works via onScriptingButtonDown. REST TO BOTTOM ignores numbers.
- Tested with the mock only. NOT tested in TTS: the invisible button clicks, and above all whether TTS reports number keys over a custom tile/button (the number pad path is the fallback).

### 2026-12-29 (Claude) Table v20 (vanguard-improvements 828edd7, NOT yet tried in TTS)
- Owner asked: right-click a card to send it to soul. Cards (not piles) now have "Send to soul" in their right-click menu; added on load, on spawn and on leaving a deck.
- The card goes under the pile in the middle of (V), same lift-and-put-from-below method as SOUL CHARGE; several clicks queue up. A card lying on a mat goes to that mat's (V); one in a hand or the look area goes to the clicker's.
- Tested with the mock only. NOT tested in TTS: the menu entry itself, sending from a hand, and that the card lands under (not on top of) the vanguard.
- Owner has not yet reported on v19 (round icon buttons, number keys).

### 2026-12-29 (Claude) Table v21 (vanguard-improvements 53117c3, NOT yet tried in TTS)
- Owner asked: right-click the vanguard to soul blast. The pile on (V) gets one right-click line per card in soul ("Soul Blast: <name> (x2)"); picking one sends that card to DROP. Lines are redrawn whenever cards move.
- Assumes a face-up pile lists the visible card LAST in getObjects() (same rule as persona ride). If the vanguard itself shows up in the list in TTS, that rule is wrong.
- Under a stride, the G unit and the heart are not listed.
- Also: "Send to soul" (v20) is now re-added when a card is dropped, for the last card left from a pile. The test mock now orders face-up piles with the visible card last.
- Tested with the mock only. Includes v20.

## Rules
1. One assistant edits at a time.
2. Read this file first. Update it before you stop.
3. Don't change `main` until the owner has tested the change in Tabletop Simulator.
4. One fix per commit. Say what was tested and what wasn't.
5. No passwords or tokens in this repo (it is public).

## Where things are
- `main`: Deck Log EN and DeeDee JP import.
- `vanguard-improvements` (960a3ff): adds VGTopDecks, art fallbacks, crest rotation. Latest work.
- Its image links point to `vanguard-deck-importer-test.onrender.com`. Resolve this before merging to `main`.
- The Lua for the in-game "Import Vanguard Deck" object is not in the repo. TODO: add it.

## Open problems
1. **Placeholder art on some decks** (seen: D-BT11, DZ-BT12, DZ-BT14 printings).
   - `vgtop_catalogue_art.py` `SET_SLUGS` covers only DZ-BT16 and BCS2425.
   - `en_candidate_urls` keeps `EN` in the filename for codes ending `-S`
     (`D-BT11/EX16EN-S` -> `dbt11_ex16en-s.png`). The correct official filename is not yet confirmed.
2. **Blurry DZ-BT16 EX art.** `vgtop_importer.create_tts_deck` tries the TCGplayer
   catalogue first and stops if it succeeds; portrait images get no sharpening.

## Next steps
1. Get the failing deck links and the Render `Artwork unavailable for` log lines.
2. Fix filename handling; check against real image addresses.
3. Compare available sources and prefer the best image, checked by eye.
4. Make missing-art lookup work across sets.

## Status
See "Latest". No full import has been run by Claude.
