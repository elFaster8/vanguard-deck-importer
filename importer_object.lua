-- Vanguard Phase 18 - Render cloud-backed TTS importer.
-- No black window, PC bridge, or Steam Cloud upload required.
-- Uses the proven Phase 17.2 artwork, rules, and deck parsing pipeline.
local HOST = "https://vanguard-deck-importer.onrender.com"
local enteredUrl = ""
local active = {} -- players with an import running or waiting in line

-- Card text on piles. This used to be a separate blue cube; the block does it now.
-- Read-only: it never moves or flips cards, it only changes a pile's description.
local TOOLTIP_PREFIX = "[VG_TOP_CARD]"

local function refreshStack(deck)
    -- A face-down pile must never reveal what a card does.
    if deck.is_face_down then
        if string.find(deck.getDescription() or "", TOOLTIP_PREFIX, 1, true) then
            local hidden = TOOLTIP_PREFIX .. "\nFace-down stack. Top card ability is hidden."
            if deck.getDescription() ~= hidden then deck.setDescription(hidden) end
        end
        return
    end
    local cards = deck.getObjects()
    if type(cards) ~= "table" or #cards == 0 then return end
    -- On a face-up pile the card you can see is the LAST entry.
    local top = cards[#cards]
    local text = top.description or ""
    if type(text) ~= "string" or not string.find(text, "Card number:", 1, true) then return end
    local name = top.nickname or top.name or "Current Vanguard"
    local wanted = TOOLTIP_PREFIX .. "\nTOP CARD: " .. name .. "\n\n" .. text
    if deck.getDescription() ~= wanted then deck.setDescription(wanted) end
end

function refreshStacks()
    for _, obj in ipairs(getAllObjects()) do
        -- pcall: a pile can disappear while we look at it
        if obj.type == "Deck" then pcall(refreshStack, obj) end
    end
end

function onLoad(saved)
    Wait.time(refreshStacks, 0.6, -1) -- repeat for as long as the block is on the table
    if saved and saved ~= "" then
        local ok, data = pcall(JSON.decode, saved)
        if ok and data and type(data.url) == "string" then enteredUrl = data.url end
    end
    self.createInput({
        input_function = "onUrlEntered", function_owner = self,
        label = "PASTE DECK LINK HERE", value = enteredUrl,
        position = {0, 0.52, -0.35}, rotation = {0, 0, 0},
        width = 2900, height = 280, font_size = 105,
        scale = {0.30, 0.30, 0.30},
        alignment = 2,
        color = {0.96, 0.97, 1}, font_color = {0.03, 0.10, 0.19},
        tooltip = "Deck Log (English or Japanese), VGTopDecks or DeeDee link",
    })
    self.createButton({
        click_function = "onImportClick", function_owner = self,
        label = "IMPORT VANGUARD DECK", position = {0, 0.52, 0.45},
        width = 2400, height = 330, font_size = 140,
        scale = {0.30, 0.30, 0.30},
        color = {0.24, 0.69, 0.42}, font_color = {1, 1, 1},
        tooltip = "Import the deck in front of you (card text built in)",
    })
    setStatus("Paste a URL above, then click IMPORT. Uses the online importer; the free Render service may need to wake up.")
end

function onSave()
    return JSON.encode({url = enteredUrl})
end

function setStatus(s)
    self.setDescription("Vanguard Phase 17 Importer\n" .. s)
    print("[Vanguard] " .. s)
end

function onUrlEntered(obj, player_color, value, still_editing)
    if not still_editing then
        enteredUrl = value or ""
    end
end

function encodeURIComponent(s)
    return (string.gsub(s, "([^%w%-_%.~])", function(c)
        return string.format("%%%02X", string.byte(c))
    end))
end

function getJSON(url, fn)
    WebRequest.get(url, function(req)
        if req.is_error then
            fn(nil, tostring(req.error or "network error"))
            return
        end
        local success, data = pcall(JSON.decode, req.text or "")
        if not success or type(data) ~= "table" then
            fn(nil, "Unexpected response from online importer")
            return
        end
        if data.error ~= nil and tostring(data.error) ~= "" then
            fn(nil, tostring(data.error))
            return
        end
        fn(data, nil)
    end)
end

-- Each click is its own "job", so several players can wait in line.
function fail(job, message)
    active[job.player] = nil
    setStatus("ERROR: " .. tostring(message))
    broadcastToAll("Vanguard importer (" .. job.player .. "): " .. tostring(message), {1, 0.42, 0.34})
end

function onImportClick(obj, player_color, alt_click)
    if active[player_color] then
        broadcastToColor("Your deck is still importing. Please wait for it.", player_color, {1, 0.81, 0.35})
        return
    end
    if not enteredUrl or enteredUrl:match("^%s*$") then
        broadcastToColor("Paste a deck link into the box first.", player_color, {1, 0.81, 0.35})
        return
    end
    local job = {player = player_color, id = nil, spawned = 0}
    active[player_color] = true
    broadcastToColor("Importing your deck. If others are importing, yours waits in line.", player_color, {0.48, 1, 0.64})
    setStatus("Connecting to online Vanguard importer...")
    getJSON(HOST .. "/start?url=" .. encodeURIComponent(enteredUrl), function(data, err)
        if err then
            fail(job, "Could not start the import. " .. err .. " (If the server was asleep, wait a minute and retry.)")
            return
        end
        job.id = data.id
        if not job.id then
            fail(job, "Online server did not return an import ID.")
            return
        end
        setStatus("Downloading deck data and public artwork links...")
        Wait.time(function() pollJob(job) end, 2)
    end)
end

function pollJob(job)
    getJSON(HOST .. "/status?id=" .. job.id, function(data, err)
        if err then
            fail(job, "Could not check import: " .. err)
            return
        end
        if data.status == "working" then
            Wait.time(function() pollJob(job) end, 2)
        elseif data.status == "error" then
            fail(job, data.error or "Deck import failed")
        elseif data.status == "ready" then
            local count = tonumber(data.count) or 0
            if count < 1 then fail(job, "No deck objects were produced."); return end
            setStatus("Deck ready. Spawning " .. count .. " items in TTS...")
            fetchAndSpawn(job, 0, count)
        else
            fail(job, "Unknown job status returned by server")
        end
    end)
end

-- A row in front of the player's hand, toward the middle of the table.
-- Returns nil when that player has no hand (for example a spectator).
function placeForPlayer(color, slot)
    local ok, hand = pcall(function() return Player[color].getHandTransform() end)
    if not ok or not hand then return nil end
    local x, z = hand.position.x, hand.position.z
    local length = math.sqrt(x * x + z * z)
    if length < 1 then return nil end
    local fx, fz = -x / length, -z / length -- toward the middle
    local rx, rz = fz, -fx                  -- the player's right
    local ahead, side = 7, (slot - 1.5) * 3.2
    local position = {x + fx * ahead + rx * side, self.getPosition().y + 2, z + fz * ahead + rz * side}
    return position, hand.rotation.y
end

function fetchAndSpawn(job, index, count)
    if index >= count then
        active[job.player] = nil
        setStatus("READY: Spawned " .. job.spawned .. " new TTS objects. Paste another URL to import more.")
        broadcastToAll("Vanguard deck imported for " .. job.player .. "! " .. job.spawned .. " objects spawned.", {0.48, 1, 0.64})
        return
    end
    local url = HOST .. "/object?id=" .. job.id .. "&i=" .. index
    WebRequest.get(url, function(req)
        if req.is_error then
            fail(job, "Could not fetch card pile " .. (index+1) .. ": " .. tostring(req.error))
            return
        end
        local ok, obj = pcall(JSON.decode, req.text or "")
        if not ok or type(obj) ~= "table" or not obj.Name then
            fail(job, "Invalid deck object received from bridge")
            return
        end
        local nick = tostring(obj.Nickname or "")
        -- the server still sends the old helper cube; it is no longer needed
        if nick:find("VG Stack Tooltip Reader", 1, true) then
            Wait.time(function() fetchAndSpawn(job, index+1, count) end, 0.2)
            return
        end
        local params = {json = req.text}
        local position, turn = placeForPlayer(job.player, job.spawned)
        if position then
            local t = obj.Transform or {}
            params.position = position
            -- turn the pile to face that player's seat
            params.rotation = {t.rotX or 0, (t.rotY or 180) + turn, t.rotZ or 0}
        else
            -- no hand: next to this block, as before
            local origin = self.getPosition()
            params.position = {origin.x + 4 + (index % 3) * 3.5, origin.y + 2, origin.z + 2 + math.floor(index / 3) * 3.0}
        end
        local success, err = pcall(function()
            spawnObjectJSON(params)
        end)
        if not success then
            fail(job, "TTS failed to spawn object: " .. tostring(err))
            return
        end
        job.spawned = job.spawned + 1
        Wait.time(function() fetchAndSpawn(job, index+1, count) end, 0.35)
    end)
end
