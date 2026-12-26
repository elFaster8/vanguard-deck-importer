-- Vanguard playmat for one player.
-- Paste into a NEW block (not the importer), then press Save & Play: the block turns into the mat.
local ASSETS = "https://raw.githubusercontent.com/elFaster8/vanguard-deck-importer/216345348f6470eacb3e5c486933b74929b5b017/assets/"
local BACKGROUND = ASSETS .. "mat_background.png"
local ZONES = ASSETS .. "mat_zones.png"
local MAT_WIDTH = 27 -- table units; a card is about 2.2 wide

local picture = ""      -- the link the player pasted; "" means the plain background
local typed = ""
local choosing = true   -- show the link box
local sized = false     -- only set the size once, so the player can resize it

function onSave()
    return JSON.encode({picture = picture, choosing = choosing, sized = sized})
end

function onLoad(saved)
    if saved and saved ~= "" then
        local ok, data = pcall(JSON.decode, saved)
        if ok and type(data) == "table" then
            picture = type(data.picture) == "string" and data.picture or ""
            typed = picture
            choosing = data.choosing ~= false
            sized = data.sized == true
        end
    end
    local found, custom = pcall(function() return self.getCustomObject() end)
    if not (found and type(custom) == "table" and custom.image and custom.image ~= "") then
        becomeMat()
        return
    end
    Wait.condition(
        function() Wait.frames(setUpMat, 5) end,
        function() return not self.loading_custom end)
end

-- Turns the plain block into the flat mat tile, carrying this script with it.
function becomeMat()
    local size, pos, rot = self.getBoundsNormalized().size, self.getPosition(), self.getRotation()
    spawnObjectData({
        data = {
            Name = "Custom_Tile",
            Nickname = "Vanguard Mat",
            Transform = {
                posX = pos.x, posY = pos.y - size.y / 2 + 0.07, posZ = pos.z,
                rotX = 0, rotY = rot.y, rotZ = 0,
                scaleX = 1, scaleY = 1, scaleZ = 1,
            },
            Locked = true,
            CustomImage = {
                ImageURL = BACKGROUND, ImageSecondaryURL = BACKGROUND,
                ImageScalar = 1.0, WidthScale = 0.0,
                CustomTile = {Type = 0, Thickness = 0.1, Stackable = false, Stretch = true},
            },
            LuaScript = self.getLuaScript(),
            LuaScriptState = "",
        },
        callback_function = function() self.destruct() end,
    })
end

function setUpMat()
    local size, scale = self.getBoundsNormalized().size, self.getScale()
    -- the tile's own measurements, the same at any scale
    local w, d = size.x / scale.x, size.z / scale.z
    if not sized then
        self.setScale({MAT_WIDTH / w, 1, MAT_WIDTH / w})
        sized = true
    end
    self.setDecals({})
    Wait.frames(function()
        local box, at = self.getBounds(), self.getPosition()
        local top = self.positionToLocal({at.x, box.center.y + box.size.y / 2, at.z}).y
        self.setDecals({{
            name = "Vanguard zones", url = ZONES,
            position = {0, top + 0.01, 0}, rotation = {90, 180, 0},
            scale = {w, d, 1},
        }})
        drawControls(top + 0.05, w, d)
    end, 2)
end

-- The link box sits in the empty strip at the bottom of the mat, nearest the player.
function drawControls(y, w, d)
    self.clearInputs()
    self.clearButtons()
    local s = w * 0.06
    local function z(row) return (row / 1400 - 0.5) * d end -- row in the 2400x1400 board picture
    if choosing then
        self.createInput({
            input_function = "onTyped", function_owner = self,
            label = "PASTE A PICTURE LINK HERE", value = typed,
            position = {0, y, z(1195)}, scale = {s, s, s},
            width = 3200, height = 280, font_size = 110, alignment = 2,
            color = {0.96, 0.97, 1}, font_color = {0.03, 0.10, 0.19},
            tooltip = "A link to any picture. Leave empty for the plain mat.",
        })
        self.createButton({
            click_function = "onSetPicture", function_owner = self,
            label = "SET PLAYMAT", position = {0, y, z(1305)}, scale = {s, s, s},
            width = 1600, height = 300, font_size = 140,
            color = {0.24, 0.69, 0.42}, font_color = {1, 1, 1},
        })
    else
        self.createButton({
            click_function = "onChangePicture", function_owner = self,
            label = "change picture", position = {0, y, z(1320)}, scale = {s, s, s},
            width = 1100, height = 200, font_size = 110,
            color = {0.10, 0.14, 0.24}, font_color = {0.85, 0.88, 0.95},
        })
    end
end

function onTyped(obj, color, value, editing)
    typed = value or ""
end

function onChangePicture()
    choosing = true
    setUpMat()
end

local function encode(text)
    return (string.gsub(text, "([^%w%-_%.~])", function(c)
        return string.format("%%%02X", string.byte(c))
    end))
end

local function showPicture(address)
    choosing = false
    self.setCustomObject({
        image = address, image_bottom = address,
        type = 0, thickness = 0.1, stackable = false, stretch = true,
    })
    self.script_state = onSave()
    self.reload()
end

function onSetPicture(obj, color)
    local link = (typed or ""):match("^%s*(.-)%s*$")
    if link == "" then
        picture = ""
        showPicture(BACKGROUND)
        return
    end
    if not link:match("^https?://") then
        broadcastToColor("That's not a link. It should start with https://", color, {1, 0.81, 0.35})
        return
    end
    -- the image relay crops the picture to the mat's shape, so it is never stretched
    local address = "https://wsrv.nl/?url=" .. encode(link) .. "&w=2400&h=1400&fit=cover&output=jpg&q=90"
    broadcastToColor("Getting your picture...", color, {0.48, 1, 0.64})
    WebRequest.get(address, function(request)
        if request.is_error or (request.response_code or 200) >= 400 then
            broadcastToColor("I couldn't use that link. Open the picture by itself, copy its address, and try again.",
                             color, {1, 0.42, 0.34})
            return
        end
        picture = link
        showPicture(address)
    end)
end
