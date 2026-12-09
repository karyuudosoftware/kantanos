-- KantanOS: which speaker and microphone are used when nobody has chosen one.
--
-- WirePlumber's own ranking prefers the motherboard's sound chip over everything else, so
-- a PC plugged into a TV or AV receiver plays through the (often silent) speaker jack, and
-- a video capture dongle can be picked as the microphone over a webcam. Here the order is:
--
--   Sound out:   USB or Bluetooth  >  headphones in the jack  >  HDMI / DisplayPort with
--                a screen or receiver attached  >  the PC's speaker / line-out jack
--   Microphone:  USB or Bluetooth (webcam, USB mic, headset)  >  headset jack  >  mic jack
--                >  other inputs  >  video capture devices (EasyCAP, HDMI grabbers)
--
-- A choice the person made themselves (in the sound pop-up or System Settings) always wins:
-- this only runs when no stored or configured choice was found.

log = Log.open_topic ("s-default-nodes")

local cutils = require ("common-utils")
local nutils = require ("node-utils")

local CAPTURE = { "grabber", "capture", "easycap", "easiercap", "usbtv", "cam link", "camlink",
                  "hdmi", "elgato", "avermedia", "magewell", "ms210", "ms2130", "utv007",
                  "stk1160", "em28" }

local function is_capture_device (text)
  text = string.lower (text)
  for _, word in ipairs (CAPTURE) do
    if text:find (word, 1, true) then
      return true
    end
  end
  return false
end

-- The device the node belongs to and the route (port) it plays through right now.
local function device_and_route (node_props)
  local device_id = node_props ["device.id"]
  if not device_id then
    return nil, nil
  end
  local device = cutils.get_object_manager ("device"):lookup {
    Constraint { "bound-id", "=", device_id, type = "gobject" },
  }
  if not device then
    return nil, nil
  end
  local card_dev = tonumber (node_props ["card.profile.device"])
  if card_dev then
    for p in device:iterate_params ("Route") do
      local route = cutils.parseParam (p, "Route")
      if route and route.device == card_dev then
        return device, route
      end
    end
  end
  return device, nil
end

local function availability (route)
  local a = route and route.available
  if a == "yes" or a == 2 then return "yes" end
  if a == "no" or a == 1 then return "no" end
  return "unknown"
end

-- Higher is better; -1 means "only if nothing else".
local function rank (node_props, is_sink)
  local device, route = device_and_route (node_props)
  local dprops = device and device.properties or {}
  local api = node_props ["device.api"] or dprops ["device.api"] or ""
  local bus = node_props ["device.bus"] or dprops ["device.bus"] or ""
  local name = string.lower (node_props ["node.name"] or "")
  local route_name = string.lower (route and route.name or "")
  local avail = availability (route)
  local text = table.concat ({ dprops ["device.description"] or "", dprops ["device.product.name"] or "",
                               dprops ["device.name"] or "", node_props ["node.description"] or "" }, " ")

  if avail == "no" then
    return -1
  end

  if is_sink then
    if api == "bluez5" or bus == "usb" or bus == "bluetooth" then return 4 end
    if route_name:find ("headphone", 1, true) or route_name:find ("headset", 1, true) then return 3 end
    if route_name:find ("hdmi", 1, true) or route_name:find ("displayport", 1, true)
        or name:find ("hdmi", 1, true) or name:find ("displayport", 1, true) then
      return 2
    end
    return 1
  end

  if is_capture_device (text) then return 0 end
  if api == "bluez5" or bus == "usb" or bus == "bluetooth" then return 5 end
  if route_name:find ("headset", 1, true) then return 4 end
  if route_name:find ("mic", 1, true) and avail == "yes" then return 3 end
  return 1
end

SimpleEventHook {
  name = "kantanos/rank-default-node",
  after = { "default-nodes/find-best-default-node" },
  before = { "default-nodes/apply-default-node" },
  interests = {
    EventInterest {
      Constraint { "event.type", "=", "select-default-node" },
    },
  },
  execute = function (event)
    local props = event:get_properties ()
    local def_node_type = props ["default-node.type"]
    if def_node_type ~= "audio.sink" and def_node_type ~= "audio.source" then
      return
    end
    -- A stored or configured choice (the person's own) was found: leave it.
    if (event:get_data ("selected-node-priority") or 0) > 15000 then
      return
    end
    local available_nodes = event:get_data ("available-nodes")
    available_nodes = available_nodes and available_nodes:parse ()
    if not available_nodes then
      return
    end

    local is_sink = def_node_type == "audio.sink"
    local want = is_sink and "Audio/Sink" or "Audio/Source"
    local best, best_rank, best_ranking = nil, nil, nil
    for _, node_props in ipairs (available_nodes) do
      if node_props ["media.class"] == want and node_props ["node.link-group"] == nil
          and node_props ["device.api"] ~= nil then
        local r = rank (node_props, is_sink)
        local ranking = nutils.get_node_ranking (node_props)
        if best == nil or r > best_rank
            or (r == best_rank and nutils.compare_nodes (ranking, best_ranking)) then
          best, best_rank, best_ranking = node_props ["node.name"], r, ranking
        end
      end
    end

    if best then
      log:info ("kantanos: default " .. def_node_type .. " -> " .. best .. " (rank " .. best_rank .. ")")
      event:set_data ("selected-node", best)
      event:set_data ("selected-node-priority", best_ranking.priority)
    end
  end
}:register ()
