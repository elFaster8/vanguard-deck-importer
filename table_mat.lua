-- Vanguard table for up to 4 players. GLOBAL script.
-- Paste into "global.lua" (not into a block), then press Save & Play.
-- It builds four playmats and puts each player's hand in front of their mat.
-- Everything runs from this one script: no object gets a script of its own.
--
-- The buttons only do the chores. Players still make every play, and resolve triggers themselves.
local VERSION = 21 -- shown when the table loads, so it is clear which script is in the game
local ASSETS = "https://raw.githubusercontent.com/elFaster8/vanguard-deck-importer/757eac5c89c7137ccfc2375df7f3744bbd57618e/assets/"
local BACKGROUND = ASSETS .. "mat_background.png"
-- the deck importer's own server, which also makes playmats out of pictures the image relay refuses
local HOST = "https://vanguard-deck-importer.onrender.com"
local MAT_WIDTH = 26 -- table units; a card is about 2.2 wide
local DEPTH = MAT_WIDTH * 1400 / 2400
local GAP = 1

-- far side of the table is z = 1, near side z = -1 (same places as the Magic table)
local SEATS = {
    {color = "White",  x = -1, z = 1},
    {color = "Red",    x = 1,  z = 1},
    {color = "Blue",   x = -1, z = -1},
    {color = "Yellow", x = 1,  z = -1},
}

---------------------------------------------------------------------------------------------------
-- The board. Left, top, right, bottom in the 2400x1400 board picture (same numbers as make_mat.py).
---------------------------------------------------------------------------------------------------
local ZONES = {
    deck = {1833, 408, 2057, 722}, ride = {2113, 408, 2337, 722}, g = {40, 768, 264, 1082},
    vanguard = {955, 403, 1445, 727}, front_left = {698, 408, 922, 722}, front_right = {1478, 408, 1702, 722},
    back_left = {698, 768, 922, 1082}, back_center = {1088, 768, 1312, 1082}, back_right = {1478, 768, 1702, 1082},
    damage = {312, 408, 626, 1082}, trigger = {2046, 98, 2360, 322}, crest = {40, 98, 354, 322},
    tokens = {1498, 58, 1696, 372}, energy = {40, 408, 264, 722},
    drop = {1833, 768, 2057, 1082}, bind = {2113, 768, 2337, 1082}, removed = {1696, 98, 2010, 322},
    guard = {903, 83, 1498, 348}, -- the oval
}
-- the six numbered damage rows: across, first row, and the step between rows
local DAMAGE_X, DAMAGE_Y, DAMAGE_STEP = 469, 530, 98

-- Power and critical markers, dropped onto the vanguard by the buttons at the bottom left.
local MARKER_ART = "https://raw.githubusercontent.com/elFaster8/vanguard-deck-importer/f60d610c748a8d312a4477140a60ca6050bc55c5/assets/"
local MARKER_WIDTH = 1.3
local MARKERS = {
    {click = "onPower1", name = "+1000 power", art = "marker_1000.png", label = "+1000", px = 930,
     color = {0.35, 0.39, 0.48}},
    {click = "onPower2", name = "+2000 power", art = "marker_2000.png", label = "+2000", px = 1038,
     color = {0.72, 0.42, 0.09}},
    {click = "onPower5", name = "+5000 power", art = "marker_5000.png", label = "+5000", px = 1146,
     color = {0.16, 0.38, 0.75}},
    {click = "onPower10", name = "+10000 power", art = "marker_10000.png", label = "+10000", px = 1254,
     color = {0.18, 0.55, 0.34}},
    {click = "onCrit", name = "+1 critical", art = "marker_crit.png", label = "CRIT +1", px = 1362,
     color = {0.66, 0.22, 0.22}},
    {click = "onPower100m", name = "+100M power", art = "marker_100m.png", label = "+100M", px = 1470,
     color = {0.44, 0.20, 0.66}},
}
-- The round icons drawn on the board (same numbers as make_mat.py): a button nobody sees lies on each.
local ICON_X, ICON_Y, ICON_SIZE = {draw = 105, look = 205, bottom = 305}, 1305, 84
local CIRCLES = {"vanguard", "front_left", "front_right", "back_left", "back_center", "back_right"}

local GREEN, BLUE, RED, DARK = {0.18, 0.55, 0.34}, {0.16, 0.38, 0.75}, {0.66, 0.22, 0.22}, {0.10, 0.14, 0.24}
local OK, WARN, BAD = {0.48, 1, 0.64}, {1, 0.81, 0.35}, {1, 0.42, 0.34}

local function note(color, text, bad)
    broadcastToColor(text, color, bad and WARN or OK)
end

local function isCards(obj)
    return obj.type == "Card" or obj.type == "Deck"
end

local function quantity(obj)
    return obj.type == "Deck" and obj.getQuantity() or 1
end

local function endsWith(text, ending)
    return string.sub(text or "", -#ending) == ending
end

local function encode(text)
    return (string.gsub(text, "([^%w%-_%.~])", function(c)
        return string.format("%%%02X", string.byte(c))
    end))
end

local function isGenerator(name)
    return string.find(name or "", "Energy Generator", 1, true) ~= nil
        or string.find(name or "", "エネルギージェネレーター", 1, true) ~= nil
end

-- A card's grade, from the official card list (every card's description has its number).
-- Calls done(nil) when it can't be told.
local gradeCache = {}
local SAME_NUMBER = {BT = true, LBT = true, TB = true, TBP = true} -- sets numbered alike in Japanese
local function gradeOf(description, done)
    local number = string.match(description or "", "Card number: ([^\n]+)")
    if not number then done(nil) return end
    -- the importer writes the grade under the number (the official list lacks Japanese-only cards)
    local written = string.match(description, "Card number: [^\n]+\nGrade: (%d)")
    if written then done(tonumber(written)) return end
    if gradeCache[number] then done(gradeCache[number]) return end
    local tries = {number}
    local set = string.match(number, "^[DZV]+%-(%a+)%d+/")
    -- only plain numbers are shared: a lettered one (DZ-BT11/EX21) can be another card in English
    if set and SAME_NUMBER[set] and string.match(number, "/%d+$") then tries[2] = number .. "EN" end
    local function ask(i)
        if not tries[i] then done(nil) return end
        WebRequest.get("https://en.cf-vanguard.com/manage/en-api/card?cardno=" .. encode(tries[i]), function(request)
            local ok, data = pcall(JSON.decode, request.text or "")
            local found = ok and type(data) == "table" and type(data.card) == "table" and data.card
            -- never trust an answer about a different card
            if found and found.card_number
                and string.upper(tostring(found.card_number)) ~= string.upper(tries[i]) then found = nil end
            local grade = found and tonumber(string.match(tostring(found.grade or ""), "%d+"))
            if grade then
                gradeCache[number] = grade
                done(grade)
            else
                ask(i + 1)
            end
        end)
    end
    ask(1)
end

-- Power and crit blocks only last for one turn. A STAND + DRAW means the last turn is over,
-- so it takes them off every mat (the "clear" button still only does your own).
local function clearAllMarkers()
    for _, obj in ipairs(getAllObjects()) do
        if not isCards(obj) then
            for _, kind in ipairs(MARKERS) do
                if obj.getName() == kind.name then
                    obj.destruct()
                    break
                end
            end
        end
    end
end

