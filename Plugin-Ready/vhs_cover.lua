-- Backend module for the Game Page Enhancer plugin: render VHS covers through the frozen engine (vhs_sidecar.exe).
-- Drop next to artwork.lua. Relies on what that file already does: `run_hidden(cmdline, timeout_ms)` (CreateProcessW + CREATE_NO_WINDOW), the plugin's json.lua and base64 helper.
-- Layout on disk (shipped inside the plugin folder, see Docs/INTEGRATION.md):  <plugin>/vhs/vhs_sidecar.exe  +  <plugin>/vhs/_internal/  +  <plugin>/vhs/fonts/
local M = {}
local json = require("json")

local function plugin_dir() return (PLUGIN_BASE_DIR or ".") end       -- use whatever main.lua already uses to find the plugin folder
local function exe_path() return plugin_dir() .. "\vhs\vhs_sidecar.exe" end
local function tmp(name) return plugin_dir() .. "\vhs_tmp\\" .. name end

local function write_file(p, data) local f = assert(io.open(p, "wb")); f:write(data); f:close() end
local function read_file(p) local f = io.open(p, "rb"); if not f then return nil end; local d = f:read("*a"); f:close(); return d end

--- jobs: array of { id, capsule = "<abs path to the 600x900 source picture>", out = "<abs path .png>", meta = {...}, seed = n, style = "auto" | {...} }
--- runs ONE hidden process for the whole batch; returns the decoded results array (or nil, err). ~2.5 s per cover (measured), so call it from a worker thread / chunk big batches:
--- the Millennium RPC is serial, so for a UI progress bar start the batch with `M.start` and poll `M.progress` instead of blocking in `M.render`.
function M.render(jobs, timeout_ms)
	os.execute('mkdir "' .. plugin_dir() .. '\vhs_tmp" 2>nul')            -- replace with the plugin's own mkdir helper
	local jf, rf = tmp("jobs.json"), tmp("results.json"); os.remove(rf)
	write_file(jf, json.encode(jobs))
	local cmd = string.format('"%s" --batch "%s" --result "%s" --progress "%s"', exe_path(), jf, rf, tmp("progress.json"))
	if not run_hidden(cmd, timeout_ms or (#jobs * 8000 + 15000)) then return nil, "sidecar did not start or timed out" end
	local raw = read_file(rf); if not raw then return nil, "no result file" end
	return json.decode(raw)
end

--- non-blocking variant: fire and forget (run_hidden with timeout 0 if your helper supports it), then poll
function M.progress() local raw = read_file(tmp("progress.json")); return raw and json.decode(raw) or nil end
function M.results() local raw = read_file(tmp("results.json")); return raw and json.decode(raw) or nil end

return M
