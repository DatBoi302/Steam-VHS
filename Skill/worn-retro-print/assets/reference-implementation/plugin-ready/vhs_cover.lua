-- Backend module for the Game Page Enhancer plugin: render VHS covers through the frozen engine (vhs_sidecar.exe v2).
-- Drop next to artwork.lua. Relies on what that file already does: `run_hidden(cmdline, timeout_ms)` (CreateProcessW + CREATE_NO_WINDOW), the plugin's json.lua.
-- Layout on disk (see docs/WIRING-CHECKLIST.md):  <plugin>/vhs/vhs_sidecar.exe + _internal/ + fonts/ + assets/ + Models/ + resources/   (keep the folder together)
-- NOTE: all paths use forward slashes (Windows accepts them): backslash escapes like "\v" are control characters in Lua strings.
local M = {}
local json = require("json")

local function plugin_dir() return ((PLUGIN_BASE_DIR or "."):gsub("\\", "/")) end       -- use whatever main.lua already uses to find the plugin folder
local function exe_path() return plugin_dir() .. "/vhs/vhs_sidecar.exe" end
local function tmp(name) return plugin_dir() .. "/vhs_tmp/" .. name end

local function write_file(p, data) local f = assert(io.open(p, "wb")); f:write(data); f:close() end
local function read_file(p) local f = io.open(p, "rb"); if not f then return nil end; local d = f:read("*a"); f:close(); return d end
local function ensure_tmp() os.execute('mkdir "' .. (plugin_dir() .. "/vhs_tmp"):gsub("/", "\\") .. '" 2>nul') end   -- replace with the plugin's own mkdir helper

--- jobs: array of { id, capsule = "<abs path to the source picture>", out = "<abs path .png>", meta = {...}, seed = n, style = "auto" | {...}, pool = {...}, assets = {...}, meta_use = {...}, variants = n }
--- ONE hidden process for the whole batch; returns the decoded results array (or nil, err). ~0.4-1.3 s per cover with 4-6 parallel workers: chunk big batches (<= 12-24 jobs) and
--- prefer M.start + M.progress (the Millennium RPC is serial; do not block the UI on a long batch).
function M.render(jobs, timeout_ms)
	ensure_tmp(); local jf, rf = tmp("jobs.json"), tmp("results.json"); os.remove(rf); os.remove(tmp("progress.json"))
	write_file(jf, json.encode(jobs))
	local cmd = string.format('"%s" --batch "%s" --result "%s" --progress "%s"', exe_path(), jf, rf, tmp("progress.json"))
	if not run_hidden(cmd, timeout_ms or (#jobs * 6000 + 20000)) then return nil, "sidecar did not start or timed out" end
	local raw = read_file(rf); if not raw then return nil, "no result file" end
	return json.decode(raw)
end

--- fire-and-forget variant (pass timeout 0 if your run_hidden supports not waiting), then poll M.progress() until done == total and read M.results()
function M.start(jobs) return M.render(jobs, 0) end
function M.progress() local raw = read_file(tmp("progress.json")); return raw and json.decode(raw) or nil end
function M.results() local raw = read_file(tmp("results.json")); return raw and json.decode(raw) or nil end

--- --options (families, value lists, UI schema, preset catalogue): written to a file because run_hidden cannot capture stdout. Cache the table; call once per session.
function M.options()
	ensure_tmp(); local of = tmp("options.json"); os.remove(of)
	if not run_hidden(string.format('"%s" --options --result "%s"', exe_path(), of), 20000) then return nil, "sidecar did not start" end
	local raw = read_file(of); if not raw then return nil, "no options file" end
	return json.decode(raw)
end

function M.version()
	ensure_tmp(); local vf = tmp("version.txt"); os.remove(vf)
	run_hidden(string.format('"%s" --version --result "%s"', exe_path(), vf), 10000)
	local raw = read_file(vf); if not raw then return nil end
	return (raw:gsub("%s+$", ""))
end

return M
