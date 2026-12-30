-- A stand-in for Tabletop Simulator, just enough to run table_mat.lua.
local SRC = io.open("table_mat.lua"):read("*a")
local now, timers, seq = 0, {}, 0
local function later(fn, s) seq = seq + 1 timers[#timers+1] = {at = now + s, n = seq, fn = fn} end
local function run(seconds)
  local stop = now + seconds
  while true do
    table.sort(timers, function(a,b) if a.at == b.at then return a.n < b.n end return a.at < b.at end)
    if not timers[1] or timers[1].at > stop then break end
    local t = table.remove(timers, 1) now = t.at t.fn()
  end
  now = stop
end

local store = {}
local function copy(v) if type(v) ~= "table" then return v end local o = {} for k,x in pairs(v) do o[k] = copy(x) end return o end
JSON = {encode = function(t) store[#store+1] = copy(t) return "json" .. #store end,
        decode = function(s) local i = tonumber((s or ""):match("^json(%d+)$")) assert(i, "bad json") return copy(store[i]) end}

local function vec(t) return {x = t.x or t[1], y = t.y or t[2], z = t.z or t[3]} end
local objects, hands, messages = {}, {White={},Red={},Blue={},Yellow={}}, {}
local looks = {White={},Red={},Blue={},Yellow={}}
local pointer = {}
local nguid = 0
local function guid() nguid = nguid + 1 return "g" .. nguid end

local function newCard(o)
  local c = {type = "Card", guid = o.guid or guid(), name = o.name or "", desc = o.desc or "",
             pos = vec(o.pos or {0,1,0}), rot = vec(o.rot or {0,0,180})}
  c.getGUID = function() return c.guid end
  c.menu = {}
  c.clearContextMenu = function() c.menu = {} end -- (piles get this too)
  c.addContextMenuItem = function(label, run) c.menu[#c.menu+1] = {label=label, run=run} end
  c.isSmoothMoving = function() return false end
  c.getBoundsNormalized = function() return {size = {x = 2.1, y = 0.03, z = 3.05}} end
  c.getName = function() return c.name end
  c.getDescription = function() return c.desc end
  c.getPosition = function() return c.pos end
  c.getRotation = function() return c.rot end
  c.setPositionSmooth = function(p) c.pos = vec(p) end
  c.setRotationSmooth = function(r) c.rot = vec(r) end
  c.deal = function(n, color, index) for i,o2 in ipairs(objects) do if o2 == c then table.remove(objects, i) break end end
    local into = index == 2 and looks or hands
    table.insert(into[color], {guid=c.guid, name=c.name, desc=c.desc, wide=c.wide, notes=c.notes, cid=c.cid, custom=c.custom}) end
  c.wide = o.wide
  c.notes, c.cid, c.custom = o.notes, o.cid, o.custom
  c.getData = function() local e = {} for k,v in pairs(c) do e[k] = v end
    return {Name = "Card", SidewaysCard = c.wide == true, Nickname = c.name, Description = c.desc, GMNotes = c.notes, GUID = c.guid,
            CardID = c.cid or 100, CustomDeck = c.custom or {["1"] = {FaceURL = "face " .. c.name, BackURL = "back"}}, Transform = {}} end
  c.destruct = function() for i,o2 in ipairs(objects) do if o2 == c then table.remove(objects, i) return end end end
  c.getLock = function() return c.locked == true end
  c.setLock = function(v) c.locked = v if v then c.was_locked = true end end
  c.setPosition = function(p) c.pos = vec(p) end
  c.setRotation = function(r) c.rot = vec(r) end
  return c
end
local newDeck
local function entry(c) return {guid=c.guid, name=c.name, desc=c.desc, wide=c.wide, notes=c.notes, cid=c.cid, custom=c.custom} end
local function remove(o) for i,o2 in ipairs(objects) do if o2 == o then table.remove(objects, i) break end end end
local function addPile(c)
  -- two cards make a pile: the higher one ends up on top
  c.putObject = function(other)
    local first, second = entry(c), entry(other)
    if other.pos.y > c.pos.y then first, second = second, first end
    if math.abs(c.rot.z or 0) < 90 then first, second = second, first end
    remove(c) remove(other)
    local d = newDeck({cards={first, second}, pos={c.pos.x, c.pos.y, c.pos.z}, rot={c.rot.x, c.rot.y, c.rot.z}})
    d.locked = c.locked
    objects[#objects+1] = d
    return d
  end
  return c
end
function newDeck(o)
  local d = newCard(o) d.type = "Deck" d.cards = o.cards
  d.getQuantity = function() return #d.cards end
  d.getData = function() local l = {} for i,c in ipairs(d.cards) do l[i] = {Name = "Card", SidewaysCard = c.wide == true, Nickname = c.name,
      Description = c.desc, GMNotes = c.notes, GUID = c.guid, CardID = c.cid or 100,
      CustomDeck = c.custom or {["1"] = {FaceURL = "face " .. tostring(c.name), BackURL = "back"}}, Transform = {}} end
    return {Nickname = d.name, ContainedObjects = l} end
  d.Container = {search = function() d.searched = (d.searched or 0) + 1 end}
  d.getObjects = function() local l = {} for i,c in ipairs(d.cards) do l[i] = {index=i-1, guid=c.guid, nickname=c.name, name=c.name, description=c.desc} end return l end
  d.takeObject = function(p)
    local at = p.index and p.index + 1 or 1
    if p.guid then for i,c in ipairs(d.cards) do if c.guid == p.guid then at = i end end end
    local c = table.remove(d.cards, at)
    local obj = addPile(newCard({guid=c.guid, name=c.name, desc=c.desc, wide=c.wide, notes=c.notes, cid=c.cid, custom=c.custom, pos=p.position, rot=p.rotation}))
    objects[#objects+1] = obj
    if #d.cards == 1 then -- like the game: a pile of one turns into a single card
      for i,o2 in ipairs(objects) do if o2 == d then table.remove(objects, i) break end end
      local last = d.cards[1]
      d.remainder = addPile(newCard({guid=last.guid, name=last.name, desc=last.desc, wide=last.wide, notes=last.notes, cid=last.cid, custom=last.custom, pos={d.pos.x, d.pos.y, d.pos.z}, rot={d.rot.x, d.rot.y, d.rot.z}}))
      objects[#objects+1] = d.remainder
    end
    if p.callback_function then p.callback_function(obj) end
    return obj
  end
  d.deal = function(n, color, index) local into = index == 2 and looks or hands
    for i=1,n do local c = table.remove(d.cards, 1) if c then table.insert(into[color], c) end end end
  d.shuffle = function() d.shuffled = (d.shuffled or 0) + 1 end
  d.putObject = function(card)
    remove(card)
    if card.type == "Deck" then for _,c in ipairs(card.cards) do table.insert(d.cards, c) end
    elseif math.abs(d.rot.z or 0) < 90 then
      if card.pos.y > d.pos.y then table.insert(d.cards, entry(card)) else table.insert(d.cards, 1, entry(card)) end
    elseif card.pos.y > d.pos.y then table.insert(d.cards, 1, entry(card))
    else table.insert(d.cards, entry(card)) end
    return d
  end
  return d
end

function getAllObjects() local l = {} for i,o in ipairs(objects) do l[i] = o end return l end
local handAt = {}
local function handObjects(color) -- cards in a hand, as objects
  local l = {}
  for _,h in ipairs(hands[color]) do
    local c = addPile(newCard({guid=h.guid, name=h.name, desc=h.desc, wide=h.wide, notes=h.notes, cid=h.cid, custom=h.custom}))
    local function leave() for i,e in ipairs(hands[color]) do if e.guid == c.guid then table.remove(hands[color], i) return true end end end
    c.destruct = function() leave() end
    if handAt[color] then local at = handAt[color].position c.pos = vec({at.x or at[1], at.y or at[2], at.z or at[3]}) end
    c.setPosition = function(p) if leave() then objects[#objects+1] = c end c.pos = vec(p) end
    l[#l+1] = c
  end
  return l
end
local lookAt, lookSpawns = {}, 0 -- the second hand areas the script makes
local function lookObjects(color) -- cards in one, as objects that leave it when moved
  local l = {}
  for i,h in ipairs(looks[color]) do
    local at = lookAt[color]
    local right = at.rotation[2] == 180 and -1 or 1
    local c = addPile(newCard({guid=h.guid, name=h.name, desc=h.desc, wide=h.wide, notes=h.notes, cid=h.cid, custom=h.custom,
                               pos={at.position[1] + right * (i - 3) * 2, at.position[2], at.position[3]}}))
    local function leave() for j,e in ipairs(looks[color]) do if e.guid == c.guid then table.remove(looks[color], j) return true end end end
    c.destruct = function() leave() remove(c) end
    c.setPosition = function(p) if leave() then objects[#objects+1] = c end c.pos = vec(p) end
    l[#l+1] = c
  end
  return l
end
function getObjectFromGUID(g) for _,o in ipairs(objects) do if o.guid == g then return o end end return nil end
function broadcastToColor(t, c) messages[#messages+1] = c .. ": " .. t end
function broadcastToAll(t) messages[#messages+1] = "all: " .. t end
Wait = {time = function(f, s) later(f, s) end, frames = function(f, n) later(f, (n or 1)/60) end,
        condition = function(f, cond) later(function() assert(cond() , "condition never true") f() end, 0.1) end}
local seated = {Blue = true}
-- where the game puts hand areas before any script runs (from a real save file)

for color, v in pairs({White={15.2,-20.1,0}, Red={-15.1,-20.1,0}, Green={-15.2,19.8,180}, Blue={15.5,19.8,180},
                       Yellow={-30.2,10.2,90}, Orange={-30.2,-8.8,90}, Purple={30.3,9.6,270}, Pink={30.1,-8.4,270}}) do
  handAt[color] = {position={v[1],4.8,v[2]}, rotation={0,v[3],0}, scale={11.8,7,4.7}}
end
Player = setmetatable({}, {__index = function(_, color)
  return {seated = seated[color] == true, setHandTransform = function(t) handAt[color] = t end,
          getPointerPosition = function() return pointer[color] end,
          getHandCount = function() return (handAt[color] and 1 or 0) + (lookAt[color] and 1 or 0) end,
          getHandObjects = function(index) return index == 2 and lookObjects(color) or handObjects(color) end} end})
local grades, asked = {}, {}
-- addresses containing a key of "refused" answer with that error, as the image relay or the server would
local refused, fetched = {}, {}
WebRequest = {get = function(url, fn) later(function()
  fetched[#fetched+1] = url
  for part, body in pairs(refused) do
    if url:find(part, 1, true) then fn({text = body, response_code = 400}) return end
  end
  local n = url:match("cardno=(.*)$")
  if n then n = n:gsub("%%(%x%x)", function(h) return string.char(tonumber(h,16)) end) asked[#asked+1] = n
    fn({text = grades[n] and JSON.encode({card = {grade = grades[n]}}) or "nope", response_code = 200})
  else fn({response_code = 200}) end
end, 0.3) end}

local spawned, casts = {}, 0
local function tile(pos, rotY, name)
  local t = {type = "Tile", guid = guid(), name = name, pos = vec(pos), rot = {x=0,y=rotY,z=0}, scale = {x=1,y=1,z=1},
             buttons = {}, inputs = {}, loading_custom = false, script = ""}
  local W0, D0 = 2.4, 1.4 -- unscaled size of a 2400x1400 tile
  t.getGUID = function() return t.guid end
  t.getName = function() return t.name end
  t.getLuaScript = function() return t.script end
  t.setLuaScript = function(v) t.script = v end
  t.getPosition = function() return t.pos end
  t.getRotation = function() return t.rot end
  t.setRotation = function(r) t.rot = vec(r) end
  t.getLock = function() return t.locked == true end
  t.setLock = function(v) t.locked = v end
  t.setSnapPoints = function(list) t.snaps = list end
  t.getScale = function() return t.scale end
  t.setScale = function(s) t.scale = vec(s) end
  t.getBoundsNormalized = function() return {size = {x = W0*t.scale.x, y = 0.1, z = D0*t.scale.z}} end
  t.getBounds = function() return {center = {y = t.pos.y}, size = {y = 0.1}} end
  t.setDecals = function(d) t.decals = d end
  local function turn(x, z, a) local r = math.rad(a) return x*math.cos(r) + z*math.sin(r), -x*math.sin(r) + z*math.cos(r) end
  t.positionToLocal = function(p) p = vec(p) local x,z = turn(p.x - t.pos.x, p.z - t.pos.z, -t.rot.y) return {x = x/t.scale.x, y = p.y - t.pos.y, z = z/t.scale.z} end
  t.positionToWorld = function(p) p = vec(p) local x,z = turn(p.x*t.scale.x, p.z*t.scale.z, t.rot.y) return {x = t.pos.x + x, y = t.pos.y + p.y, z = t.pos.z + z} end
  t.createButton = function(b) assert(not t.dead, "button on a replaced object") t.buttons[#t.buttons+1] = b end
  t.createInput = function(b) t.inputs[#t.inputs+1] = b end
  t.clearButtons = function() t.buttons = {} end
  t.getButtons = function()
    if #t.buttons == 0 then return nil end
    local l = {} for i,b in ipairs(t.buttons) do local c = {} for k,v in pairs(b) do c[k] = v end c.index = i - 1 l[i] = c end return l
  end
  t.editButton = function(b) local had = t.buttons[b.index+1] assert(had, "no such button")
    for k,v in pairs(b) do had[k] = v end end
  t.removeButton = function(i) assert(t.buttons[i+1], "no such button") table.remove(t.buttons, i+1) end
  t.clearInputs = function() t.inputs = {} end
  t.setCustomObject = function(c) t.image = c.image end
  t.reload = function()
    local n = tile(t.pos, t.rot.y, t.name) n.guid, n.scale, n.image = t.guid, t.scale, t.image
    for i,o in ipairs(objects) do if o == t then objects[i] = n end end
    t.dead = true return n
  end
  t.destruct = function() t.dead = true for i,o in ipairs(objects) do if o == t then table.remove(objects, i) break end end end
  return t
end

Physics = {cast = function() casts = casts + 1 return {{point = {x=0, y=0.96, z=0}}} end}
local copies = {}
local built = {}
function spawnObjectData(p)
  local d = p.data
  if d.Name == "HandTrigger" then
    local t = d.Transform
    lookSpawns = lookSpawns + 1
    lookAt[d.FogColor] = {position={t.posX, t.posY, t.posZ}, rotation={0, t.rotY, 0}, scale={t.scaleX, t.scaleY, t.scaleZ}}
    local zone = {type = "Hand"}
    zone.setValue = function(v) zone.value = v end
    later(function() p.callback_function(zone) end, 0.1)
    return zone
  end
  if (d.Name == "Card" and d.Nickname ~= "Over Shield") or d.ContainedObjects then -- cards put back together by "new game"
    built[#built+1] = d
    local function from(e) return {guid=e.GUID, name=e.Nickname, desc=e.Description, wide=e.SidewaysCard, notes=e.GMNotes,
                                   cid=e.CardID, custom=e.CustomDeck} end
    local o
    if d.ContainedObjects then
      local list = {} for i,e in ipairs(d.ContainedObjects) do list[i] = from(e) end
      o = newDeck({name=d.Nickname, desc=d.Description, cards=list, pos=p.position, rot=p.rotation})
    else
      local f = from(d) f.pos, f.rot = p.position, p.rotation
      o = addPile(newCard(f))
    end
    objects[#objects+1] = o
    if p.callback_function then later(function() p.callback_function(o) end, 0.2) end
    return o
  end
  if d.Nickname == "Over Shield" and not d.ContainedObjects then -- a card copy, not a tile
    local card = newCard({name=d.Nickname, desc=d.Description, pos=p.position, rot=p.rotation})
    objects[#objects+1] = card copies[#copies+1] = card
    if p.callback_function then later(function() p.callback_function(card) end, 0.2) end
    return card
  end
  spawned[#spawned+1] = d
  local t = tile({d.Transform.posX, d.Transform.posY, d.Transform.posZ}, d.Transform.rotY, d.Nickname)
  t.script = d.LuaScript or ""
  objects[#objects+1] = t
  later(function() p.callback_function(t) end, 0.1)
  return t
end

local function script()
  local env = setmetatable({}, {__index = _G})
  env._G = env
  assert(load(SRC, "global", "t", env))()
  return env
end

local failures = 0
local function ok(cond, what) if not cond then failures = failures + 1 print("FAIL: " .. what) else print("ok   " .. what) end end

-- a new table: the old block is still lying there, and the script goes into Global
local oldBlock = tile({0, 1.5, 3}, 0, "") oldBlock.type = "Block" oldBlock.script = "-- Vanguard table for up to 4 players."
objects = {oldBlock}
local env = script() env.onLoad("") run(5)
local function said(part) for _,m in ipairs(messages) do if m:find(part, 1, true) then return true end end return false end
ok(said("script is running") and said("table built"), "says it is running and that it built the table")
ok(oldBlock.dead, "the leftover block is removed")
ok(#spawned == 4, "4 mats")
local scripted = 0 for _,d in ipairs(spawned) do if d.LuaScript or d.LuaScriptState then scripted = scripted + 1 end end
ok(scripted == 0, "no mat gets a script of its own")

local mats = {}
local function current(color) for _,o in ipairs(objects) do if o.name == color .. " mat" then mats[color] = {t = o} end end end
for _,c in ipairs({"White","Red","Blue","Yellow"}) do current(c) end
local matTiles = {mats.White.t, mats.Red.t, mats.Blue.t, mats.Yellow.t}
local function clear() objects = {matTiles[1], matTiles[2], matTiles[3], matTiles[4]} end

local function overlapping(a, b)
  local function half(h) local turned = h.rotation[2] % 180 == 90
    return (turned and h.scale[3] or h.scale[1])/2, (turned and h.scale[1] or h.scale[3])/2 end
  local ax, az = half(a) local bx, bz = half(b)
  return math.abs(a.position[1]-b.position[1]) < ax+bx and math.abs(a.position[3]-b.position[3]) < az+bz
end
local clashes = {}
for _, mine in ipairs({"White","Red","Blue","Yellow"}) do
  for color, hand in pairs(handAt) do
    if color ~= mine and overlapping(handAt[mine], hand) then clashes[#clashes+1] = mine.."+"..color end
  end
end
ok(#clashes == 0, "no hand area lies on a player's hand area " .. table.concat(clashes, " "))
local function fire(name, ...) if env[name] then env[name](...) end end

do
  local every, wrong = {}, {}
  for color, hand in pairs(handAt) do every[#every+1] = {name = color .. " hand", at = hand} end
  for _, color in ipairs({"White","Red","Blue","Yellow"}) do
    local look = lookAt[color]
    if not look then wrong[#wrong+1] = color .. " has none"
    else
      every[#every+1] = {name = color .. " look", at = look}
      local hand = handAt[color]
      -- beside the hand, further from the middle, and wholly behind the mat
      if not (math.abs(look.position[1]) > math.abs(hand.position[1]) and math.abs(look.position[3]) - look.scale[3]/2 > 15.7
              and look.rotation[2] == hand.rotation[2]) then wrong[#wrong+1] = color end
    end
  end
  for i = 1, #every do for j = i + 1, #every do
    if overlapping(every[i].at, every[j].at) and (every[i].name:find("look") or every[j].name:find("look")) then
      wrong[#wrong+1] = every[i].name .. " on " .. every[j].name
    end
  end end
  ok(#wrong == 0 and lookSpawns == 4, "every mat has its own look area beside the hand, clear of the others " .. table.concat(wrong, ", "))
end

-- an old copy of the script left on an object is taken off when the table loads
do
  local keep = objects
  local stray = tile({0, 1.5, 6}, 0, "Old thing") stray.script = "-- Vanguard table for up to 4 players.\nlocal function newMat() end"
  local importer = tile({0, 1.5, 9}, 0, "Vanguard importer") importer.script = "-- deck importer"
  local first = tile({0, 1.5, 12}, 0, "") first.type = "Block" first.script = "-- Vanguard table"
  objects = {matTiles[1], matTiles[2], matTiles[3], matTiles[4], stray, importer, first}
  local before, spawns = #messages, #spawned
  local again = script() again.onLoad("") run(8)
  local told = table.concat(messages, " | ", before + 1)
  local reloaded for _,o in ipairs(objects) do if o.name == "Old thing" then reloaded = o end end
  ok(reloaded and reloaded ~= stray and reloaded.script == "" and first.dead, "old copies of the script are taken off")
  ok(importer.script == "-- deck importer" and not importer.dead, "the importer keeps its script")
  ok(told:find("Removed an old copy of the table script from: Old thing", 1, true) and told:find("(version 21)", 1, true),
     "it says which object had one, and which version is running")
  ok(#spawned == spawns, "the mats already there are used")
  objects = keep
end
-- the old script's buttons were on these tiles: the newest script builds its own on them again
env = script() env.onLoad("") run(8)
for _,c in ipairs({"White","Red","Blue","Yellow"}) do current(c) end
ok(lookSpawns == 4, "loading the table again makes no more look areas (" .. lookSpawns .. ")")

-- press a button the way a player does: by what it says
local function press(color, label, by)
  for _,b in ipairs(mats[color].t.buttons) do
    if b.label == label or b.label:find(label, 1, true) == 1 then
      assert(type(env[b.click_function]) == "function", "no function for " .. b.label)
      env[b.click_function](mats[color].t, by or color)
      return true
    end
  end
  return false
end
local m = setmetatable({}, {__index = function(_, handler)
  return function(_, by)
    local f = env["Blue_" .. handler]
    local shown = false
    for _,b in ipairs(mats.Blue.t.buttons) do if b.click_function == "Blue_" .. handler then shown = true end end
    assert(shown, "pressed a button that is not showing: " .. handler)
    f(mats.Blue.t, by)
  end
end})

local Z = {drop={1833,768,2057,1082}, deck={1833,408,2057,722}, ride={2113,408,2337,722}, vanguard={955,403,1445,727}, trigger={2046,98,2360,322},
  damage={312,408,626,1082}, tokens={1498,58,1696,372}, back_center={1088,768,1312,1082}, g={40,768,264,1082}, energy={40,408,264,722}}
local function px(color, o)
  local t = mats[color].t local w, d = 2.4, 1.4
  local l = t.positionToLocal(o.pos)
  return (0.5 - l.x/w)*2400, (l.z/d + 0.5)*1400
end
local function isIn(color, o, zone) local x,y = px(color,o) local z = Z[zone] return x>=z[1]-60 and x<=z[3]+60 and y>=z[2]-60 and y<=z[4]+60 end
local function inZone(color, zone) local l = {} for _,o in ipairs(objects) do if (o.type == "Card" or o.type == "Deck") and isIn(color,o,zone) then l[#l+1]=o end end return l end
local function labels(color) local l = {} for _,b in ipairs(mats[color].t.buttons) do if b.label ~= "" then l[#l+1] = b.label end end return table.concat(l, " | ") end

-- decks land where importer_object.lua puts them
local function importerPlace(color, slot)
  local h = handAt[color] local x, z = h.position[1], h.position[3]
  local len = math.sqrt(x*x+z*z) local fx, fz = -x/len, -z/len local rx, rz = fz, -fx
  local side = (slot-1.5)*3.2
  return {x + fx*7 + rx*side, 2.5, z + fz*7 + rz*side}
end
local function cards(prefix, n) local l = {} for i=1,n do l[i] = {guid=guid(), name=prefix..i, desc="Card number: "..prefix.."/"..i} end return l end
local function import(color)
  local ride = {
    {guid=guid(), name="Grade One", desc="Card number: R/1\nsomething"},
    {guid=guid(), name="Little Starter", desc="Card number: R/0\n[AUTO]:When this unit is rode upon, if you went second, draw a card."},
    {guid=guid(), name="Grade Two", desc="Card number: R/2"},
    {guid=guid(), name="Grade Three", desc="Card number: R/3"},
    {guid=guid(), name="Energy Generator", desc="Card number: E/1\nif you went second, energy charge 3"}}
  local piles = {
    newDeck({name="X - Main deck", cards=cards(color.."M",50), pos=importerPlace(color,0)}),
    newDeck({name="X - Ride deck", cards=ride, pos=importerPlace(color,1)}),
    newCard({name="Over Shield", desc="[VG_TOP_CARD]\nOver Shield (over ticket)\nCard number: T/2", pos=importerPlace(color,2)})}
  for _,p in ipairs(piles) do objects[#objects+1] = p fire("onObjectSpawn", p) run(0.35) end
  run(2)
  return piles[1], piles[2], piles[3]
end

for _,color in ipairs({"White","Red","Blue","Yellow"}) do
  clear() hands[color] = {}
  local main, ride, token = import(color)
  ok(isIn(color, main, "deck") and isIn(color, ride, "ride") and isIn(color, token, "tokens"), color .. ": imported piles go to deck, ride deck and token spot")
  ok(main.rot.z == 180 and ride.rot.z == 180 and token.rot.z == 0, color .. ": decks face down, token face up")
  local others = 0 for c,_ in pairs(mats) do if c ~= color then others = others + #inZone(c,"deck") + #inZone(c,"ride") end end
  ok(others == 0, color .. ": no other mat claims them")
end

-- a full start and turn on Blue
clear() hands.Blue = {}
local main, ride = import("Blue")
ok(labels("Blue") == "I GO FIRST | I GO SECOND | playmat", "start buttons: " .. labels("Blue"))
m.onGoSecond(nil, "Red") run(5)
ok(#hands.Blue == 0, "another seated player's mat can't be pressed")
seated.Red = true m.onGoSecond(nil, "Red") run(5) ok(#hands.Blue == 0, "still refused")
m.onGoSecond(nil, "Blue") env.Blue_onGoSecond(mats.Blue.t, "Blue") run(6)
ok(#hands.Blue == 5 and #main.cards == 45 and main.shuffled == 1, "double click draws 5 once, after a shuffle")
local v = inZone("Blue","vanguard")
ok(#v == 1 and v[1].name == "Little Starter" and v[1].rot.z == 180, "grade 0 placed face down on (V)")
ok(#ride.cards == 4, "4 left in ride deck")
ok(labels("Blue"):find("REDRAW") and labels("Blue"):find("KEEP HAND"), "redraw buttons")
m.onRedraw(nil, "Blue") run(3) ok(#hands.Blue == 5 and #main.cards == 45, "redraw with nothing set aside does nothing")
local out = {}
for i=1,2 do local h = table.remove(hands.Blue) local c = newCard({guid=h.guid,name=h.name,desc=h.desc,rot={0,180,0},
    pos=mats.Blue.t.positionToWorld({-(2203/2400-0.5)*2.4, 1, (210/1400-0.5)*1.4})}) objects[#objects+1]=c fire("onObjectDrop","Blue",c) out[i]=c end
ok(out[1].rot.z == 180, "set-aside card is hidden when dropped")
local before = {} for _,c in ipairs(out) do before[c.guid] = true end
m.onRedraw(nil, "Blue") run(5)
local same = 0 for _,c in ipairs(hands.Blue) do if before[c.guid] then same = same + 1 end end
ok(#hands.Blue == 5 and #main.cards == 45 and same == 0 and main.shuffled == 2, "redraw swaps 2, shuffles, deck still 45")
m.onStandUp(nil, "Blue") ok(v[1].rot.z == 0, "stand up flips the vanguard")
v[1].rot = vec({0, 270, 0}) -- rested
m.onStandDraw(nil, "Blue") run(3)
ok(#hands.Blue == 6 and v[1].rot.y == 180, "turn start stands units and draws 1")
ok(labels("Blue"):find("ENERGY 3"), "went second: energy 3 on turn 1")
m.onStandDraw(nil, "Blue") run(3) ok(labels("Blue"):find("ENERGY 6"), "energy 6 on turn 2")
m.onDrive(nil, "Blue") run(2)
ok(#inZone("Blue","trigger") == 1 and inZone("Blue","trigger")[1].rot.z == 0 and labels("Blue"):find("TO HAND"), "drive check reveals one card")
local first = inZone("Blue","trigger")[1].guid
local h0 = #hands.Blue
m.onDrive(nil, "Blue") run(2)
ok(#hands.Blue == h0+1 and #inZone("Blue","trigger") == 1 and inZone("Blue","trigger")[1].guid ~= first, "twin drive: first goes to hand, second revealed")
m.onPutAway(nil, "Blue") run(2) ok(#hands.Blue == h0+2 and #inZone("Blue","trigger") == 0 and not labels("Blue"):find("TO HAND"), "TO HAND")
for i=1,6 do m.onDamage(nil,"Blue") run(2) ok(labels("Blue"):find("TO DAMAGE"), "damage check "..i) m.onPutAway(nil,"Blue") run(2) end
local dm = inZone("Blue","damage")
ok(#dm == 6, "6 cards in damage zone (" .. #dm .. ")")
local spread = true for i=1,#dm do local x,y = px("Blue",dm[i]) if dm[i].rot.y ~= 90 then spread=false end for j=i+1,#dm do local _,y2 = px("Blue",dm[j]) if math.abs(y-y2) < 90 then spread = false end end end
ok(spread, "damage cards turned with their text box to the player's right, each in its own row")
ok(env.tryObjectEnterContainer(dm[1], dm[2]) == false, "damage cards don't merge")
ok(env.tryObjectEnterContainer(main, v[1]) == true, "other stacking still allowed")
do
  local t = mats.Blue.t
  local function at(x)
    local p = t.positionToWorld({-(x/2400-0.5)*2.4, 0, (565/1400-0.5)*1.4})
    return newCard({name="x"..x, desc="Card number: R/1", pos={p.x, t.pos.y + 4, p.z}})
  end
  local middle, side, onTop = at(1200), at(1306), at(1205)
  objects[#objects+1] = middle objects[#objects+1] = side objects[#objects+1] = onTop
  ok(env.tryObjectEnterContainer(middle, side) == false and env.tryObjectEnterContainer(side, middle) == false,
     "a Legion mate or arms card beside (V) doesn't merge into it")
  ok(env.tryObjectEnterContainer(middle, onTop) == true, "a card put right on the vanguard still joins it (ride)")
  for _ = 1, 3 do table.remove(objects) end
end
m.onEnergyDraw(nil,"Blue") run(2) ok(labels("Blue"):find("ENERGY 6"), "7: DRAW refuses at 6 energy")
m.onEnergyThree(nil,"Blue") local h1 = #hands.Blue m.onEnergyDraw(nil,"Blue") run(2) ok(#hands.Blue == h1+1 and labels("Blue"):find("ENERGY 2"), "7: DRAW at 9 leaves 2")
for i=1,12 do m.onEnergyPlus(nil,"Blue") end ok(labels("Blue"):find("ENERGY 10"), "energy stops at 10")
m.onDrive(nil,"Blue") run(2) local state = env.onSave()
for _,t in ipairs(matTiles) do t.buttons = {} end
local before = #spawned env = script() env.onLoad(state) run(5)
ok(#spawned == before, "loading a save builds nothing new")
ok(labels("Blue"):find("ENERGY 10") and labels("Blue"):find("TO HAND"), "energy and pending check survive save and load")
ok(isIn("Blue", ride, "ride") and isIn("Blue", main, "deck"), "loading a save moves nothing")
m.onReset(nil,"Blue") ok(labels("Blue"):find("sure%?"), "new game asks first") run(5) ok(labels("Blue"):find("new game"), "and forgets if ignored")
m.onReset(nil,"Blue") m.onReset(nil,"Blue") ok(labels("Blue"):find("I GO FIRST"), "second press resets")

-- the RIDE button: Energy Generator comes out, next grade goes on (V)
do
  clear() hands.Blue = {}
  local main, ride = import("Blue")
  grades = {["R/0"] = 0, ["R/1"] = 1, ["R/2"] = "Grade 2", ["R/3"] = 3}
  m.onGoFirst(nil,"Blue") run(8) m.onKeep(nil,"Blue") m.onStandUp(nil,"Blue") m.onStandDraw(nil,"Blue") run(3)
  local function onV() local top for _,o in ipairs(inZone("Blue","vanguard")) do if not top or o.pos.y >= top.pos.y then top = o end end return top end
  local function names(list) local n = {} for _,o in ipairs(list) do n[#n+1] = o.name end return table.concat(n, ",") end
  m.onRide(nil,"Blue") run(8)
  local eg = inZone("Blue","energy")
  ok(#eg == 1 and eg[1].name == "Energy Generator" and eg[1].rot.z == 0, "first ride: energy generator to ENERGY, face up (" .. names(eg) .. ")")
  local v = inZone("Blue","vanguard")
  ok(names(v):find("Grade One", 1, true) and not names(v):find("Grade Two", 1, true), "first ride takes grade 1 (" .. names(v) .. ")")
  -- the game would now stack the old vanguard under the new card
  for i = #objects, 1, -1 do if objects[i].name == "Little Starter" then table.remove(objects, i) end end
  local function shows(text) for _,b in ipairs(mats.Blue.t.buttons) do if b.label == text then return true end end return false end
  ok(shows("RIDE") and not shows("PERSONA RIDE"), "below grade 3 the button says RIDE")
  m.onRide(nil,"Blue") run(8)
  ok(names(inZone("Blue","vanguard")):find("Grade Two", 1, true), "second ride takes grade 2 (" .. names(inZone("Blue","vanguard")) .. ")")
  ok(#inZone("Blue","energy") == 1, "energy generator stays put")
  for i = #objects, 1, -1 do if objects[i].name == "Grade One" then table.remove(objects, i) end end
  m.onRide(nil,"Blue") run(8)
  ok(names(inZone("Blue","vanguard")):find("Grade Three", 1, true) and #inZone("Blue","ride") == 0, "last ride card (a single card) rides too")
  for i = #objects, 1, -1 do if objects[i].name == "Grade Two" then table.remove(objects, i) end end
  ok(shows("PERSONA RIDE") and not shows("RIDE"), "after grade 3 the RIDE button is PERSONA RIDE: " .. labels("Blue"))

  -- an effect puts grade 1 and 2 back into the ride deck: still PERSONA RIDE
  local t = mats.Blue.t
  local function place(px_, py_) local p = t.positionToWorld({-(px_/2400-0.5)*2.4, 0, (py_/1400-0.5)*1.4}) return {p.x, t.pos.y + 4, p.z} end
  local returned = newDeck({name="returned", cards={{guid=guid(), name="Grade One", desc="Card number: R/1"},
    {guid=guid(), name="Grade Two", desc="Card number: R/2"}}, pos=place(2225, 565)})
  objects[#objects+1] = returned fire("onObjectDrop", "Blue", returned) run(3)
  ok(shows("PERSONA RIDE"), "cards returned to the ride deck don't bring RIDE back")
  local three = onV()

  -- the vanguard really is lower again: the button goes back to RIDE
  for i = #objects, 1, -1 do if objects[i] == three then table.remove(objects, i) end end
  fire("onObjectDrop", "Blue", returned) run(3)
  ok(shows("PERSONA RIDE"), "an empty (V) for a moment changes nothing")
  local low = newCard({name="low", desc="Card number: R/2", pos=place(1200, 565), rot={0, t.rot.y, 0}})
  objects[#objects+1] = low fire("onObjectDrop", "Blue", low) run(3)
  ok(shows("RIDE") and not shows("PERSONA RIDE"), "a grade 2 on (V) brings RIDE back")

  -- a grade 3 dragged on by hand counts too, and a card the list doesn't know changes nothing
  table.remove(objects)
  local byhand = newCard({name="by hand", desc="Card number: R/3", pos=place(1200, 565), rot={0, t.rot.y, 0}})
  objects[#objects+1] = byhand fire("onObjectDrop", "Blue", byhand) run(3)
  ok(shows("PERSONA RIDE"), "a grade 3 ridden from hand switches the button")
  table.remove(objects)
  local odd = newCard({name="odd", desc="Card number: NOPE/1", pos=place(1200, 565), rot={0, t.rot.y, 0}})
  objects[#objects+1] = odd fire("onObjectDrop", "Blue", odd) run(3)
  local before = #asked
  fire("onObjectDrop", "Blue", odd) run(3) fire("onObjectDrop", "Blue", odd) run(3)
  ok(shows("PERSONA RIDE") and #asked == before, "an unknown card keeps the button, and is only looked up once")
  local function dropOnV(number)
    table.remove(objects)
    local card = newCard({name=number, desc="Card number: "..number, pos=place(1200, 565), rot={0, t.rot.y, 0}})
    objects[#objects+1] = card before = #asked
    fire("onObjectDrop", "Blue", card) run(3)
  end
  dropOnV("DZ-BT11/EX21")
  ok(#asked == before + 1 and asked[#asked] == "DZ-BT11/EX21", "a lettered number never takes the grade of the EN card with that number")
  dropOnV("DZ-BT11/001")
  ok(#asked == before + 2 and asked[#asked] == "DZ-BT11/001EN", "a plain booster number is also looked up as EN")
  table.remove(objects)
  local mate = newCard({name="mate", desc="Card number: R/1", pos=place(1315, 565), rot={0, t.rot.y, 0}})
  byhand = newCard({name="leader", desc="Card number: R/3", pos=place(1085, 565), rot={0, t.rot.y, 0}})
  mate.pos.y = byhand.pos.y + 0.1
  objects[#objects+1] = byhand objects[#objects+1] = mate fire("onObjectDrop", "Blue", mate) run(3)
  ok(shows("PERSONA RIDE"), "a low grade Legion mate beside the grade 3 keeps PERSONA RIDE")
  local half = 2.1 * 2400 / 26 / 2
  ok(math.abs(px("Blue", byhand) - (1200 - half)) < 2 and math.abs(px("Blue", mate) - (1200 + half)) < 2,
     "a Legion pair slides together until it touches")
  byhand.setPositionSmooth(place(1085, 565)) mate.setPositionSmooth(place(1315, 565))
  local core = newCard({name="core", desc="Card number: R/3", pos=place(1200, 565), rot={0, t.rot.y, 0}})
  objects[#objects+1] = core fire("onObjectDrop", "Blue", mate) run(3)
  ok(math.abs(px("Blue", byhand) - 1085) < 2 and math.abs(px("Blue", mate) - 1315) < 2,
     "with a card in the middle, the cards beside it (arms) are not moved")
  table.remove(objects)
  m.onReset(nil,"Blue") m.onReset(nil,"Blue")
  clear() hands.Blue = {} import("Blue")
  m.onGoFirst(nil,"Blue") run(8) m.onKeep(nil,"Blue") m.onStandUp(nil,"Blue") m.onStandDraw(nil,"Blue") run(3)
  ok(shows("RIDE") and not shows("PERSONA RIDE"), "a new game starts with RIDE again")
  local held = #hands.Blue
  m.onStandDraw(nil,"Blue") m.onStandDraw(nil,"Blue") m.onDrive(nil,"Blue") run(3)
  ok(#hands.Blue == held + 1 and #inZone("Blue","trigger") == 1,
     "DRIVE CHECK works right after STAND + DRAW, and a double STAND + DRAW still draws once")
  m.onPutAway(nil,"Blue") run(2)
  local function damaged() return inZone("Blue","damage") end
  local had = #damaged()
  local drive = mats.Blue.t.buttons[3]
  for _ = 1, 3 do m.onDamage(nil,"Blue") run(0.5) end
  run(2)
  local rows = {}
  for _,o in ipairs(damaged()) do local _,y = px("Blue", o) rows[math.floor((y - 530) / 98 + 0.5)] = true end
  local distinct = 0 for _ in pairs(rows) do distinct = distinct + 1 end
  ok(#damaged() == had + 2 and #inZone("Blue","trigger") == 1 and distinct == #damaged(),
     "damage checks half a second apart all count, each in its own row (" .. #damaged() .. ")")
  ok(mats.Blue.t.buttons[3] == drive, "buttons that don't change are left where they are")
  m.onReset(nil,"Blue") m.onReset(nil,"Blue")
end

-- cards printed sideways take half a turn (Blue's mat faces 180, so that shows as 0)
do
  local function eg() return inZone("Blue","energy")[1] end
  clear() hands.Blue = {}
  local main, ride = import("Blue")
  for _,c in ipairs(ride.cards) do if c.name == "Energy Generator" then c.wide = true end end
  m.onGoFirst(nil,"Blue") run(8) m.onKeep(nil,"Blue") m.onStandUp(nil,"Blue") m.onStandDraw(nil,"Blue") run(3)
  m.onRide(nil,"Blue") run(8)
  ok(eg() and eg().rot.y == 0 and eg().rot.z == 0, "a sideways Energy Generator is turned to match the damage cards")
  m.onReset(nil,"Blue") m.onReset(nil,"Blue")

  clear() hands.Blue = {}
  local plain = newCard({name="X - Crest", desc="Card number: C/1", pos=importerPlace("Blue",3)})
  local wide = newCard({name="Energy Generator - Crest", desc="Card number: E/1", wide=true, pos=importerPlace("Blue",2)})
  import("Blue")
  objects[#objects+1] = wide fire("onObjectSpawn", wide) run(3)
  ok(wide.rot.y == 0 and wide.rot.z == 0, "a sideways crest is turned too")
  clear() import("Blue")
  objects[#objects+1] = plain fire("onObjectSpawn", plain) run(3)
  ok(plain.rot.y == 180, "an upright crest stays upright")
end

-- some sites list the Energy Generator as a crest instead of in the ride deck
clear() hands.Blue = {}
main, ride = import("Blue")
for i = #ride.cards, 1, -1 do if ride.cards[i].name == "Energy Generator" then table.remove(ride.cards, i) end end
local crest = newCard({name="Energy Generator - Crest", desc="Card number: E/1", pos=importerPlace("Blue",3)})
objects[#objects+1] = crest fire("onObjectSpawn", crest) run(3)
m.onGoSecond(nil,"Blue") run(6) m.onKeep(nil,"Blue") m.onStandUp(nil,"Blue") m.onStandDraw(nil,"Blue") run(3)
ok(labels("Blue"):find("ENERGY 3"), "energy generator listed as a crest still charges energy")
m.onReset(nil,"Blue") m.onReset(nil,"Blue")

-- going first, starter found by asking the official card list
clear() hands.Blue = {}
main, ride = import("Blue")
for _,c in ipairs(ride.cards) do if c.name == "Little Starter" then c.desc = "Card number: R/0\nno text" end end
grades = {["R/1"] = 1, ["R/0"] = 0, ["R/2"] = 2, ["R/3"] = 3}
m.onGoFirst(nil,"Blue") run(8)
v = inZone("Blue","vanguard")
ok(#v == 1 and v[1].name == "Little Starter", "starter found from the card list (" .. table.concat(asked, ",") .. ")")
m.onKeep(nil,"Blue") m.onStandUp(nil,"Blue") m.onStandDraw(nil,"Blue") run(3) ok(labels("Blue"):find("ENERGY 0") and v[1].rot.z == 0, "going first: no energy on turn 1, vanguard stood up")
m.onStandDraw(nil,"Blue") run(3) ok(labels("Blue"):find("ENERGY 3"), "energy 3 on turn 2")
do
  local before = #asked
  press("Blue", "RIDE") run(5)
  local rode = false
  for _,o in ipairs(inZone("Blue","vanguard")) do
    if o.name == "Grade One" or (o.type == "Deck" and o.cards[#o.cards].name == "Grade One") then rode = true end
  end
  ok(rode and #asked == before, "grades are looked up ahead of time, so RIDE asks the card list nothing (" .. (#asked - before) .. ")")
end
clear() hands.Blue = {} m.onReset(nil,"Blue") m.onReset(nil,"Blue") m.onGoFirst(nil,"Blue") run(5)
ok(#hands.Blue == 0 and messages[#messages]:find("Import your deck"), "no deck: says so")
clear() main, ride = import("Blue") for _,c in ipairs(ride.cards) do c.desc = "" end
m.onGoFirst(nil,"Blue") run(12) local told = false for _,t in ipairs(messages) do if t:find("couldn't tell") then told = true end end
ok(told and #hands.Blue == 5, "unknown starter: asks the player, still draws 5")

run(60) clear()
local pasted = newCard({name="Over Shield", desc="[VG_TOP_CARD]\nOver Shield (over ticket)\nCard number: T/2", pos=mats.Blue.t.positionToWorld({0,1,0.1})})
local where = {pasted.pos.x, pasted.pos.z} objects[#objects+1] = pasted fire("onObjectSpawn", pasted) run(3)
ok(pasted.pos.x == where[1] and pasted.pos.z == where[2], "a copied token stays where it was pasted")

-- every button works and sits on the strip without overlapping
local bad = {}
local function layout()
  local rows = {}
  for _,b in ipairs(mats.Blue.t.buttons) do
    if type(env[b.click_function]) ~= "function" then bad[#bad+1] = "no function " .. b.click_function end
    local x = (b.position[1]/2.4 + 0.5)*2400 local y = (b.position[3]/1.4 + 0.5)*1400
    local half = b.width * b.scale[1] / 500 / 2 / 2.4 * 2400
    local hh = b.height * b.scale[1] / 500 / 2 / 1.4 * 1400
    local onEnergy = x - half >= 40 and x + half <= 264 and y - hh >= 405 and y + hh <= 740
    local onG = x - half >= 40 and x + half <= 264 and y - hh >= 768 and y + hh <= 1082
    local overV = x - half >= 955 and x + half <= 1445 and y - hh >= 335 and y + hh <= 410
    if not onEnergy and not onG and not overV and (y - hh < 1120 or y + hh > 1400 or x - half < 0 or x + half > 2400) then bad[#bad+1] = b.label .. " off the strip" end
    for _,o in ipairs(rows) do if math.abs(o.y - y) < o.hh + hh and math.abs(o.x - x) < o.half + half then bad[#bad+1] = b.label .. " overlaps " .. o.l end end
    rows[#rows+1] = {x=x,y=y,half=half,hh=hh,l=b.label}
  end
end
m.onReset(nil,"Blue") m.onReset(nil,"Blue") layout() m.onPlaymat(nil,"Blue") layout() ok(#mats.Blue.t.inputs == 1, "playmat box opens") m.onBack(nil,"Blue")
clear() import("Blue") m.onGoFirst(nil,"Blue") layout() run(5) m.onKeep(nil,"Blue") layout() m.onStandUp(nil,"Blue") layout() m.onDamage(nil,"Blue") run(2) layout()
ok(#bad == 0, "button layout " .. table.concat(bad, "; "))
-- the turn row reads in turn order, and the energy buttons are on the ENERGY zone
do
  local at = {}
  for _,b in ipairs(mats.Blue.t.buttons) do at[b.label] = {x = (b.position[1]/2.4 + 0.5)*2400, y = (b.position[3]/1.4 + 0.5)*1400} end
  ok(at["STAND + DRAW"] and at["RIDE"] and at["STAND + DRAW"].x < at["RIDE"].x and at["RIDE"].x < at["DRIVE CHECK"].x
     and at["DRIVE CHECK"].x < at["DAMAGE CHECK"].x, "stand and draw comes first, then ride, then the checks")
  local on = 0
  for _,label in ipairs({"-1", "+1", "+3", "7: DRAW"}) do
    local b = at[label] if b and b.x > 40 and b.x < 264 and b.y > 408 and b.y < 722 then on = on + 1 end
  end
  ok(on == 4, "the energy buttons are on the ENERGY zone")
end
-- Persona Ride, Stride, soul
do
  local Z2 = {front_left={698,408,922,722}, front_right={1478,408,1702,722}}
  Z.front_left, Z.front_right = Z2.front_left, Z2.front_right
  clear() hands.Blue = {} m.onReset(nil,"Blue") m.onReset(nil,"Blue")
  local main = import("Blue")
  m.onGoFirst(nil,"Blue") run(8) m.onKeep(nil,"Blue") m.onStandUp(nil,"Blue") m.onStandDraw(nil,"Blue") run(3)
  local function blocks(name, zone) local n = 0 for _,o in ipairs(objects) do if o.name == name and isIn("Blue", o, zone) then n = n + 1 end end return n end
  local function label(text) for _,b in ipairs(mats.Blue.t.buttons) do if b.label == text then return true end end return false end
  local function top(o) return o.type == "Deck" and o.cards[#o.cards].name or o.name end

  do
    for _,o in ipairs(inZone("Blue","vanguard")) do remove(o) end
    local mat = mats.Blue.t
    local p = mat.positionToWorld({-(1200/2400-0.5)*2.4, 0, (565/1400-0.5)*1.4})
    grades["R/3"] = 3
    local three = addPile(newCard({name="Grade Three", desc="Card number: R/3", pos={p.x, mat.pos.y + 0.2, p.z}, rot={0, mat.rot.y, 0}}))
    objects[#objects+1] = three fire("onObjectDrop", "Blue", three) run(3)
  end
  local held = #hands.Blue
  press("Blue", "PERSONA RIDE") run(4)
  ok(#hands.Blue == held + 1, "persona ride draws 1")
  ok(blocks("+10000 power", "vanguard") == 1 and blocks("+10000 power", "front_left") == 1
     and blocks("+10000 power", "front_right") == 1, "persona ride puts +10000 on the whole front row")
  press("Blue", "clear")

  -- soul charge puts the top card UNDER the vanguard
  local unit = inZone("Blue","vanguard")[1]
  local name, home, left = top(unit), {x=unit.pos.x, z=unit.pos.z}, #main.cards
  local nextCard = main.cards[1].name
  ok(label("SOUL 0"), "no soul yet")
  fire("onObjectSpawn", unit)
  unit.menu[1].run("Blue") run(2)
  ok(said("That is your vanguard") and label("SOUL 0") and not unit.locked, "the vanguard can't be sent under itself")
  -- a mate or arms card beside a vanguard with no soul, found first: it must not get the soul
  local mat = mats.Blue.t
  local p = mat.positionToWorld({-(1315/2400-0.5)*2.4, 0, (565/1400-0.5)*1.4})
  local beside = addPile(newCard({name="arms", desc="Card number: A/1", pos={p.x, mat.pos.y + 0.9, p.z}, rot={0, mat.rot.y, 0}}))
  local others = objects
  objects = {beside} for _,o in ipairs(others) do objects[#objects+1] = o end
  press("Blue", "SOUL CHARGE") run(4)
  ok(beside.type == "Card" and getObjectFromGUID(beside.guid) == beside, "soul goes under the vanguard, not the card beside it")
  remove(beside)
  local v = inZone("Blue","vanguard")
  ok(#v == 1 and v[1].type == "Deck" and #v[1].cards == 2 and top(v[1]) == name and v[1].cards[1].name == nextCard
     and #main.cards == left - 1, "soul charge tucks the deck's top card under the vanguard")
  ok(not v[1].locked and math.abs(v[1].pos.x - home.x) < 0.1 and math.abs(v[1].pos.z - home.z) < 0.1,
     "the vanguard is back in place and unlocked")
  ok(label("SOUL 1"), "soul count shows 1: " .. labels("Blue"))
  do -- blasting the only soul card leaves the vanguard, as a single card, where it was
    local item
    for _,i in ipairs(inZone("Blue","vanguard")[1].menu) do if i.label:find("^Soul Blast: ") then item = i end end
    item.run("Blue") run(3)
    local now = inZone("Blue","vanguard")
    ok(#now == 1 and now[1].type == "Card" and now[1].name == name and math.abs(now[1].pos.x - home.x) < 0.1
       and label("SOUL 0"), "soul blasting the last soul card leaves the vanguard on (V): " .. labels("Blue"))
    press("Blue", "SOUL CHARGE") run(4)
    ok(label("SOUL 1"), "and soul charge works again")
  end
  press("Blue", "SOUL CHARGE") run(4)
  v = inZone("Blue","vanguard")
  ok(#v == 1 and #v[1].cards == 3 and top(v[1]) == name and label("SOUL 2"), "soul 2, same vanguard on top")

  -- cards moved by hand are counted too
  table.insert(v[1].cards, 1, {guid=guid(), name="extra", desc=""})
  fire("onObjectEnterContainer", v[1]) run(2)
  ok(label("SOUL 3"), "the count follows cards moved by hand")

  do -- "Send to soul" in a card's right-click menu
    local function right(card, color)
      fire("onObjectLeaveContainer", main, card) fire("onObjectSpawn", card)
      local found = {}
      for _,item in ipairs(card.menu) do if item.label == "Send to soul" then found[#found+1] = item end end
      assert(#found == 1, "a card should have the entry exactly once, not " .. #found)
      found[1].run(color)
    end
    local function on(x, y, name)
      local q = mats.Blue.t.positionToWorld({-(x/2400-0.5)*2.4, 0, (y/1400-0.5)*1.4})
      return addPile(newCard({name=name, desc="Card number: A/2", pos={q.x, mats.Blue.t.pos.y + 0.3, q.z}, rot={0, mats.Blue.t.rot.y + 90, 0}}))
    end
    local held, was = #hands.Blue, seated.Blue
    ok(held >= 2, "there are two cards in hand to send")
    local two = handObjects("Blue")
    local a, b = two[1], two[2]
    right(a, "Blue") right(b, "Blue") right(b, "Blue") run(5)
    v = inZone("Blue","vanguard")
    ok(#v == 1 and #v[1].cards == 6 and top(v[1]) == name and #hands.Blue == held - 2 and label("SOUL 5"),
       "two hand cards sent one after the other both go under the vanguard: " .. #v[1].cards)
    ok(not v[1].locked and math.abs(v[1].pos.x - home.x) < 0.1, "and the vanguard is back in place")
    local lying = on(1945, 925, "in the drop")
    objects[#objects+1] = lying
    seated.Blue = nil right(lying, "White") run(5)
    v = inZone("Blue","vanguard")
    ok(#v[1].cards == 7 and label("SOUL 6"), "a card on a mat goes to that mat's soul (testing alone)")
    local theirs = on(1945, 925, "not yours")
    objects[#objects+1] = theirs
    seated.Blue = true right(theirs, "Red") run(5) seated.Blue = was
    ok(getObjectFromGUID(theirs.guid) == theirs and label("SOUL 6"), "another seated player can't move my cards")
    remove(theirs)
    -- back to the three soul the checks below expect
    while #v[1].cards > 4 do table.remove(v[1].cards, 1) end
    fire("onObjectEnterContainer", v[1]) run(2)
    ok(label("SOUL 3"), "and the count follows")

    -- right-click the vanguard: one Soul Blast line for each card in the soul
    local pile = v[1]
    local function lines() local l = {} for _,item in ipairs(pile.menu) do if item.label:find("^Soul Blast: ") then l[#l+1] = item end end return l end
    local function soulNames() local n = {} for i = 1, #pile.cards - 1 do n[pile.cards[i].name] = (n[pile.cards[i].name] or 0) + 1 end return n end
    local listed, total = lines(), 0
    for _,item in ipairs(listed) do
      local card, many = item.label:match("^Soul Blast: (.-) %(x(%d+)%)$")
      card = card or item.label:sub(13)
      assert(soulNames()[card] == tonumber(many or 1), "the line must match the soul: " .. item.label)
      total = total + tonumber(many or 1)
    end
    ok(total == 3, "the vanguard's menu lists the three soul cards, not the vanguard: " .. total)
    local chosen = listed[#listed]
    local wanted = chosen.label:sub(13):gsub(" %(x%d+%)$", "")
    local function inDrop() local n = 0 for _,o in ipairs(inZone("Blue","drop")) do
      for _,c in ipairs(o.type == "Deck" and o.cards or {o}) do if c.name == wanted then n = n + 1 end end end return n end
    local had = inDrop()
    seated.Blue = true chosen.run("Red") run(3) seated.Blue = was
    ok(#pile.cards == 4, "another seated player can't soul blast for me")
    chosen.run("Blue") run(3)
    ok(#pile.cards == 3 and top(pile) == name and inDrop() == had + 1 and label("SOUL 2"),
       "soul blast sends the chosen card to DROP and the vanguard stays: " .. labels("Blue"))
    total = 0 for _,item in ipairs(lines()) do total = total + tonumber(item.label:match("%(x(%d+)%)$") or 1) end
    ok(total == 2, "and the lines follow: " .. total)
    table.insert(pile.cards, 1, {guid=guid(), name="extra", desc=""}) -- back to three
    fire("onObjectEnterContainer", pile) run(2)
    ok(label("SOUL 3"), "three soul again")
  end

  do
    local at
    for _,b in ipairs(mats.Blue.t.buttons) do if b.label == "STRIDE" then at = {x = (b.position[1]/2.4 + 0.5)*2400, y = (b.position[3]/1.4 + 0.5)*1400} end end
    ok(at and at.x > 40 and at.x < 264 and at.y - 43 > 1082, "STRIDE sits below the G ZONE, where the G deck can't cover it")
  end

  -- stride: with no G units there is only a message
  local said = #messages
  press("Blue", "STRIDE") run(2)
  ok(table.concat(messages, " ", said + 1):find("no G units", 1, true) and label("STRIDE"), "no G units, no stride")

  local t = mats.Blue.t
  local function place(px_, py_) local p = t.positionToWorld({-(px_/2400-0.5)*2.4, 0, (py_/1400-0.5)*1.4}) return {p.x, t.pos.y + 4, p.z} end
  local function gdeck()
    local list = {} for i = 1, 3 do list[i] = {guid=guid(), name="G unit "..i, desc="Card number: G/"..i} end
    local g = newDeck({name="X - G deck", cards=list, pos=place(152, 925), rot={0, t.rot.y, 180}})
    g.pos.y = t.pos.y + 0.2 objects[#objects+1] = g return g
  end
  local g = gdeck()
  press("Blue", "STRIDE") run(2)
  ok(g.searched == 1 and label("END STRIDE"), "stride opens the G zone to pick from")
  -- drag a G unit onto (V): it turns face up, then the game stacks it on the vanguard
  v = inZone("Blue","vanguard")[1]
  local pick = g.takeObject({position=place(1200, 565), rotation={0, t.rot.y, 180}})
  fire("onObjectDrop", "Blue", pick) run(1)
  ok(pick.rot.z == 0, "the G unit lands face up")
  local stack = v.putObject(pick)
  fire("onObjectEnterContainer", stack) run(2)
  ok(top(stack) == "G unit 1" and label("SOUL 3"), "the heart under a G unit is not counted as soul: " .. labels("Blue"))
  do
    local n = 0
    for _,item in ipairs(stack.menu) do
      assert(not item.label:find("G unit 1", 1, true) and not item.label:find(name, 1, true) or item.label:find("(x", 1, true), "G unit and heart are not listed: " .. item.label)
      n = n + tonumber(item.label:match("%(x(%d+)%)$") or 1)
    end
    ok(n == 3, "under a G unit the menu lists the soul only, not the heart: " .. n)
  end
  press("Blue", "END STRIDE") run(3)
  v = inZone("Blue","vanguard")
  local back = 0 for _,o in ipairs(inZone("Blue","g")) do
    if o.type == "Deck" then for _,c in ipairs(o.cards) do if c.name == "G unit 1" then back = back + 1 end end
    elseif o.name == "G unit 1" then back = back + 1 end end
  ok(#v == 1 and top(v[1]) == name and back == 1 and label("STRIDE"), "end stride sends only the G unit back")
  ok(label("SOUL 3"), "soul is unchanged after the stride")

  -- not yet stacked on the vanguard, and forgotten until the next turn
  for _,o in ipairs(inZone("Blue","g")) do remove(o) end
  g = gdeck()
  press("Blue", "STRIDE") run(2)
  pick = g.takeObject({position=place(1200, 565), rotation={0, t.rot.y, 0}})
  press("Blue", "STAND + DRAW") run(3)
  ok(isIn("Blue", pick, "g") and pick.rot.z == 0 and label("STRIDE"), "a forgotten stride ends at the next turn")

  -- cards are held while a new playmat loads, then let go
  for _,o in ipairs(objects) do o.was_locked = false end
  press("Blue", "playmat") env.Blue_onTyped(mats.Blue.t, "Blue", "https://example.com/c.png", false)
  press("Blue", "SET PLAYMAT") run(6)
  for _,o in ipairs(objects) do if o.name == "Blue mat" then mats.Blue.t = o matTiles[3] = o end end
  local onMat, stuck, heldCards = 0, 0, 0
  for _,o in ipairs(objects) do if o.type == "Card" or o.type == "Deck" then
    onMat = onMat + 1 if o.was_locked then heldCards = heldCards + 1 end if o.locked then stuck = stuck + 1 end end end
  ok(onMat > 3 and heldCards >= 3 and stuck == 0, "playmat change holds the cards and lets them go (" .. heldCards .. ", " .. stuck .. ")")
  ok(#bad == 0, "button layout " .. table.concat(bad, "; "))
  layout()
  ok(#bad == 0, "button layout with the new buttons " .. table.concat(bad, "; "))
end
-- over triggers are removed from the game
do
  Z.removed = {1696,98,2010,322} Z.tokens = {1498,58,1696,372}
  local OT = "[Over] text\n(New Over Trigger rule from Jan 22, 2027: ...)"
  local function label(text) for _,b in ipairs(mats.Blue.t.buttons) do if b.label == text then return true end end return false end
  local function turnOne()
    clear() hands.Blue = {}
    if label("new game") then m.onReset(nil,"Blue") m.onReset(nil,"Blue") end
    local main, _, token = import("Blue")
    m.onGoFirst(nil,"Blue") run(8) m.onKeep(nil,"Blue") m.onStandUp(nil,"Blue") m.onStandDraw(nil,"Blue") run(3)
    return main, token
  end
  local function zoneNames(zone) local n = {} for _,o in ipairs(inZone("Blue", zone)) do
    if o.type == "Deck" then for _,c in ipairs(o.cards) do n[#n+1] = c.name end else n[#n+1] = o.name end end
    return table.concat(n, ",") end

  local main = turnOne()
  main.cards[1].name, main.cards[1].desc = "OT", OT
  local held = #hands.Blue
  press("Blue", "DRIVE CHECK") run(3)
  ok(label("REMOVE + DRAW") and not label("TO HAND"), "an over trigger offers REMOVE + DRAW: " .. labels("Blue"))
  press("Blue", "REMOVE + DRAW") run(4)
  ok(zoneNames("removed") == "OT" and #hands.Blue == held + 1 and #copies == 0,
     "drive check: the over trigger is removed and you draw 1 (" .. zoneNames("removed") .. ")")
  local got = false for _,c in ipairs(hands.Blue) do if c.name == "OT" then got = true end end
  ok(not got, "it never reaches the hand")

  main = turnOne()
  main.cards[1].name, main.cards[1].desc = "OT", OT
  held = #hands.Blue
  press("Blue", "DAMAGE CHECK") run(3)
  press("Blue", "DAMAGE CHECK") run(4) -- the next check puts the last one away
  ok(zoneNames("removed") == "OT" and zoneNames("damage") == "", "damage check: it is removed, not added to damage")
  ok(#copies == 1 and #hands.Blue == held + 2, "and you get a card and an Over Shield (" .. #hands.Blue - held .. ")")
  local shield = false for _,c in ipairs(hands.Blue) do if c.name == "Over Shield" then shield = true end end
  ok(shield and zoneNames("tokens"):find("Over Shield", 1, true), "the token pile keeps its own ticket")
  ok(label("TO DAMAGE"), "an ordinary card still goes to damage")
end
-- a grade written on the card needs no web request (Japanese-only cards aren't on the official list)
do
  clear() hands.Blue = {}
  if (function() for _,b in ipairs(mats.Blue.t.buttons) do if b.label == "new game" then return true end end end)() then
    m.onReset(nil,"Blue") m.onReset(nil,"Blue") end
  local main, ride = import("Blue")
  local asked = 0
  local real = WebRequest.get
  WebRequest.get = function(url, cb) asked = asked + 1 return real(url, cb) end
  for i, c in ipairs(ride.cards) do
    c.desc = "Card number: DZ-SS19/00" .. i .. "\nGrade: " .. (i - 1) .. "\n\n[AUTO]: ..."
  end
  m.onGoFirst(nil,"Blue") run(8) m.onKeep(nil,"Blue") m.onStandUp(nil,"Blue") m.onStandDraw(nil,"Blue") run(3)
  local v = inZone("Blue","vanguard")
  ok(#v == 1 and v[1].desc:find("Grade: 0", 1, true), "the grade 0 starts on (V)")
  press("Blue", "RIDE") run(5)
  local top = false
  for _,o in ipairs(inZone("Blue","vanguard")) do
    if o.type == "Card" and o.desc:find("Grade: 1", 1, true) then top = true end
    if o.type == "Deck" and o.cards[#o.cards].desc:find("Grade: 1", 1, true) then top = true end
  end
  ok(top and asked == 0, "RIDE goes to grade 1 without asking the web (" .. asked .. ")")
  WebRequest.get = real
  m.onReset(nil,"Blue") m.onReset(nil,"Blue")
end
-- guards: drag one to DROP and the rest follow
do
  Z.guard = {903,83,1498,348} Z.drop = {1833,768,2057,1082} Z.removed = {1696,98,2010,322}
  clear() hands.Blue = {}
  local mat = mats.Blue.t
  local function at(px, py, lift)
    local p = mat.positionToWorld({-(px/2400-0.5)*2.4, 0, (py/1400-0.5)*1.4})
    return {p.x, mat.pos.y + (lift or 0.2), p.z} end
  local function put(name, desc, px, py, lift)
    local c = addPile(newCard({name=name, desc=desc or "Card number: X/1", pos=at(px, py, lift), rot={0, mat.rot.y, 0}}))
    objects[#objects+1] = c return c end
  local function names(zone) local n = {} for _,o in ipairs(inZone("Blue", zone)) do
    if o.type == "Deck" then for _,c in ipairs(o.cards) do n[#n+1] = c.name end else n[#n+1] = o.name end end
    table.sort(n) return table.concat(n, ",") end
  local function drag(obj, px, py)
    fire("onObjectPickUp", "Blue", obj)
    local to = at(px, py, 1) obj.pos = {x=to[1], y=to[2], z=to[3]}
    fire("onObjectDrop", "Blue", obj) run(2) end

  local first = put("plain", nil, 1050, 210)
  put("second", nil, 1200, 210)
  put("sentinel", "[CONT]:Sentinel (You may only have up to four...)", 1350, 210)
  put("shield", "[VG_TOP_CARD]\nOver Shield (over ticket)\nCard number: VL-SS01/T02", 1420, 250)
  -- two guards that ended up in one little pile, one of them an over trigger
  local low = put("under", nil, 980, 210)
  low.putObject(put("ot", "x\n(New Over Trigger rule from Jan 22, 2027: ...)", 980, 210, 0.4))
  put("bystander", nil, 1975, 565) -- a card that was never guarding
  drag(first, 1945, 925)
  ok(names("drop") == "plain,second,under", "guards follow the one dragged to DROP: " .. names("drop"))
  ok(names("removed") == "ot,sentinel,shield", "sentinel, over trigger and ticket are removed: " .. names("removed"))
  ok(names("guard") == "" and names("deck") == "bystander", "nothing is left guarding, other cards stay")
  local sideways = (mat.rot.y + 270) % 360
  local all = true for _,o in ipairs(inZone("Blue","removed")) do if math.abs(o.rot.y % 360 - sideways) > 1 or o.rot.z ~= 0 then all = false end end
  ok(all, "removed cards lie sideways, face up")
  local upright = true for _,o in ipairs(inZone("Blue","drop")) do if math.abs(o.rot.y % 360 - mat.rot.y % 360) > 1 then upright = false end end
  ok(upright, "dropped guards stay upright")

  clear()
  local a = put("a", nil, 1100, 210)
  put("b", nil, 1300, 210)
  drag(a, 1945, 565) -- somewhere that isn't DROP
  ok(names("guard") == "b", "dragging a guard elsewhere leaves the rest alone")
  drag(a, 1945, 925) -- it isn't a guard any more
  ok(names("guard") == "b", "a card from elsewhere doesn't clear the guards")
  clear()
end
-- "new game" puts every card back in the pile it came from
do
  Z.deck = {1833,408,2057,722} Z.ride = {2113,408,2337,722}
  clear() hands.Blue = {}
  local mat = mats.Blue.t
  local function at(px, py) local p = mat.positionToWorld({-(px/2400-0.5)*2.4, 0, (py/1400-0.5)*1.4})
    return {p.x, mat.pos.y + 0.2, p.z} end
  local function label(text) for _,b in ipairs(mat.buttons) do if b.label == text then return true end end return false end
  if label("new game") then m.onReset(nil,"Blue") m.onReset(nil,"Blue") run(2) end
  clear() hands.Blue = {}
  local main, ride, ticket = import("Blue")
  for _,c in ipairs(main.cards) do c.notes = "vg-pile:X - Main deck" end
  for _,c in ipairs(ride.cards) do c.notes = "vg-pile:X - Ride deck" end
  ticket.notes = "vg-pile:Tokens"
  m.onGoFirst(nil,"Blue") run(8) m.onKeep(nil,"Blue") m.onStandUp(nil,"Blue") m.onStandDraw(nil,"Blue") run(3)
  press("Blue", "RIDE") run(5)
  press("Blue", "DAMAGE CHECK") run(3)
  -- a copied ticket in hand, another token with a clashing picture number, a discarded card
  hands.Blue[#hands.Blue+1] = {guid=guid(), name="Over Shield", desc="t", notes="vg-pile:Tokens"}
  objects[#objects+1] = addPile(newCard({name="Plant Token", desc="t", notes="vg-pile:Tokens", pos=at(810, 565)}))
  local thrown = table.remove(hands.Blue, 1)
  objects[#objects+1] = addPile(newCard({guid=thrown.guid, name=thrown.name, desc=thrown.desc, notes=thrown.notes, pos=at(1945, 925)}))
  built = {}
  m.onReset(nil,"Blue")
  ok(messages[#messages]:find("cards go back into your deck", 1, true), "the first press says what will happen")
  m.onReset(nil,"Blue") run(3)
  local function zone(name) local l = inZone("Blue", name) return #l, l[1] end
  local n, deck = zone("deck")
  ok(n == 1 and deck.type == "Deck" and #deck.cards == 50 and deck.name == "X - Main deck" and deck.rot.z == 180,
     "the main deck is whole again, face down (" .. (deck and #(deck.cards or {}) or 0) .. ")")
  local rn, back = zone("ride")
  ok(rn == 1 and #back.cards == 5 and back.name == "X - Ride deck" and back.rot.z == 180, "so is the ride deck")
  local tn, tokens = zone("tokens")
  ok(tn == 1 and #tokens.cards == 2, "one of each token, extra copies gone (" .. (tokens and #(tokens.cards or {}) or 0) .. ")")
  local data for _,d in ipairs(built) do if d.Nickname == "Tokens" then data = d end end
  ok(data.DeckIDs[1] ~= data.DeckIDs[2] and data.CustomDeck["1"] and data.CustomDeck["2"], "their pictures can't get mixed up")
  local total = 0 for _,o in ipairs(objects) do if o.type == "Card" or o.type == "Deck" then total = total + (o.cards and #o.cards or 1) end end
  ok(total == 57 and #hands.Blue == 0, "nothing lost or doubled, hand emptied (" .. total .. ", " .. #hands.Blue .. ")")
  ok(label("I GO FIRST"), "ready for the next game")
  m.onGoFirst(nil,"Blue") run(8)
  ok(#hands.Blue == 5 and zone("vanguard") == 1, "the next game deals 5 and places the starter (" .. #hands.Blue .. ")")

  -- a deck imported before cards were noted is left alone
  m.onReset(nil,"Blue") m.onReset(nil,"Blue") run(3)
  clear() hands.Blue = {}
  local old = import("Blue")
  m.onGoFirst(nil,"Blue") run(8) m.onKeep(nil,"Blue") m.onStandUp(nil,"Blue") run(2)
  local before = #hands.Blue
  m.onReset(nil,"Blue") m.onReset(nil,"Blue") run(3)
  ok(#hands.Blue == before and old.cards and #old.cards == 45, "cards without a note are not touched")
  ok(messages[#messages]:find("imported before this update", 1, true), "and the player is told why")
  clear() hands.Blue = {}
end
-- looking at the top cards
do
  clear() hands.Blue, looks.Blue = {}, {}
  local main, ride, ticket = import("Blue")
  for _,c in ipairs(main.cards) do c.notes = "vg-pile:X - Main deck" end
  for _,c in ipairs(ride.cards) do c.notes = "vg-pile:X - Ride deck" end
  ticket.notes = "vg-pile:Tokens"
  m.onGoFirst(nil,"Blue") run(8) m.onKeep(nil,"Blue") m.onStandUp(nil,"Blue") m.onStandDraw(nil,"Blue") run(3)
  local held, total = #hands.Blue, #main.cards
  local top = {main.cards[1].guid, main.cards[2].guid, main.cards[3].guid}
  for i = 1, 3 do m.onLookTop(nil,"Blue") run(1) end
  ok(#looks.Blue == 3 and #main.cards == total - 3 and #hands.Blue == held and looks.Blue[1].guid == top[1]
     and looks.Blue[3].guid == top[3], "LOOK TOP puts the top cards in the look area, not the hand")
  table.insert(hands.Blue, table.remove(looks.Blue, 2)) -- the player takes the middle one
  local home = main.getPosition()
  m.onToBottom(nil,"Blue") run(3)
  local n = #main.cards
  ok(#looks.Blue == 0 and n == total - 1 and main.cards[n-1].guid == top[1] and main.cards[n].guid == top[3],
     "REST TO BOTTOM puts what is left under the deck, left card first")
  ok(main.getLock() == false and math.abs(main.getPosition().y - home.y) < 0.2 and main.getPosition().x == home.x,
     "and the deck is put back down")
  m.onToBottom(nil,"Blue") run(2)
  ok(said("nothing in your look area") and #main.cards == total - 1, "with nothing to put back it only says so")
  m.onLookTop(nil,"Blue") run(1)
  -- the whole deck looked at: it must come back as one deck
  main.destruct()
  local two = newDeck({name="X - Main deck", cards=cards("Last", 2), pos={home.x, home.y, home.z}, rot={0, 180, 180}})
  local lastTwo = {two.cards[1].guid, two.cards[2].guid}
  objects[#objects+1] = two looks.Blue = {two.cards[1], two.cards[2]} two.destruct()
  m.onToBottom(nil,"Blue") run(3)
  local decks = inZone("Blue", "deck")
  ok(#looks.Blue == 0 and #decks == 1 and decks[1].getQuantity() == 2 and decks[1].getLock() == false
     and decks[1].cards[2].guid == lastTwo[2], "with no deck left, the looked-at cards make the deck again")
end
-- a number typed while pointing at a round icon
do
  clear() hands.Blue, looks.Blue = {}, {}
  m.onReset(nil,"Blue") m.onReset(nil,"Blue") run(3)
  local main = import("Blue")
  m.onGoFirst(nil,"Blue") run(8) m.onKeep(nil,"Blue") m.onStandUp(nil,"Blue") m.onStandDraw(nil,"Blue") run(3)
  local art = io.open("make_mat.py"):read("*a")
  local same = 0
  for name, x in pairs({draw = 105, look = 205, bottom = 305}) do
    if art:find("'" .. name .. "': (" .. x .. ", 1305,", 1, true) then same = same + 1 end
  end
  ok(same == 3 and art:find("ICON_SIZE = 84", 1, true), "the unseen buttons are where the icons are drawn")
  local function over(x, y) pointer.Blue = mats.Blue.t.positionToWorld({-(x / 2400 - 0.5) * 2.4, 0, (y / 1400 - 0.5) * 1.4}) end
  local function button(name) for _,b in ipairs(mats.Blue.t.buttons) do if b.click_function == "Blue_" .. name then return b end end end
  local b = button("onLookTop")
  ok(b and b.label == "" and b.color[4] == 0 and math.abs((b.position[1]/2.4 + 0.5)*2400 - 205) < 1
     and b.tooltip:find("press a number", 1, true), "an unseen button with a tooltip lies on the magnifying glass")
  ok(mats.Blue.t.max_typed_number == 9, "one number key is enough")
  local held = #hands.Blue
  over(205, 1305) ok(env.onObjectNumberTyped(mats.Blue.t, "Blue", 5) == true, "a number over the glass is ours") run(2)
  ok(#looks.Blue == 5 and #hands.Blue == held, "5 over the glass looks at the top five")
  over(105, 1305) env.onObjectNumberTyped(mats.Blue.t, "Blue", 3) run(2)
  ok(#hands.Blue == held + 3, "3 over the card icon draws three")
  env.onScriptingButtonDown(2, "Blue") run(2)
  ok(#hands.Blue == held + 5, "the number pad works too")
  env.onScriptingButtonDown(2, "Blue") env.onObjectNumberTyped(mats.Blue.t, "Blue", 2) run(2)
  ok(#hands.Blue == held + 7, "one key that the game reports twice only draws once")
  over(1200, 565) local out = env.onObjectNumberTyped(mats.Blue.t, "Blue", 4) run(2)
  ok(out == nil and #hands.Blue == held + 7 and #looks.Blue == 5, "numbers anywhere else are left to the game")
  m.onToBottom(nil,"Blue") run(5)
  ok(#looks.Blue == 0, "and the five go back under the deck")
  local function ghosts()
    local n = 0 for _,b in ipairs(mats.Blue.t.buttons) do if b.label ~= "" and b.hover_color then n = n + 1 end end return n
  end
  press("Blue", "playmat") local first = ghosts() m.onBack(nil,"Blue")
  m.onReset(nil,"Blue") m.onReset(nil,"Blue") run(3)
  ok(first == 0 and ghosts() == 0 and button("onLookTop").label == "", "no word button ever takes over an unseen one")
  pointer.Blue = nil
end

-- new game also takes back what is in the look area
do
  clear() hands.Blue, looks.Blue = {}, {}
  local main, ride, ticket = import("Blue")
  for _,c in ipairs(main.cards) do c.notes = "vg-pile:X - Main deck" end
  for _,c in ipairs(ride.cards) do c.notes = "vg-pile:X - Ride deck" end
  ticket.notes = "vg-pile:Tokens"
  m.onGoFirst(nil,"Blue") run(8) m.onKeep(nil,"Blue") m.onStandUp(nil,"Blue") m.onStandDraw(nil,"Blue") run(3)
  m.onLookTop(nil,"Blue") run(1) m.onLookTop(nil,"Blue") run(1)
  m.onReset(nil,"Blue") m.onReset(nil,"Blue") run(3)
  local back = 0 for _,o in ipairs(inZone("Blue","deck")) do back = back + o.getQuantity() end
  ok(#looks.Blue == 0 and #hands.Blue == 0 and back == 50, "new game takes the cards in the look area back (" .. back .. ")")
end

-- power and critical markers
do
  clear() hands.Blue = {}
  local main = import("Blue")
  m.onGoFirst(nil,"Blue") run(8) m.onKeep(nil,"Blue") m.onStandUp(nil,"Blue") m.onStandDraw(nil,"Blue") run(3)
  local function markers() local l = {} for _,o in ipairs(objects) do if o.type == "Tile" and (o.name:find("power") or o.name:find("critical")) then l[#l+1] = o end end return l end
  local first = #spawned
  press("Blue", "+10000") press("Blue", "+10000") press("Blue", "CRIT +1") press("Blue", "+5000") press("Blue", "+100M") run(2)
  local made = markers()
  local onV = 0 for _,o in ipairs(made) do if isIn("Blue", o, "vanguard") then onV = onV + 1 end end
  ok(#made == 5 and onV == 5, "five markers drop onto (V) (" .. #made .. ", " .. onV .. ")")
  ok(spawned[first+1].Snap == false and made[1].use_snap_points == false and not spawned[first+1].LuaScript,
     "markers don't snap and carry no script")
  ok(math.abs(made[1].scale.x * 2.4 - 1.3) < 0.01, "marker is about 1.3 wide")
  seated.Red = true m.onPower5(nil, "Red") run(2) ok(#markers() == 5, "another player can't add to my mat")
  press("Blue", "+2000") run(2) press("Blue", "+2000") run(2) press("Blue", "+2000") run(2) press("Blue", "+1000") run(2)
  local two, one = {}, nil
  for _,o in ipairs(markers()) do
    if o.name == "+2000 power" then two[#two+1] = o elseif o.name == "+1000 power" then one = o end
  end
  local function apart(a, b) local p, q = a.getPosition(), b.getPosition() return math.abs(p.x-q.x) + math.abs(p.z-q.z) end
  ok(#two == 3 and one and isIn("Blue", one, "vanguard") and isIn("Blue", two[3], "vanguard"), "+1000 and +2000 drop onto (V)")
  -- a block is 1.3 wide and half as tall: no two may lie on top of each other
  local function piled()
    local l, n = markers(), 0
    for i = 1, #l do for j = i + 1, #l do
      local p, q = l[i].getPosition(), l[j].getPosition()
      if math.abs(p.x - q.x) < 1.3 and math.abs(p.z - q.z) < 0.65 then n = n + 1 end
    end end
    return n
  end
  local off = 0 for _,o in ipairs(markers()) do if not isIn("Blue", o, "vanguard") then off = off + 1 end end
  ok(#markers() == 9 and off == 0 and piled() == 0, "nine blocks, all on (V), none on top of another (" .. piled() .. " piled)")
  local gone = two[1].getPosition()
  two[1].destruct() press("Blue", "+2000") run(2)
  local back = markers()[#markers()].getPosition()
  ok(math.abs(back.x - gone.x) + math.abs(back.z - gone.z) < 0.01, "a new block reuses a spot that was freed")
  press("Blue", "clear") ok(#markers() == 0 and #inZone("Blue","vanguard") == 1, "clear removes markers, not cards")
  press("Blue", "+5000") run(2) m.onStandDraw(nil,"Blue") run(3) ok(#markers() == 0, "a new turn clears them")
  -- the next player's STAND + DRAW is the end of my turn: my blocks go too
  press("Blue", "+5000") press("Blue", "CRIT +1") run(2)
  ok(#markers() == 2, "two blocks on my mat before the other player's turn")
  seated.White = true env.White_onGoFirst(mats.White.t, "White") run(8)
  env.White_onKeep(mats.White.t, "White") env.White_onStandUp(mats.White.t, "White") env.White_onStandDraw(mats.White.t, "White") run(3)
  ok(#markers() == 0, "another player's STAND + DRAW clears my blocks")
  seated.White = nil
  local held, left = #hands.Blue, #main.cards
  m.onDraw(nil,"Blue") run(1) m.onDraw(nil,"Blue") run(1)
  ok(#hands.Blue == held + 2 and #main.cards == left - 2, "DRAW draws one card each press")
  press("Blue", "+5000") run(2) m.onDamage(nil,"Blue") layout() run(2)
  m.onReset(nil,"Blue") m.onReset(nil,"Blue") ok(#markers() == 0, "new game clears them")
  ok(#bad == 0, "button layout with markers " .. table.concat(bad, "; "))
end

-- Save & Play can lose the saved state: the mats are found by name, not built twice
for _,t in ipairs(matTiles) do t.buttons = {} end
before = #spawned env = script() env.onLoad("") run(5)
ok(#spawned == before and labels("Blue"):find("I GO FIRST"), "no second table without a save")

-- own playmat picture
press("Blue", "playmat") env.Blue_onTyped(mats.Blue.t, "Blue", "https://example.com/a.png", false)
press("Blue", "SET PLAYMAT") run(5)
local fresh for _,o in ipairs(objects) do if o.name == "Blue mat" then fresh = o end end
ok(fresh ~= mats.Blue.t and fresh.image and fresh.image:find("wsrv.nl", 1, true) and fresh.decals, "picture is set on the reloaded mat")
mats.Blue.t = fresh matTiles[3] = fresh
ok(labels("Blue"):find("I GO FIRST") and press("Blue", "playmat"), "buttons work after the reload")

-- a website the image relay refuses goes through the importer's server
local function choose(link)
  press("Blue", "playmat") env.Blue_onTyped(mats.Blue.t, "Blue", link, false)
  local asked_before, said_before = #fetched, #messages
  press("Blue", "SET PLAYMAT") run(8)
  local now for _,o in ipairs(objects) do if o.name == "Blue mat" then now = o end end
  local changed = now ~= mats.Blue.t
  mats.Blue.t = now matTiles[3] = now
  return changed, now, table.concat(messages, " | ", said_before + 1), #fetched - asked_before
end
refused["wsrv.nl"] = '{"status":"error"}'
local changed, now = choose("https://images4.alphacoders.com/140/thumb-1920-1405510.webp")
ok(changed and now.image:find("vanguard-deck-importer.onrender.com/mat?url=https%3A%2F%2Fimages4", 1, true) and now.decals,
   "a refused website's picture comes from the server")
store[#store+1] = {error = "That website will not let the picture be downloaded (error 403)."}
refused["onrender.com/mat"] = "json" .. #store
local changed, now, said = choose("https://example.com/b.webp")
ok(not changed and said:find("error 403", 1, true), "the server's reason is shown and the mat is kept")
press("Blue", "back")
local changed, now, said, requests = choose("data:image/jpeg;base64,AAAA")
ok(not changed and requests == 0 and said:find("small preview", 1, true), "a Google preview is explained, not fetched")
press("Blue", "back")
refused = {}

-- dropped cards settle into the zones, on every mat
for _, color in ipairs({"White","Red","Blue","Yellow"}) do
  local tl = mats[color].t
  local places, sideways = {}, 0
  for _, point in ipairs(tl.snaps or {}) do
    assert(point.position.x and point.position.y and point.position.z, "snap point needs x, y and z")
    local at = tl.positionToWorld(point.position)
    local x, y = px(color, {pos = vec(at)})
    places[#places+1] = {x=x, y=y, yaw=point.rotation and point.rotation.y, turn=point.rotation_snap}
    if point.rotation_snap and point.rotation.y == 270 then sideways = sideways + 1 end
  end
  local function has(x, y) for _, q in ipairs(places) do if math.abs(q.x-x) < 2 and math.abs(q.y-y) < 2 then return q end end end
  local deck, v, drop = has(1945, 565), has(1200, 565), has(1945, 925)
  ok(#places == 26 and deck and v and drop and has(469, 530) and has(469, 1020) and has(1085, 565) and has(1315, 565)
     and sideways == 7 and has(1853, 210) and has(1853, 210).yaw == 270,
     color .. ": snap spots on deck, (V), drop, removed (sideways) and the six damage rows (" .. #places .. ")")
  ok(deck and not deck.turn and v and not v.turn and drop and drop.turn and drop.yaw == 0,
     color .. ": deck and circles keep the card's turn and face; drop straightens it")
end

print(failures == 0 and "ALL PASSED" or (failures .. " FAILED"))