---------------------------------------------------------------------------------------------------
-- One player's mat. "tile" is the flat picture on the table.
---------------------------------------------------------------------------------------------------
local function newMat(seat, tile, data)
    local striding = type(data.stride) == "table" and data.stride or nil -- the G units' names while striding
    local shownSoul, counting = 0, false
    local persona = data.persona == true   -- the vanguard is grade 3+: RIDE becomes PERSONA RIDE
    local noGrade = {}                     -- cards the list doesn't know, so it isn't asked again and again
    local picture = type(data.picture) == "string" and data.picture or "" -- the player's link
    local typed = picture
    local choosing = data.choosing == true  -- show the link box
    local sized = data.sized == true        -- only set the size once, so the player can resize it

    local stage = data.stage or "setup"     -- setup, redraw, standup, play
    local energy, turn = tonumber(data.energy) or 0, tonumber(data.turn) or 0
    local second = data.second == true      -- this player went second
    local generator = data.generator ~= false -- the ride deck has an Energy Generator
    local pending = data.pending            -- the card just checked: {guid =, kind = "drive" or "damage"}
    local starter = data.starter            -- guid of the first vanguard

    local ready = false     -- true a few seconds after the mat is set up
    local busy = {}         -- stops a double click from doing a job twice, button by button
    local arriving = 0      -- above 0 for a while after a main deck lands on this mat
    local askReset = false
    local controlY, W, D    -- where the controls go, and the mat's own measurements
    local refresh           -- draws the buttons; written further down
    local learnGrades       -- looks up grades before RIDE needs them; written further down
    local addSnapPoints     -- likewise

    local function setUpMat()
        local size, scale = tile.getBoundsNormalized().size, tile.getScale()
        -- the tile's own measurements, the same at any scale
        local w, d = size.x / scale.x, size.z / scale.z
        if not sized then
            tile.setScale({MAT_WIDTH / w, 1, MAT_WIDTH / w})
            sized = true
        end
        tile.setDecals({})
        pcall(function() tile.max_typed_number = 9 end) -- one key is the whole number, so it acts at once
        Wait.frames(function()
            local box, at = tile.getBounds(), tile.getPosition()
            local top = tile.positionToLocal({at.x, box.center.y + box.size.y / 2, at.z}).y
            tile.setDecals({{
                name = "Vanguard zones", url = ASSETS .. "mat_zones_" .. string.lower(seat) .. ".png",
                position = {0, top + 0.01, 0}, rotation = {90, 180, 0},
                scale = {w, d, 1},
            }})
            controlY, W, D = top + 0.05, w, d
            addSnapPoints(top)
            refresh()
        end, 2)
    end

    -- A point of the board picture as a place on the table.
    local function spot(px, py, lift)
        local at = tile.positionToWorld({-(px / 2400 - 0.5) * W, 0, (py / 1400 - 0.5) * D})
        return {at.x, tile.getPosition().y + (lift or 1), at.z}
    end

    local function zoneSpot(name, lift)
        local z = ZONES[name]
        return spot((z[1] + z[3]) / 2, (z[2] + z[4]) / 2, lift)
    end

    -- A card you let go of near a zone settles into it. They belong to the mat, so they turn with it.
    function addSnapPoints(top)
        local points = {}
        local function add(px, py, turned)
            local at = tile.positionToLocal(spot(px, py, 0.1))
            local point = {position = {x = at.x, y = top, z = at.z}}
            if turned then
                point.rotation, point.rotation_snap = {x = 0, y = turned, z = 0}, true
            end
            points[#points + 1] = point
        end
        local function middle(name, turned)
            local z = ZONES[name]
            add((z[1] + z[3]) / 2, (z[2] + z[4]) / 2, turned)
        end
        -- position only: a rested unit stays rested, and face-down piles stay face down
        for _, name in ipairs(CIRCLES) do middle(name) end
        for _, name in ipairs({"deck", "ride", "g", "crest", "trigger", "tokens"}) do middle(name) end
        -- two units side by side on (V), for Legion (closeLegion then makes them touch)
        add(1085, 565)
        add(1315, 565)
        -- face-up piles also straighten the card
        for _, name in ipairs({"drop", "bind"}) do middle(name, 0) end
        middle("energy", 180) -- the Energy Generator is printed sideways
        middle("removed", 270) -- removed cards lie sideways, to fill their wide box
        -- room for two set orders side by side (none on the guard circle, so guards never merge)
        add(508, 215)
        add(742, 215)
        for row = 0, 5 do add(DAMAGE_X, DAMAGE_Y + row * DAMAGE_STEP, 270) end
        tile.setSnapPoints(points)
    end

    -- Where an object sits, in board picture pixels.
    local function pixel(obj)
        local at = tile.positionToLocal(obj.getPosition())
        return (0.5 - at.x / W) * 2400, (at.z / D + 0.5) * 1400
    end

    local function inZone(obj, name, slack)
        local px, py = pixel(obj)
        local z, e = ZONES[name], slack or 40
        return px >= z[1] - e and px <= z[3] + e and py >= z[2] - e and py <= z[4] + e
    end

    -- "On my mat" also covers the strip just behind it, where the importer drops new piles.
    local function onMyMat(obj)
        local px, py = pixel(obj)
        return px >= -40 and px <= 2440 and py >= -20 and py <= 1700
    end

    local function cardsIn(name, except, slack)
        local found = {}
        for _, obj in ipairs(getAllObjects()) do
            if isCards(obj) and obj ~= except and inZone(obj, name, slack) then found[#found + 1] = obj end
        end
        return found
    end

    local function theDeck()
        local best
        for _, obj in ipairs(cardsIn("deck")) do
            if not best or quantity(obj) > quantity(best) then best = obj end
        end
        return best
    end

    -- The importer names its piles "<deck> - Main deck", "<deck> - Ride deck" and "<deck> - G deck".
    local function pile(label, zone)
        for _, obj in ipairs(getAllObjects()) do
            if obj.type == "Deck" and endsWith(obj.getName(), " - " .. label) and onMyMat(obj) then return obj end
        end
        local here = cardsIn(zone)[1]
        return here
    end

    -- Sideways cards have their top to the left, so the text box is on the player's right.
    -- "wide" is for cards printed sideways (Energy Generator, crests): their picture sits turned
    -- inside an upright card, so the card itself takes half a turn to match.
    local function facing(sideways, faceDown, wide)
        local turn = (sideways and 270 or 0) + (wide and 180 or 0)
        return {0, (tile.getRotation().y + turn) % 360, faceDown and 180 or 0}
    end

    local function isWide(obj)
        local ok, data = pcall(function() return obj.getData() end)
        if not ok or type(data) ~= "table" then return false end
        local card = data.ContainedObjects and data.ContainedObjects[1] or data
        return card.SidewaysCard == true
    end

    local function move(obj, position, rotation)
        obj.setRotationSmooth(rotation)
        obj.setPositionSmooth(position)
    end

    local function draw(number, color)
        local deck = theDeck()
        if not deck then
            note(color, "There is no deck on your DECK zone.", true)
            return false
        end
        deck.deal(number, seat)
        return true
    end

    ---------------------------------------------------------------------------------------------------
    -- The look area: a second, smaller hand area beside the hand, toward the outer corner of the
    -- table. It is for "look at the top cards of your deck" effects: only its owner sees the cards.
    ---------------------------------------------------------------------------------------------------
    local makingLook = false

    local function hasLookZone()
        local ok, count = pcall(function() return Player[seat].getHandCount() end)
        return ok and type(count) == "number" and count >= 2
    end

    local function lookCards()
        if not hasLookZone() then return {} end
        local ok, list = pcall(function() return Player[seat].getHandObjects(2) end)
        return ok and list or {}
    end

    -- The game saves hand areas with the table, so this is only needed the first time.
    local function makeLookZone()
        if makingLook or hasLookZone() then return end
        local place
        for _, one in ipairs(SEATS) do if one.color == seat then place = one end end
        -- beside the hand: half a mat out, half the hand, a gap, half of this area
        local x = place.x * ((MAT_WIDTH + GAP) / 2 + MAT_WIDTH * 0.55 / 2 + 1 + 5)
        local z = place.z * (DEPTH + GAP / 2 + 2.8)
        makingLook = true
        Wait.time(function() makingLook = false end, 2)
        spawnObjectData({
            data = {
                Name = "HandTrigger", FogColor = seat, Locked = true,
                ColorDiffuse = {r = 1, g = 1, b = 1, a = 0},
                Transform = {posX = x, posY = tile.getPosition().y + 3, posZ = z,
                             rotX = 0, rotY = place.z > 0 and 180 or 0, rotZ = 0,
                             scaleX = 10, scaleY = 5, scaleZ = 4},
            },
            callback_function = function(zone) pcall(function() zone.setValue(seat) end) end,
        })
    end

    ---------------------------------------------------------------------------------------------------
    -- Guards leave together: drag one from the guard circle to DROP and the rest follow.
    ---------------------------------------------------------------------------------------------------
    local fromGuard = {} -- guids of cards picked up off the guard circle

    -- Cards that are removed from the game, not dropped, when they leave (GC). Goes by their text.
    local function leavesTheGame(text)
        local lower = string.lower(text or "")
        return string.find(lower, "removed from the game by the rules", 1, true) ~= nil -- new sentinel rule
            or string.find(lower, "%[cont%]%s*:%s*sentinel") ~= nil
            or string.find(lower, "new over trigger rule", 1, true) ~= nil
            or string.find(lower, "token)\ncard number:", 1, true) ~= nil
            or string.find(lower, "ticket)\ncard number:", 1, true) ~= nil
    end

    -- Sends one guard (or a little pile of them) on its way. True if something was removed.
    local function retireGuard(obj, lift)
        local out, drop = zoneSpot("removed", lift), zoneSpot("drop", lift)
        if obj.type ~= "Deck" then
            local gone = leavesTheGame(obj.getDescription())
            move(obj, gone and out or drop, facing(gone, false, gone and isWide(obj)))
            return gone
        end
        local special = {}
        for _, card in ipairs(obj.getObjects()) do
            if leavesTheGame(card.description) then special[#special + 1] = card.guid end
        end
        if #special == quantity(obj) then
            move(obj, out, facing(true, false))
            return true
        end
        for _, guid in ipairs(special) do
            obj.takeObject({guid = guid, position = out, rotation = facing(true, false), smooth = true})
        end
        move(obj.remainder or obj, drop, facing(false, false)) -- a pile of one turns into a card
        return #special > 0
    end

    local function guardsPickedUp(obj)
        if W and isCards(obj) then fromGuard[obj.getGUID()] = inZone(obj, "guard", 60) or nil end
    end

    local function guardsDropped(obj, color)
        if not W or not isCards(obj) then return end
        local guid = obj.getGUID()
        if not fromGuard[guid] then return end
        fromGuard[guid] = nil
        if not inZone(obj, "drop", 60) then return end
        local others = cardsIn("guard", obj, 60)
        local removed = retireGuard(obj, 1.5)
        for i, other in ipairs(others) do
            -- one still in a hand is being dragged along, and is dealt with when it lands
            if not other.held_by_color and retireGuard(other, 1.5 + i * 0.4) then removed = true end
        end
        if removed then note(color, "Sentinels, over triggers, tokens and tickets go to REMOVED.") end
    end

    ---------------------------------------------------------------------------------------------------
    -- Rematch: every card goes back to the pile it came from. The importer notes that pile on each card.
    ---------------------------------------------------------------------------------------------------
    local function homeOf(data)
        return string.match(data.GMNotes or "", "^vg%-pile:(.+)$")
    end

    -- where a pile lives, and whether it lies face down
    local function placeFor(home)
        if endsWith(home, " - Main deck") then return "deck", true end
        if endsWith(home, " - Ride deck") then return "ride", true end
        if endsWith(home, " - G deck") or endsWith(home, " - G zone") then return "g", true end
        if endsWith(home, " - Crest") then return "crest", false end
        return "tokens", false
    end

    -- One pile (or a single card) made from card data. Pictures are renumbered so no two can clash.
    local function pileData(home, cards)
        local custom, ids, numbers, count = {}, {}, {}, 0
        for _, card in ipairs(cards) do
            local old = math.floor((card.CardID or 0) / 100)
            local art = card.CustomDeck and (card.CustomDeck[tostring(old)] or card.CustomDeck[old])
            if not art then return nil end
            local key = tostring(art.FaceURL) .. "|" .. tostring(art.BackURL)
            if not numbers[key] then
                count = count + 1
                numbers[key] = count
                custom[tostring(count)] = art
            end
            local n = numbers[key]
            card.CardID = n * 100 + (card.CardID or 0) % 100
            card.CustomDeck = {[tostring(n)] = art}
            ids[#ids + 1] = card.CardID
        end
        if #cards == 1 then return cards[1] end
        return {Name = "DeckCustom", Nickname = home, Description = "[VG_TOP_CARD]", Transform = cards[1].Transform,
                DeckIDs = ids, CustomDeck = custom, ContainedObjects = cards, SidewaysCard = false}
    end

    -- Returns how many cards went back, and whether some couldn't (imported before cards were noted).
    local function gatherCards()
        local seen, found = {}, {}
        local function consider(obj)
            if obj and isCards(obj) and not seen[obj.getGUID()] then
                seen[obj.getGUID()] = true
                found[#found + 1] = obj
            end
        end
        for _, obj in ipairs(getAllObjects()) do
            if isCards(obj) and onMyMat(obj) then consider(obj) end
        end
        local ok, hand = pcall(function() return Player[seat].getHandObjects() end)
        if ok and hand then for _, obj in ipairs(hand) do consider(obj) end end
        for _, obj in ipairs(lookCards()) do consider(obj) end

        local homes, order, used, unnoted = {}, {}, {}, false
        for _, obj in ipairs(found) do
            local data = obj.getData()
            local cards = obj.type == "Deck" and (data.ContainedObjects or {}) or {data}
            local all = #cards > 0
            for _, card in ipairs(cards) do
                if not homeOf(card) then all = false end
            end
            -- a pile holding any card that isn't noted is left as it is, so nothing can get lost
            if all then
                used[#used + 1] = obj
                for _, card in ipairs(cards) do
                    card.CustomDeck = card.CustomDeck or data.CustomDeck
                    local home = homeOf(card)
                    if not homes[home] then
                        homes[home] = {cards = {}, names = {}}
                        order[#order + 1] = home
                    end
                    local pile = homes[home]
                    -- the tokens stack holds one of each, however many copies were made
                    if home ~= "Tokens" or not pile.names[card.Nickname or ""] then
                        pile.cards[#pile.cards + 1] = card
                        pile.names[card.Nickname or ""] = true
                    end
                end
            else
                unnoted = true
            end
        end

        -- build every pile before touching a card
        local piles, total = {}, 0
        for _, home in ipairs(order) do
            local data = pileData(home, homes[home].cards)
            if not data then return 0, true end
            piles[#piles + 1] = {home = home, data = data}
            total = total + #homes[home].cards
        end
        for _, obj in ipairs(used) do obj.destruct() end
        for _, pile in ipairs(piles) do
            local zone, faceDown = placeFor(pile.home)
            spawnObjectData({data = pile.data, position = zoneSpot(zone, 1),
                             rotation = facing(false, faceDown, not faceDown and pile.data.SidewaysCard == true)})
        end
        return total, unnoted
    end

    ---------------------------------------------------------------------------------------------------
    -- New piles from the importer go to their own places.
    ---------------------------------------------------------------------------------------------------
    local function tidy(obj)
        if obj == nil or not W or not isCards(obj) or not onMyMat(obj) then return end
        local name, text = obj.getName() or "", obj.getDescription() or ""
        local zone, faceDown = nil, true
        if obj.type == "Deck" and endsWith(name, " - Main deck") then
            zone = "deck"
            arriving = arriving + 1
            Wait.time(function() arriving = arriving - 1 end, 45)
        elseif obj.type == "Deck" and endsWith(name, " - Ride deck") then
            zone = "ride"
        elseif endsWith(name, " - G deck") or endsWith(name, " - G zone") then
            zone = "g"
        elseif endsWith(name, " - Crest") then
            zone, faceDown = "crest", false
        elseif name == "Tokens" or string.find(text, "ticket)\nCard number", 1, true)
            or string.find(text, "token)\nCard number", 1, true)
            or string.find(text, "marker)\nCard number", 1, true) then
            zone, faceDown = "tokens", false
        end
        -- Single cards only move while an import is arriving, so copied tokens stay where you paste them.
        if obj.type == "Card" and arriving == 0 then return end
        if not zone or inZone(obj, zone) or (zone ~= "crest" and #cardsIn(zone, obj) > 0) then return end
        move(obj, zoneSpot(zone, 1), facing(false, faceDown, not faceDown and isWide(obj)))
    end

    ---------------------------------------------------------------------------------------------------
    -- Who may press, and one job at a time.
    ---------------------------------------------------------------------------------------------------
    local function mine(color)
        if color == seat or not Player[seat].seated then return true end
        note(color, "That is " .. seat .. "'s mat.", true)
        return false
    end

    -- A button pauses only itself (and the ones named like it), so the others work right away.
    -- Setting up a hand has no name: that pauses all of them until the cards are dealt.
    local function start(color, seconds, job)
        job = job or "all"
        if busy.all or busy[job] or not mine(color) then return false end
        busy[job] = true
        Wait.time(function() busy[job] = false end, seconds or 1.2)
        return true
    end

    ---------------------------------------------------------------------------------------------------
    -- Game start
    ---------------------------------------------------------------------------------------------------
    local function takeStarter(ride, guid)
        ride.takeObject({
            guid = guid, position = zoneSpot("vanguard", 1.5), rotation = facing(false, true), smooth = true,
            callback_function = function(card) starter = card.getGUID() end,
        })
    end

    -- The first vanguard is the grade 0 of the ride deck.
    local function placeStarter(ride, color)
        local cards = ride.getObjects()
        generator = false
        local matches = {}
        for _, card in ipairs(cards) do
            local name = card.nickname or card.name or ""
            if isGenerator(name) then
                generator = true
            else
                -- almost every first vanguard says "when rode upon, if you went second..."
                local text = string.lower(card.description or "")
                if (string.find(text, "rode upon", 1, true) or string.find(text, "ridden", 1, true))
                    and (string.find(text, "went second", 1, true) or string.find(text, "going second", 1, true)
                         or string.find(text, "second player", 1, true)) then
                    matches[#matches + 1] = card
                end
            end
        end
        -- some deck sites list the Energy Generator as a crest, so it is not in the ride deck
        for _, obj in ipairs(getAllObjects()) do
            if isCards(obj) and onMyMat(obj) and isGenerator(obj.getName()) then generator = true end
        end
        if #cardsIn("vanguard") > 0 then return end
        if #matches == 1 then takeStarter(ride, matches[1].guid) return end

        -- otherwise ask the official card list for each card's grade
        note(color, "Looking up your grade 0 (allow it if the game asks). You can also drag it to (V) yourself.")
        local function ask(i)
            local card = cards[i]
            if not card then
                note(color, "I couldn't tell which card is your grade 0. Drag it from your ride deck to (V).", true)
                return
            end
            gradeOf(card.description, function(grade)
                if grade == 0 then takeStarter(ride, card.guid) else ask(i + 1) end
            end)
        end
        ask(1)
    end

    local function newGame(color, goingSecond)
        if not start(color, 4) then return end
        local main = pile("Main deck", "deck")
        if not main then
            note(color, "Import your deck first, or put your deck on your DECK zone.", true)
            return
        end
        local ride, g = pile("Ride deck", "ride"), pile("G deck", "g")
        second, energy, turn, pending, starter, stage = goingSecond, 0, 0, nil, nil, "redraw"
        striding, persona = nil, false
        if g then move(g, zoneSpot("g", 1), facing(false, true)) end
        move(main, zoneSpot("deck", 1), facing(false, true))
        if ride then
            move(ride, zoneSpot("ride", 1), facing(false, true))
            Wait.time(function()
                if ride ~= nil and ride.type == "Deck" then placeStarter(ride, color) end
            end, 1)
        else
            note(color, "I don't see a ride deck. Put your first vanguard on (V) yourself.", true)
        end
        Wait.time(function() main.shuffle() end, 1)
        Wait.time(function() main.deal(5, seat) end, 2)
        Wait.time(function() learnGrades() end, 3)
        note(color, "Your hand is coming. To redraw, drag the cards you don't want onto your TRIGGER ZONE, "
             .. "then press REDRAW. Otherwise press KEEP HAND.")
        refresh()
    end

    local function onGoFirst(obj, color) newGame(color, false) end
    local function onGoSecond(obj, color) newGame(color, true) end

    local function onRedraw(obj, color)
        if not start(color, 3) then return end
        local aside, number = cardsIn("trigger"), 0
        for _, card in ipairs(aside) do number = number + quantity(card) end
        if number == 0 then
            note(color, "First drag the cards you don't want onto your TRIGGER ZONE.", true)
            return
        end
        local deck = theDeck()
        if not deck then note(color, "There is no deck on your DECK zone.", true) return end
        deck.deal(number, seat) -- draw first, so the same cards can't come straight back
        Wait.time(function()
            for _, card in ipairs(aside) do
                if card ~= nil then deck.putObject(card) end
            end
        end, 1)
        Wait.time(function() deck.shuffle() end, 2)
        stage = "standup"
        note(color, "Redrew " .. number .. ". When everyone is ready, press STAND UP!")
        refresh()
    end

    local function onKeep(obj, color)
        if not mine(color) then return end
        stage = "standup"
        note(color, "When everyone is ready, press STAND UP!")
        refresh()
    end

    ---------------------------------------------------------------------------------------------------
    -- Power and critical markers
    ---------------------------------------------------------------------------------------------------
    local function isMarker(obj)
        for _, kind in ipairs(MARKERS) do
            if obj.getName() == kind.name then return true end
        end
        return false
    end

    -- The first place on the vanguard that no block is lying on: down the middle of the card,
    -- then a column to its right, then one to its left.
    local function freeMarkerSpot(column)
        local blocks = {}
        for _, obj in ipairs(getAllObjects()) do
            if not isCards(obj) and isMarker(obj) then blocks[#blocks + 1] = obj end
        end
        -- on a front rear-guard circle: one column, from the bottom up
        for _, px in ipairs(column and {column} or {1200, 1330, 1070}) do
            for row = 0, 3 do
                local py, free = column and (662 - row * 65) or (467 + row * 65), true
                for _, obj in ipairs(blocks) do
                    local x, y = pixel(obj)
                    -- a block covers about 120 x 60 of the board picture
                    if math.abs(x - px) < 120 and math.abs(y - py) < 60 then free = false break end
                end
                if free then return px, py end
            end
        end
        return column or 1200, column and 662 or 467 -- everywhere is covered: it lands on the first place
    end

    local function dropMarker(color, number, column)
        if not mine(color) then return end
        local kind = MARKERS[number]
        local px, py = freeMarkerSpot(column)
        local at = spot(px, py, 2)
        spawnObjectData({
            data = {
                Name = "Custom_Tile", Nickname = kind.name, Snap = false,
                Transform = {posX = at[1], posY = at[2], posZ = at[3], rotX = 0, rotY = tile.getRotation().y,
                             rotZ = 0, scaleX = 0.6, scaleY = 1, scaleZ = 0.6},
                CustomImage = {
                    ImageURL = MARKER_ART .. kind.art, ImageSecondaryURL = MARKER_ART .. kind.art,
                    ImageScalar = 1.0, WidthScale = 0.0,
                    CustomTile = {Type = 0, Thickness = 0.2, Stackable = false, Stretch = true},
                },
            },
            callback_function = function(marker)
                marker.use_snap_points = false -- it stays where you put it, on top of the card
                Wait.condition(function()
                    if marker == nil then return end
                    local width = marker.getBoundsNormalized().size.x / marker.getScale().x
                    marker.setScale({MARKER_WIDTH / width, 1, MARKER_WIDTH / width})
                end, function() return marker == nil or not marker.loading_custom end)
            end,
        })
    end

    local function clearMarkers()
        for _, obj in ipairs(getAllObjects()) do
            if not isCards(obj) and onMyMat(obj) then
                for _, kind in ipairs(MARKERS) do
                    if obj.getName() == kind.name then
                        obj.destruct()
                        break
                    end
                end
            end
        end
    end

    ---------------------------------------------------------------------------------------------------
    -- Persona Ride
    ---------------------------------------------------------------------------------------------------
    local function onPersona(obj, color)
        if not start(color, 1, "ride") then return end
        if not draw(1, color) then return end
        dropMarker(color, 4) -- +10000 on (V) and on both front circles, filled or not
        dropMarker(color, 4, 810)
        dropMarker(color, 4, 1590)
        note(color, "Persona Ride: you drew 1, and your front row has +10000 this turn.")
    end

    ---------------------------------------------------------------------------------------------------
    -- Stride
    ---------------------------------------------------------------------------------------------------
    local function cardKey(name, text)
        return (name or "") .. "|" .. (string.match(text or "", "Card number:%s*([^\n]+)") or "")
    end

    local function entryKey(entry)
        return cardKey(entry.nickname or entry.name, entry.description)
    end

    local function gPile()
        local best
        for _, obj in ipairs(cardsIn("g")) do
            if not best or quantity(obj) > quantity(best) then best = obj end
        end
        return best
    end

    -- Puts the G unit back on the G zone, face up. The cards under it stay on (V).
    local function endStride(color)
        if not striding then return end
        local back = 0
        for _, obj in ipairs(getAllObjects()) do
            local name = isCards(obj) and obj.getName() or ""
            if isCards(obj) and onMyMat(obj) and not inZone(obj, "g", 0)
                and not endsWith(name, " - G deck") and not endsWith(name, " - G zone") then
                if obj.type == "Card" then
                    if striding[cardKey(name, obj.getDescription())] then
                        back = back + 1
                        move(obj, zoneSpot("g", 1.5), facing(false, false))
                    end
                else
                    for _, entry in ipairs(obj.getObjects()) do
                        if striding[entryKey(entry)] then
                            back = back + 1
                            obj.takeObject({guid = entry.guid, position = zoneSpot("g", 1.5),
                                            rotation = facing(false, false), smooth = true})
                            break
                        end
                    end
                end
            end
        end
        striding = nil
        if back == 0 then
            note(color, "I didn't find your G unit. Drag it back to your G ZONE, face up.", true)
        else
            note(color, "Stride over: your G unit went back to the G ZONE, face up.")
        end
    end

    local function onStride(obj, color)
        if not start(color, 1.5, "stride") then return end
        if striding then
            endStride(color)
            refresh()
            return
        end
        local pile = gPile()
        if not pile then note(color, "There are no G units on your G ZONE.", true) return end
        if #cardsIn("vanguard") == 0 then note(color, "There is no card on your (V) to stride on.", true) return end
        local names = {}
        if pile.type == "Deck" then
            for _, entry in ipairs(pile.getObjects()) do names[entryKey(entry)] = true end
        else
            names[cardKey(pile.getName(), pile.getDescription())] = true
        end
        striding = names
        note(color, "Pay the stride cost (usually: discard cards whose grades add up to 3 or more). "
             .. "Then drag your G unit onto your (V). Press END STRIDE at the end of your turn.")
        if pile.type == "Deck" then
            pcall(function() pile.Container.search(Player[color]) end) -- opens your G zone to pick from
        end
        refresh()
    end

    ---------------------------------------------------------------------------------------------------
    -- Soul: the cards under your vanguard
    ---------------------------------------------------------------------------------------------------
    local function soulCount()
        local soul = 0
        for _, obj in ipairs(cardsIn("vanguard")) do
            soul = soul + quantity(obj) - 1
            -- a G unit's heart is not soul
            if striding and obj.type == "Deck" then
                for _, entry in ipairs(obj.getObjects()) do
                    if striding[entryKey(entry)] then soul = soul - 1 break end
                end
            end
        end
        return math.max(soul, 0)
    end

    -- the description of the card you can see
    local function seenText(obj)
        if obj.type ~= "Deck" then return obj.getDescription() end
        local cards = obj.getObjects()
        local seen = cards[#cards] -- on a face-up pile the card you see is the last one
        return seen and seen.description or ""
    end

    local function setPersona(value)
        if persona == value then return end
        persona = value
        if not choosing then refresh() end
    end

    -- Goes by the card on (V), not the ride deck, so cards returned to the ride deck change nothing.
    -- Any unit of grade 3 or more counts, so a Legion mate beside the leader doesn't matter.
    local function watchVanguard()
        local texts = {}
        for _, obj in ipairs(cardsIn("vanguard")) do
            if not (obj.type == "Deck" and obj.is_face_down) then texts[#texts + 1] = seenText(obj) end
        end
        local left, best, unsure = #texts, 0, false
        for _, text in ipairs(texts) do
            local function answer(grade)
                left = left - 1
                if grade then best = math.max(best, grade) else unsure, noGrade[text] = true, true end
                if best >= 3 then setPersona(true)
                elseif left == 0 and not unsure then setPersona(false) end
            end
            if noGrade[text] then answer(nil) else gradeOf(text, answer) end
        end
    end

    local soulLines -- puts the "Soul Blast" lines on your vanguard (further down)

    -- redraws the number when cards have moved
    local function soulChanged()
        if counting or stage == "setup" then return end
        counting = true
        Wait.time(function()
            counting = false
            if not choosing and soulCount() ~= shownSoul then refresh() end
            watchVanguard()
            soulLines()
        end, 0.8)
    end

    -- The cards in the middle of (V). A Legion mate or an arms card lies beside them.
    local function middleOfV()
        local all, middle = cardsIn("vanguard"), {}
        local centre = (ZONES.vanguard[1] + ZONES.vanguard[3]) / 2
        for _, card in ipairs(all) do
            local px = pixel(card)
            if math.abs(px - centre) < 80 then middle[#middle + 1] = card end
        end
        return #middle > 0 and middle or all
    end

    -- Two units on (V) with nothing between them are a Legion: slide them together so they touch.
    -- Arms lie beside a card in the middle, so they are never moved.
    local function closeLegion()
        if not W or not ready then return end
        local found = cardsIn("vanguard")
        if #found ~= 2 then return end
        local left, right = found[1], found[2]
        if pixel(left) > pixel(right) then left, right = right, left end
        local centre = (ZONES.vanguard[1] + ZONES.vanguard[3]) / 2
        if pixel(left) > centre - 60 or pixel(right) < centre + 60 then return end
        for _, card in ipairs(found) do
            local turned = (card.getRotation().y - tile.getRotation().y) % 180
            if card.held_by_color or (turned > 45 and turned < 135) then return end
        end
        -- half a card, as wide as this card really is, in board picture pixels
        local half = left.getBoundsNormalized().size.x * 2400 / MAT_WIDTH / 2
        local function slide(card, px)
            local _, py = pixel(card)
            local to = spot(px, py)
            card.setPositionSmooth({to[1], card.getPosition().y, to[3]})
        end
        slide(left, centre - half)
        slide(right, centre + half)
    end

    -- Cards go into the soul one at a time: each is put in from below, under the pile on (V).
    local soulQueue, soulAsker, tucking = {}, nil, false
    local nextToSoul

    -- the pile in the middle of (V) that a card can go under
    local function soulUnit(except)
        local unit
        for _, card in ipairs(middleOfV()) do
            if card ~= except and (not unit or quantity(card) > quantity(unit)) then unit = card end
        end
        return unit
    end

    -- "bring" moves the card to where the pile stood and hands it to "tuck"
    local function tuckUnder(unit, bring)
        tucking = true
        local home, turned = unit.getPosition(), unit.getRotation()
        -- lift the vanguard: a card put in from below goes to the bottom of its pile
        unit.setLock(true)
        unit.setPosition({home.x, home.y + 3, home.z})
        bring(home, turned, function(card)
            Wait.frames(function()
                local stack = unit
                if card ~= nil then stack = unit.putObject(card) or unit end
                Wait.frames(function()
                    tucking = false
                    if stack ~= nil then
                        stack.setPosition({home.x, home.y + 0.1, home.z})
                        stack.setRotation(turned)
                        stack.setLock(false)
                    end
                    soulChanged()
                    nextToSoul()
                end, 5)
            end, 5)
        end)
    end

    function nextToSoul()
        if tucking or #soulQueue == 0 then return end
        local card = table.remove(soulQueue, 1)
        if card == nil then return nextToSoul() end -- it went somewhere else while waiting
        local unit = soulUnit(card)
        if not unit then
            soulQueue = {}
            note(soulAsker, "There is no card on your (V).", true)
            return
        end
        tuckUnder(unit, function(home, turned, tuck)
            card.setPosition(home)
            card.setRotation(turned)
            tuck(card)
        end)
    end

    -- "Send to soul" in a card's right-click menu
    local function toSoul(card, color)
        if not W or not ready or card == nil or not mine(color) then return end
        if card == soulUnit() then note(color, "That is your vanguard.") return end
        for _, waiting in ipairs(soulQueue) do if waiting == card then return end end
        soulAsker = color
        soulQueue[#soulQueue + 1] = card
        nextToSoul()
    end

    -- The soul in a pile on (V). On a face-up pile the card you see is the last one: it is not soul,
    -- and under a G unit the next one is its heart, which is not soul either.
    local function soulEntries(pile)
        local cards, soul, unitSeen = pile.getObjects(), {}, false
        for i = #cards, 1, -1 do
            if not (striding and striding[entryKey(cards[i])]) then
                if unitSeen then table.insert(soul, 1, cards[i]) end
                unitSeen = true
            end
        end
        return soul
    end

    local function soulBlast(pile, key, color)
        if not W or not ready or tucking or pile == nil or not mine(color) then return end
        if pile ~= soulUnit() then note(color, "That pile is not on your (V).", true) return end
        for _, entry in ipairs(soulEntries(pile)) do
            if entryKey(entry) == key then
                pile.takeObject({index = entry.index, position = zoneSpot("drop", 1.5),
                                 rotation = facing(false, false), smooth = true})
                note(color, "Soul blast: " .. tostring(entry.nickname or entry.name) .. " went to your DROP.")
                soulChanged()
                return
            end
        end
        soulChanged() -- it left the soul some other way: draw the lines again
    end

    -- Right-click your vanguard: a "Soul Blast" line for each card in its soul, so you pick which one.
    local lined -- the pile that has the lines now
    function soulLines()
        if not W or not ready or tucking then return end
        local pile = soulUnit()
        if lined and lined ~= pile then pcall(function() lined.clearContextMenu() end) end
        lined = nil
        if not pile or pile.type ~= "Deck" or pile.is_face_down then return end
        lined = pile
        pcall(function() pile.clearContextMenu() end)
        local found, order = {}, {}
        for _, entry in ipairs(soulEntries(pile)) do
            local key = entryKey(entry)
            if not found[key] then
                found[key] = {name = entry.nickname or entry.name or "card", count = 0}
                order[#order + 1] = key
            end
            found[key].count = found[key].count + 1
        end
        for _, key in ipairs(order) do
            local card = found[key]
            local label = "Soul Blast: " .. card.name .. (card.count > 1 and " (x" .. card.count .. ")" or "")
            pcall(function()
                pile.addContextMenuItem(label, function(color) soulBlast(pile, key, color) end)
            end)
        end
    end

    local function onSoulCharge(obj, color)
        if not start(color, 2.5, "soul") or tucking then return end
        local unit = soulUnit()
        if not unit then note(color, "There is no card on your (V).", true) return end
        local deck = theDeck()
        if not deck then note(color, "There is no deck on your DECK zone.", true) return end
        tuckUnder(unit, function(home, turned, tuck)
            if deck.type == "Deck" then
                deck.takeObject({position = home, rotation = turned, smooth = false, callback_function = tuck})
            else
                deck.setPosition(home)
                deck.setRotation(turned)
                tuck(deck)
            end
        end)
    end

    local function onPower1(obj, color) dropMarker(color, 1) end
    local function onPower2(obj, color) dropMarker(color, 2) end
    local function onPower5(obj, color) dropMarker(color, 3) end
    local function onPower10(obj, color) dropMarker(color, 4) end
    local function onCrit(obj, color) dropMarker(color, 5) end
    local function onPower100m(obj, color) dropMarker(color, 6) end
    local function onClearMarkers(obj, color) if mine(color) then clearMarkers() end end

    local function standUpStarter()
        local card = starter and getObjectFromGUID(starter) or nil
        if not card then card = cardsIn("vanguard")[1] end
        if card then card.setRotationSmooth(facing(false, false)) end
    end

    local function onStandUp(obj, color)
        if not mine(color) then return end
        standUpStarter()
        stage = "play"
        refresh()
    end

    ---------------------------------------------------------------------------------------------------
    -- Turns, checks and energy
    ---------------------------------------------------------------------------------------------------
    local function gain(amount)
        energy = math.max(0, math.min(10, energy + amount))
    end

    local heading = {} -- checked cards still on their way to the damage zone
    local function toDamage(card)
        local already = 0
        for _, other in ipairs(cardsIn("damage", card, 60)) do already = already + quantity(other) end
        for guid in pairs(heading) do
            local other = getObjectFromGUID(guid)
            if other and other ~= card and not inZone(other, "damage", 60) then already = already + 1 end
        end
        local id = card.getGUID()
        heading[id] = true
        Wait.time(function() heading[id] = nil end, 1.5)
        local row = math.min(already, 5)
        move(card, spot(DAMAGE_X, DAMAGE_Y + row * DAMAGE_STEP, 1 + already * 0.2), facing(true, false))
        return already + 1
    end

    -- The importer writes the over trigger rule on every over trigger card's text.
    local function isOverTrigger(card)
        return card.type == "Card"
            and string.find(string.lower(card.getDescription() or ""), "new over trigger rule", 1, true) ~= nil
    end

    -- A copy of the Over Shield ticket from this mat's tokens, into the player's hand.
    local function giveOverShield(color)
        local data
        for _, obj in ipairs(getAllObjects()) do
            local px, py = pixel(obj)
            if not data and isCards(obj) and px >= 0 and px <= 2400 and py >= 0 and py <= 1400 then
                if obj.type == "Card" then
                    if obj.getName() == "Over Shield" then data = obj.getData() end
                else
                    for _, card in ipairs(obj.getData().ContainedObjects or {}) do
                        if card.Nickname == "Over Shield" then data = card break end
                    end
                end
            end
        end
        if not data then
            note(color, "I couldn't find your Over Shield ticket. Take one from your tokens.", true)
            return
        end
        spawnObjectData({
            data = data, position = zoneSpot("trigger", 3), rotation = facing(false, false),
            callback_function = function(ticket) ticket.deal(1, seat) end,
        })
    end

    local function announce(color, card, kind)
        if not isOverTrigger(card) then return false end
        if kind == "drive" then
            note(color, "OVER TRIGGER! +100M to one unit, plus your card's drive check effect. "
                 .. "Then press REMOVE + DRAW.")
        else
            note(color, "OVER TRIGGER! +10000 to one unit and turn 1 damage face up. "
                 .. "Then press REMOVE + DRAW: you also get an Over Shield.")
        end
        return true
    end

    -- The checked card goes to the hand (drive) or the damage zone, unless the player moved it.
    -- An over trigger is removed from the game instead.
    local function putAway(color)
        if not pending then return end
        local card, kind = getObjectFromGUID(pending.guid), pending.kind
        pending = nil
        if not card or not (inZone(card, "trigger", 60) or card.isSmoothMoving()) then return end
        if isOverTrigger(card) then
            move(card, zoneSpot("removed", 1.5), facing(true, false))
            draw(1, color)
            if kind == "damage" then giveOverShield(color) end
        elseif kind == "drive" then
            card.deal(1, seat)
        else
            note(color, "Damage: " .. toDamage(card))
        end
    end

    local incoming = false -- a checked card is still coming off the deck
    local function check(color, kind)
        if incoming or not start(color, 0.3, "check") then return end
        putAway(color)
        local deck = theDeck()
        if not deck then
            note(color, "There is no deck on your DECK zone.", true)
            refresh()
            return
        end
        if deck.type == "Deck" then
            incoming = true
            Wait.time(function() incoming = false end, 2) -- never stay stuck
            deck.takeObject({
                position = zoneSpot("trigger", 1.5), rotation = facing(false, false), smooth = true,
                callback_function = function(card)
                    incoming = false
                    pending = {guid = card.getGUID(), kind = kind}
                    pending.over = announce(color, card, kind) or nil
                    refresh()
                end,
            })
        else
            pending = {guid = deck.getGUID(), kind = kind} -- the last card
            pending.over = announce(color, deck, kind) or nil
            move(deck, zoneSpot("trigger", 1.5), facing(false, false))
            refresh()
        end
    end

    -- Cards for effects that draw: a click is one, a number typed over the icon is that many.
    local function drawSome(color, count)
        if not start(color, 0.3, "draw") then return end
        draw(count, color)
    end
    local function onDraw(obj, color) drawSome(color, 1) end

    -- Cards from the top of the deck into the look area.
    local function lookTop(color, count)
        if not start(color, 0.3, "look") then return end
        local function deal()
            local deck = theDeck()
            if not deck then note(color, "There is no deck on your DECK zone.", true) return end
            if #lookCards() == 0 then
                note(color, "Look area: behind your mat, beside your hand, toward the corner of the table.")
            end
            deck.deal(count, seat, 2)
        end
        if hasLookZone() then deal() return end
        makeLookZone()
        Wait.time(function()
            if hasLookZone() then deal()
            else note(color, "The look area could not be made. Tell Claude you saw this.", true) end
        end, 0.6)
    end
    local function onLookTop(obj, color) lookTop(color, 1) end

    -- A number key (or number pad key) pressed while pointing at the draw or look icon.
    local function typed(color, number)
        if not W or number < 1 then return false end
        local ok, at = pcall(function() return Player[color].getPointerPosition() end)
        if not ok or not at then return false end
        local px, py = pixel({getPosition = function() return at end})
        local function on(icon) return (px - ICON_X[icon]) ^ 2 + (py - ICON_Y) ^ 2 <= (ICON_SIZE * 0.6) ^ 2 end
        if on("draw") then drawSome(color, number)
        elseif on("look") then lookTop(color, number)
        else return false end
        return true
    end

    -- Whatever is still in the look area goes under the deck, the left card first.
    local function onToBottom(obj, color)
        if not start(color, 1.5, "look") then return end
        local cards = lookCards()
        if #cards == 0 then note(color, "There is nothing in your look area.") return end
        local right = tile.getPosition().z > 0 and -1 or 1 -- which way is the player's right
        table.sort(cards, function(a, b) return a.getPosition().x * right < b.getPosition().x * right end)
        local stack, first = theDeck(), 1
        if not stack then -- the whole deck was in the look area: the left card starts the new one
            stack, first = cards[1], 2
            stack.setPosition(zoneSpot("deck", 1))
            stack.setRotation(facing(false, true))
        end
        local home, turned = stack.getPosition(), stack.getRotation()
        -- lift the deck: a card put in from below goes to the bottom
        stack.setLock(true)
        stack.setPosition({home.x, home.y + 3, home.z})
        local function tuck(i)
            local card = cards[i]
            if not card then
                if stack == nil then return end
                stack.setPosition({home.x, home.y + 0.1, home.z})
                stack.setRotation(turned)
                stack.setLock(false)
                return
            end
            card.setPosition({home.x, home.y, home.z})
            card.setRotation(turned)
            Wait.frames(function()
                if stack ~= nil and card ~= nil then
                    stack = stack.putObject(card) or stack
                    stack.setLock(true) -- two single cards make a new pile, which must stay up too
                end
                Wait.frames(function() tuck(i + 1) end, 5)
            end, 5)
        end
        tuck(first)
    end

    local function onDrive(obj, color) check(color, "drive") end
    local function onDamage(obj, color) check(color, "damage") end

    local function onPutAway(obj, color)
        if not start(color, 0.3, "check") then return end
        putAway(color)
        refresh()
    end

    local function onStandDraw(obj, color)
        if not start(color, 0.6, "stand") then return end
        putAway(color)
        endStride(color) -- in case it was forgotten
        clearAllMarkers() -- boosts from the last turn are over, on every mat
        if stage ~= "play" then
            standUpStarter()
            stage = "play"
        end
        for _, name in ipairs(CIRCLES) do
            for _, card in ipairs(cardsIn(name, nil, 20)) do
                local r = card.getRotation()
                card.setRotationSmooth({r.x, tile.getRotation().y, r.z})
            end
        end
        turn = turn + 1
        draw(1, color)
        learnGrades()
        -- Energy Generator: 3 at each ride phase once it is out; whoever went second gets 3 on turn one
        if generator and (turn > 1 or second) then
            gain(3)
            note(color, "Turn " .. turn .. ". Energy +3 (now " .. energy .. ").")
        end
        refresh()
    end

    -- The Energy Generator comes out the first time you ride.
    local function bringGenerator()
        for _, obj in ipairs(getAllObjects()) do
            if isCards(obj) and onMyMat(obj) then
                if obj.type == "Card" and isGenerator(obj.getName()) then
                    if inZone(obj, "energy") then return false end
                    move(obj, zoneSpot("energy", 1), facing(false, false, isWide(obj)))
                    return true
                elseif obj.type == "Deck" then
                    for _, card in ipairs(obj.getObjects()) do
                        if isGenerator(card.nickname or card.name) then
                            obj.takeObject({guid = card.guid, position = zoneSpot("energy", 1),
                                            rotation = facing(false, false), smooth = true,
                                            callback_function = function(taken)
                                                taken.setRotationSmooth(facing(false, false, isWide(taken)))
                                            end})
                            return true
                        end
                    end
                end
            end
        end
        return false
    end

    -- The text of the card you can see on (V).
    local function vanguardText()
        local top
        for _, obj in ipairs(middleOfV()) do
            if not top or obj.getPosition().y > top.getPosition().y then top = obj end
        end
        return top and seenText(top) or nil
    end

    -- RIDE needs the grades of your vanguard and ride deck. Asking the card list takes a moment,
    -- so it is done ahead of time (new hand, start of each turn) and RIDE finds the answers ready.
    function learnGrades()
        local ride = cardsIn("ride")[1]
        if ride then
            local cards = ride.type == "Deck" and ride.getObjects() or {{description = ride.getDescription()}}
            for _, card in ipairs(cards) do gradeOf(card.description, function() end) end
        end
        local text = vanguardText()
        if text then gradeOf(text, function() end) end
    end

    local function rideNext(color)
        local text = vanguardText()
        if not text then note(color, "There is no card on your (V) to ride.", true) return end
        local ride = cardsIn("ride")[1]
        if not ride then note(color, "Your ride deck zone is empty.", true) return end
        local byHand = "Drag your next card from the ride deck to (V) yourself."
        gradeOf(text, function(grade)
            if not grade then note(color, "I couldn't check your vanguard's grade. " .. byHand, true) return end
            if grade >= 3 then
                noGrade[text] = nil
                setPersona(true)
                note(color, "Your vanguard is grade " .. grade .. ", so this button is now PERSONA RIDE.")
                return
            end
            local cards = ride.type == "Deck" and ride.getObjects()
                or {{guid = ride.getGUID(), description = ride.getDescription()}}
            local function look(i)
                local card = cards[i]
                if not card then
                    note(color, "I didn't find a grade " .. (grade + 1) .. " in your ride deck. " .. byHand, true)
                    return
                end
                gradeOf(card.description, function(found)
                    if found ~= grade + 1 then look(i + 1) return end
                    if ride == nil then return end
                    if ride.type == "Deck" then
                        ride.takeObject({guid = card.guid, position = zoneSpot("vanguard", 1.5),
                                         rotation = facing(false, false), smooth = true})
                    else
                        move(ride, zoneSpot("vanguard", 1.5), facing(false, false))
                    end
                    note(color, "Rode to grade " .. found .. ". Now discard 1 card: drag it from your hand to DROP.")
                    -- once the card has landed
                    if found >= 3 then Wait.time(function() setPersona(true) end, 1.5) end
                end)
            end
            look(1)
        end)
    end

    local function onRide(obj, color)
        if not start(color, 4, "ride") then return end
        local moved = bringGenerator()
        Wait.time(function() rideNext(color) end, moved and 0.4 or 0.1)
    end

    local function onEnergyMinus(obj, color) if mine(color) then gain(-1) refresh() end end
    local function onEnergyPlus(obj, color) if mine(color) then gain(1) refresh() end end
    local function onEnergyThree(obj, color) if mine(color) then gain(3) refresh() end end

    local function onEnergyDraw(obj, color)
        if not start(color, 0.6, "energy") then return end
        if energy < 7 then
            note(color, "You need 7 energy for that. You have " .. energy .. ".", true)
            return
        end
        if draw(1, color) then gain(-7) end
        refresh()
    end

    local function onReset(obj, color)
        if not mine(color) then return end
        if not askReset then
            askReset = true
            note(color, "Press it again to start over: your cards go back into your deck.")
            Wait.time(function() askReset = false refresh() end, 4)
        else
            askReset, stage, energy, turn, pending, starter = false, "setup", 0, 0, nil, nil
            striding, persona = nil, false
            clearMarkers()
            local back, unnoted = gatherCards()
            note(color, back > 0 and "New game: your " .. back .. " cards are back in their piles." or "Counters reset.")
            if unnoted then
                note(color, "Some cards stayed put: they were imported before this update. Import that deck again once.",
                     true)
            end
        end
        refresh()
    end

    ---------------------------------------------------------------------------------------------------
    -- Controls, in the empty strip at the bottom of the mat
    ---------------------------------------------------------------------------------------------------
    -- The buttons are changed where they are, not thrown away and made again, so they stay clickable.
    local wanted, shown = {}, {}
    local function showButtons()
        local have = tile.getButtons() or {}
        for i, b in ipairs(wanted) do
            local mark = table.concat({b.click_function, b.label, b.tooltip, b.width, b.position[1], b.position[3],
                                       b.color[1], b.color[2], b.color[3]}, "|")
            if not have[i] then
                tile.createButton(b)
            elseif shown[i] ~= mark then
                b.index = have[i].index
                tile.editButton(b)
            end
            shown[i] = mark
        end
        for i = #have, #wanted + 1, -1 do tile.removeButton(have[i].index) end
    end

    local function button(click, label, px, py, width, color, size, tip, height)
        local s = W * 0.06
        wanted[#wanted + 1] = {
            click_function = seat .. "_" .. click, label = label,
            -- controls count x the other way round from positionToLocal
            position = {(px / 2400 - 0.5) * W, controlY, (py / 1400 - 0.5) * D}, scale = {s, s, s},
            width = width, height = height or 300, font_size = size or 120,
            color = color or DARK, font_color = {1, 1, 1}, tooltip = tip or "",
        }
    end

    -- A button that can't be seen, exactly over a round icon of the board picture.
    local function iconButton(click, icon, tip)
        button(click, "", ICON_X[icon], ICON_Y, ICON_SIZE / 0.288, {0, 0, 0, 0}, 1, tip, ICON_SIZE / 0.288)
        local made = wanted[#wanted]
        made.font_color, made.hover_color, made.press_color = {0, 0, 0, 0}, {1, 1, 1, 0.18}, {1, 1, 1, 0.35}
    end

    function refresh()
        if not controlY then return end
        tile.clearInputs()
        wanted = {}
        -- always the first three: editing a button keeps its hover colour, so these never change places
        iconButton("onDraw", "draw", "DRAW: click for 1, or point here and press a number")
        iconButton("onLookTop", "look", "LOOK AT TOP: click for 1 card, or point here and press a number")
        iconButton("onToBottom", "bottom", "Cards still in your look area go to the bottom of your deck")
        local s = W * 0.06
        if choosing then
            tile.createInput({
                input_function = seat .. "_onTyped",
                label = "PASTE A PICTURE LINK HERE", value = typed,
                position = {0, controlY, (1190 / 1400 - 0.5) * D}, scale = {s, s, s},
                width = 3200, height = 280, font_size = 110, alignment = 2,
                color = {0.96, 0.97, 1}, font_color = {0.03, 0.10, 0.19},
                tooltip = "A link to any picture. Leave empty for the plain mat.",
            })
            button("onSetPicture", "SET PLAYMAT", 900, 1305, 1500, GREEN, 140)
            button("onTurnAround", "turn around", 1400, 1305, 1100, DARK, 120, "Turns this mat to face the other way")
            button("onBack", "back", 1700, 1305, 600)
            showButtons()
            return
        end

        if stage == "setup" then
            button("onGoFirst", "I GO FIRST", 960, 1185, 1500, GREEN, 140, "Shuffle, place your first vanguard, draw 5")
            button("onGoSecond", "I GO SECOND", 1440, 1185, 1500, BLUE, 140, "Shuffle, place your first vanguard, draw 5")
        elseif stage == "redraw" then
            button("onRedraw", "REDRAW", 960, 1185, 1500, BLUE, 140, "Swaps the cards lying on your trigger zone")
            button("onKeep", "KEEP HAND", 1440, 1185, 1500, GREEN, 140)
        elseif stage == "standup" then
            button("onStandUp", "STAND UP!", 1200, 1185, 1600, GREEN, 150, "Flips your first vanguard")
        else
            button("onStandDraw", "STAND + DRAW", 616, 1185, 1350, GREEN, 120, "Start of your turn")
            if persona then
                button("onPersona", "PERSONA RIDE", 998, 1185, 1200, GREEN, 110,
                       "After you ride a copy of your grade 3: draw 1, and the front row gets +10000")
            else
                button("onRide", "RIDE", 998, 1185, 1200, GREEN, 120, "Next grade from your ride deck")
            end
            button("onDrive", "DRIVE CHECK", 1380, 1185, 1350, BLUE, 120, "Press again for a twin drive")
            button("onDamage", "DAMAGE CHECK", 1784, 1185, 1350, RED, 120)
            -- below the G ZONE, not on it: the G deck would cover the button
            button("onStride", striding and "END STRIDE" or "STRIDE", 152, 1185, 760, striding and RED or DARK, 110,
                   striding and "Puts your G unit back, face up" or "Pick a G unit from your G zone")
            shownSoul = soulCount()
            button("noClick", "SOUL " .. shownSoul, 1070, 375, 700, DARK, 100, "Cards under your vanguard", 200)
            button("onSoulCharge", "SOUL CHARGE", 1305, 375, 900, DARK, 100, "Top card of your deck into your soul", 200)
            for _, kind in ipairs(MARKERS) do
                button(kind.click, kind.label, kind.px, 1305, 360, kind.color, 80,
                       "Drops a marker on your vanguard. Drag it to another unit if you like.")
            end
            button("onClearMarkers", "clear", 1670, 1305, 500, DARK, 100, "Removes the markers on this mat")
        end

        if stage ~= "setup" then
            button("noClick", "ENERGY " .. energy, 152, 445, 760, DARK, 100, "", 240)
            button("onEnergyMinus", "-1", 77, 625, 240, DARK, 110, "", 240)
            button("onEnergyPlus", "+1", 152, 625, 240, DARK, 110, "", 240)
            button("onEnergyThree", "+3", 227, 625, 240, DARK, 110, "", 240)
            button("onEnergyDraw", "7: DRAW", 152, 700, 760, DARK, 100, "Energy-blast 7, draw a card", 240)
            button("onReset", askReset and "sure?" or "new game", 1860, 1305, 800, askReset and RED or DARK, 100)
        end
        button("onPlaymat", "playmat", 2100, 1305, 700, DARK, 100, "Use your own picture")
        if pending and stage ~= "setup" and stage ~= "redraw" and stage ~= "standup" then
            button("onPutAway", pending.over and "REMOVE + DRAW" or pending.kind == "drive" and "TO HAND" or "TO DAMAGE",
                   2159, 1185, 1150, pending.over and RED or DARK, pending.over and 100 or 120,
                   "Press after resolving the trigger")
        end
        showButtons()
    end

    local function onPlaymat(obj, color)
        if not mine(color) then return end
        choosing = true
        refresh()
    end

    local function onBack(obj, color)
        if not mine(color) then return end
        choosing = false
        refresh()
    end

    local function onTyped(obj, color, value, editing)
        typed = value or ""
    end

    local function onTurnAround(obj, color)
        if not mine(color) then return end
        local angle = tile.getRotation()
        tile.setRotation({0, (angle.y + 180) % 360, 0})
    end

    -- The mat is rebuilt to change its picture; cards are held so none drops through while it loads.
    local function holdPieces()
        local held = {}
        for _, obj in ipairs(getAllObjects()) do
            local px, py = pixel(obj)
            if obj ~= tile and (isCards(obj) or isMarker(obj)) and px >= 0 and px <= 2400 and py >= 0 and py <= 1400
                and not obj.getLock() then
                obj.setLock(true)
                held[#held + 1] = obj
            end
        end
        return held
    end

    local function release(held)
        Wait.frames(function()
            for _, obj in ipairs(held) do
                if obj ~= nil then obj.setLock(false) end
            end
        end, 30)
    end

    local function showPicture(address)
        choosing = false
        local held = holdPieces()
        tile.setCustomObject({
            image = address, image_bottom = address,
            type = 0, thickness = 0.1, stackable = false, stretch = true,
        })
        tile = tile.reload() -- reloading gives back a new object
        Wait.frames(function()
            Wait.condition(function()
                setUpMat()
                release(held)
            end, function() return not tile.loading_custom end,
            60, function() release(held) end) -- never leave cards locked
        end, 10)
    end

    local function onSetPicture(obj, color)
        if not mine(color) then return end
        local link = (typed or ""):match("^%s*(.-)%s*$")
        if link == "" then
            picture = ""
            showPicture(BACKGROUND)
            return
        end
        if link:match("^data:") then
            broadcastToColor("That's only Google's small preview. Click the picture, then right-click the big one " ..
                             "and choose Copy image address.", color, {1, 0.81, 0.35})
            return
        end
        if not link:match("^https?://") then
            broadcastToColor("That's not a link. It should start with https://", color, {1, 0.81, 0.35})
            return
        end
        local function try(address, failed)
            WebRequest.get(address, function(request)
                if request.is_error or (request.response_code or 200) >= 400 then
                    failed(request)
                    return
                end
                picture = link
                showPicture(address)
            end)
        end
        broadcastToColor("Getting your picture...", color, {0.48, 1, 0.64})
        -- the image relay crops the picture to the mat's shape, so it is never stretched
        try("https://wsrv.nl/?url=" .. encode(link) .. "&w=2400&h=1400&fit=cover&output=jpg&q=90", function()
            -- the relay refuses some websites, so the importer's server has a go
            broadcastToColor("Trying another way. This can take a minute...", color, {1, 0.81, 0.35})
            try(HOST .. "/mat?url=" .. encode(link), function(request)
                local read, answer = pcall(JSON.decode, request.text or "")
                local why = read and type(answer) == "table" and answer.error
                broadcastToColor(why or "I couldn't get that picture. Try again in a minute, or pick another one.",
                                 color, {1, 0.42, 0.34})
            end)
        end)
    end

    local handlers = {
        onGoFirst = onGoFirst,
        onGoSecond = onGoSecond,
        onRedraw = onRedraw,
        onKeep = onKeep,
        onStandUp = onStandUp,
        onStandDraw = onStandDraw,
        onRide = onRide,
        onDraw = onDraw,
        onLookTop = onLookTop,
        onToBottom = onToBottom,
        onDrive = onDrive,
        onDamage = onDamage,
        onPutAway = onPutAway,
        onPersona = onPersona,
        onStride = onStride,
        onSoulCharge = onSoulCharge,
        onPower1 = onPower1,
        onPower2 = onPower2,
        onPower5 = onPower5,
        onPower10 = onPower10,
        onCrit = onCrit,
        onPower100m = onPower100m,
        onClearMarkers = onClearMarkers,
        onEnergyMinus = onEnergyMinus,
        onEnergyPlus = onEnergyPlus,
        onEnergyThree = onEnergyThree,
        onEnergyDraw = onEnergyDraw,
        onReset = onReset,
        onPlaymat = onPlaymat,
        onBack = onBack,
        onTyped = onTyped,
        onTurnAround = onTurnAround,
        onSetPicture = onSetPicture,
        noClick = function() end,
    }
    for name, handler in pairs(handlers) do _G[seat .. "_" .. name] = handler end

    return {
        begin = function()
            setUpMat()
            Wait.time(function() pcall(makeLookZone) end, 1)
            -- cards that were already there when the save loaded are left alone
            Wait.time(function()
                ready = true
                pcall(soulLines)
            end, 3)
        end,
        save = function()
            return {guid = tile.getGUID(), picture = picture, choosing = choosing, sized = sized,
                    stage = stage, energy = energy, turn = turn, second = second,
                    generator = generator, pending = pending, starter = starter,
                    stride = striding, persona = persona}
        end,
        changed = function() if W and ready then soulChanged() end end,
        typed = typed,
        toSoul = toSoul,
        -- lying on this mat (cards in a hand or the look area are further back)
        holds = function(obj)
            if not W then return false end
            local px, py = pixel(obj)
            return px >= -40 and px <= 2440 and py >= -20 and py <= 1500
        end,
        spawned = function(obj)
            if not ready then return end
            Wait.time(function() pcall(tidy, obj) end, 1.2)
        end,
        -- damage cards overlap, and must not snap together into one pile
        -- on (V), only a card put on the same spot joins the pile: a Legion mate or arms card lies beside it
        keepApart = function(container, object)
            if W == nil or not isCards(container) or not isCards(object) then return false end
            if inZone(container, "damage", 60) and inZone(object, "damage", 60) then return true end
            return inZone(container, "vanguard") and inZone(object, "vanguard")
                and math.abs(pixel(container) - pixel(object)) > 60
        end,
        pickedUp = guardsPickedUp,
        -- cards set aside for a redraw are turned face down at once
        dropped = function(obj, color)
            guardsDropped(obj, color)
            if W and isCards(obj) and inZone(obj, "vanguard") then
                Wait.time(function() pcall(closeLegion) end, 0.6) -- once it has settled
            end
            -- a G unit picked out of the G zone lands face up on (V)
            if striding and W and obj.type == "Card" and inZone(obj, "vanguard")
                and striding[cardKey(obj.getName(), obj.getDescription())] then
                obj.setRotationSmooth(facing(false, false))
            end
            if stage == "redraw" and W and obj.type == "Card" and inZone(obj, "trigger", 0) then
                obj.setRotationSmooth(facing(false, true))
            end
        end,
    }
end

---------------------------------------------------------------------------------------------------
-- Building the table, and the events the mats need to hear about.
---------------------------------------------------------------------------------------------------
local mats, saved = {}, {}

function onSave()
    local out = {}
    for _, place in ipairs(SEATS) do
        local mat = mats[place.color]
        out[place.color] = mat and mat.save() or saved[place.color]
    end
    return JSON.encode(out)
end

-- Puts a player's hand just behind their mat, facing the middle.
local function moveHand(color, x, z, turn, height)
    pcall(function()
        Player[color].setHandTransform({
            position = {x, height, z},
            rotation = {0, turn, 0},
            scale = {MAT_WIDTH * 0.55, 5, 4},
        })
    end)
end

-- The table comes with hand areas for colours that have no mat, and Green's sits right on top
-- of White's. A card inside two hand areas is hidden from both owners, so send those far away.
local function clearOtherHands(height)
    for i, color in ipairs({"Brown", "Orange", "Green", "Teal", "Purple", "Pink"}) do
        local found, count = pcall(function() return Player[color].getHandCount() end)
        if found and count and count > 0 then
            moveHand(color, (i - 3.5) * 16, 60, 180, height)
        end
    end
end

-- How high the table top is. Looks straight down at the middle, where no mat lies.
local function surfaceHeight()
    local best
    pcall(function()
        local hits = Physics.cast({origin = {0, 30, 0}, direction = {0, -1, 0}, max_distance = 60, type = 1})
        for _, hit in ipairs(hits) do
            local thing = hit.hit_object
            local loose = thing and (thing.type == "Block" or isCards(thing))
            if not loose and (not best or hit.point.y > best) then best = hit.point.y end
        end
    end)
    if not best or best < 0 or best > 3 then best = 0.96 end
    return best
end

local function attach(color, tile)
    Wait.frames(function()
        Wait.condition(function()
            mats[color] = newMat(color, tile, saved[color] or {})
            mats[color].begin()
        end, function() return not tile.loading_custom end)
    end, 10)
end

local function findTile(color)
    local state = saved[color]
    local tile = state and state.guid and getObjectFromGUID(state.guid)
    if tile then return tile end
    for _, obj in ipairs(getAllObjects()) do
        if obj.getName() == color .. " mat" then return obj end
    end
    return nil
end

-- A copy of this script left on an object (not in Global) builds its own buttons over ours.
-- Takes off every such copy and says which object had one.
local function removeStrayScripts()
    local removed, others = 0, {}
    for _, obj in ipairs(getAllObjects()) do
        local ok, script = pcall(function() return obj.getLuaScript() end)
        if ok and type(script) == "string" and script ~= "" then
            local name = obj.getName() ~= "" and obj.getName() or obj.type
            if string.find(script, "Vanguard table", 1, true) then
                removed = removed + 1
                broadcastToAll("Removed an old copy of the table script from: " .. name, WARN)
                if obj.type == "Block" then -- the first version of this table was a block
                    obj.destruct()
                else
                    obj.setLuaScript("")
                    obj.reload()
                end
            else
                others[#others + 1] = name
            end
        end
    end
    if #others > 0 then print("Objects with their own script: " .. table.concat(others, ", ")) end
    return removed
end

local function buildTable()
    local surface, built = surfaceHeight(), 0
    clearOtherHands(surface + 3) -- every time: the game may already be saved with them overlapping
    for _, place in ipairs(SEATS) do
        local color = place.color
        local tile = findTile(color)
        if tile then
            attach(color, tile)
        else
            local x = place.x * (MAT_WIDTH + GAP) / 2
            spawnObjectData({
                data = {
                    Name = "Custom_Tile",
                    Nickname = color .. " mat",
                    Transform = {
                        posX = x, posY = surface + 0.07, posZ = place.z * (DEPTH + GAP) / 2,
                        rotX = 0, rotY = place.z > 0 and 0 or 180, rotZ = 0,
                        scaleX = 1, scaleY = 1, scaleZ = 1,
                    },
                    Locked = true,
                    CustomImage = {
                        ImageURL = BACKGROUND, ImageSecondaryURL = BACKGROUND,
                        ImageScalar = 1.0, WidthScale = 0.0,
                        CustomTile = {Type = 0, Thickness = 0.1, Stackable = false, Stretch = true},
                    },
                },
                callback_function = function(obj) attach(color, obj) end,
            })
            moveHand(color, x, place.z * (DEPTH + GAP / 2 + 3.5), place.z > 0 and 180 or 0, surface + 3)
            built = built + 1
        end
    end
    if built > 0 then broadcastToAll("Vanguard table built.", OK) end
end

-- "Send to soul" in every card's right-click menu. A card on a mat goes to that mat's (V);
-- one in a hand or the look area goes to the (V) of the player who clicked.
local function sendToSoul(card, color)
    local to = mats[color]
    for _, mat in pairs(mats) do
        if mat.holds and mat.holds(card) then to = mat end
    end
    if to and to.toSoul then to.toSoul(card, color) end
end

local function addCardMenu(obj)
    pcall(function()
        if obj.type ~= "Card" then return end
        pcall(function() obj.clearContextMenu() end) -- never two of the same entry
        obj.addContextMenuItem("Send to soul", function(color) sendToSoul(obj, color) end)
    end)
end

function onLoad(state)
    broadcastToAll("Vanguard table script is running (version " .. VERSION .. ").", OK)
    if state and state ~= "" then
        local ok, data = pcall(JSON.decode, state)
        if ok and type(data) == "table" then saved = data end
    end
    for _, obj in ipairs(getAllObjects()) do addCardMenu(obj) end -- the game does not save menu entries
    local function build()
        local ok, problem = pcall(buildTable)
        if not ok then broadcastToAll("Vanguard table could not be built: " .. tostring(problem), BAD) end
    end
    Wait.frames(function()
        local ok, removed = pcall(removeStrayScripts)
        if not ok then broadcastToAll("Could not check for old scripts: " .. tostring(removed), BAD) end
        -- give a reloaded object a moment before building on it
        if ok and removed > 0 then Wait.frames(build, 30) else build() end
    end, 30)
end

local oddMatReported = false
local function cardsMoved()
    for color, mat in pairs(mats) do
        if type(mat.changed) == "function" then
            mat.changed()
        elseif not oddMatReported then
            -- should not happen: say exactly what was found, once, instead of an error on every card
            oddMatReported = true
            local parts = {}
            for key in pairs(mat) do parts[#parts + 1] = tostring(key) end
            table.sort(parts)
            broadcastToAll("Table check: the " .. color .. " mat only has: " .. table.concat(parts, ", "), BAD)
        end
    end
end

function onObjectSpawn(obj)
    addCardMenu(obj)
    for _, mat in pairs(mats) do mat.spawned(obj) end
    cardsMoved()
end

function onObjectEnterContainer()
    cardsMoved()
end

function onObjectLeaveContainer(container, obj)
    if obj then addCardMenu(obj) end
    cardsMoved()
end

-- A number typed over a mat icon. Returning true stops the game doing its own thing with the key.
function onObjectNumberTyped(object, color, number)
    for _, mat in pairs(mats) do
        if mat.typed and mat.typed(color, number) then return true end
    end
end

-- The number pad, for when the game does not report the number keys over the mat.
function onScriptingButtonDown(number, color)
    for _, mat in pairs(mats) do
        if mat.typed and mat.typed(color, number) then return end
    end
end

function tryObjectEnterContainer(container, object)
    for _, mat in pairs(mats) do
        if mat.keepApart(container, object) then return false end
    end
    return true
end

function onObjectPickUp(color, obj)
    for _, mat in pairs(mats) do mat.pickedUp(obj) end
end

function onObjectDrop(color, obj)
    addCardMenu(obj) -- the last card of a pile is a new card that may not have the entry yet
    for _, mat in pairs(mats) do mat.dropped(obj, color) end
    cardsMoved()
end
