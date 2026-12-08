-- VG Stack Tooltip Reader, Phase 14.4.5 (face-up stack order fix).
-- Read-only gameplay: no cards are moved, flipped, removed, or reordered.
-- Only the displayed description of a stack is updated.

local PREFIX = "[VG_TOP_CARD]"

local function refreshStack(deck)
    if deck == nil or deck.type ~= "Deck" then return end

    -- Face-down decks must NEVER disclose individual card abilities.
    if deck.is_face_down then
        local hidden = PREFIX .. "\nFace-down stack. Top card ability is hidden."
        -- Only overwrite a previously managed description.
        if string.find(deck.getDescription() or "", PREFIX, 1, true) then
            if deck.getDescription() ~= hidden then deck.setDescription(hidden) end
        end
        return
    end

    local ok, cards = pcall(function() return deck.getObjects() end)
    if not ok or type(cards) ~= "table" or #cards == 0 then return end

    -- A face-up Vanguard stack shows its topmost physically visible card.
    -- Our prior code used cards[1], which selected Harri under the Stride.
    -- For this face-up stack, the visible top card is the LAST metadata entry.
    local top = cards[#cards]
    if top == nil then return end
    local text = top.description or ""
    if type(text) ~= "string" or not string.find(text, "Card number:", 1, true) then
        return
    end

    local name = top.nickname or top.name or "Current Vanguard"
    local wanted = PREFIX .. "\nTOP CARD: " .. name .. "\n\n" .. text
    if deck.getDescription() ~= wanted then
        deck.setDescription(wanted)
    end
end

local function refreshAll()
    for _, obj in ipairs(getAllObjects()) do
        if obj.type == "Deck" then refreshStack(obj) end
    end
    Wait.time(refreshAll, 0.6)
end

function onLoad()
    Wait.time(refreshAll, 1.0)
end
