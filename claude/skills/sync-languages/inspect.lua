local start, problems = ...
local output, config, probe = os.getenv("INSPECT_OUTPUT"), os.getenv("INSPECT_CONFIG"), os.getenv("INSPECT_PROBE")

require("lazy").load({ plugins = { "conform.nvim" } })

local conform = require("conform")
local runner = require("conform.runner")
local util = require("conform.util")
local extensions = require("conform.ft_to_ext")
local root_file = util.root_file
local markers = {}
local notes = {}

util.root_file = function(files)
    local found = root_file(files)

    markers[found] = files

    return found
end

local function open_probe(kind, filetype, files)
    local directory = vim.fs.joinpath(probe, kind, filetype)
    local path = vim.fs.joinpath(directory, "probe." .. (extensions[filetype] or filetype))

    vim.fn.mkdir(directory, "p")

    for name, file in pairs(files or {}) do
        local target = vim.fs.joinpath(directory, name)

        vim.fn.mkdir(vim.fs.dirname(target), "p")
        vim.fn.writefile({ file.content }, target)
        vim.fn.setfperm(target, file.mode)
    end

    local buffer = vim.fn.bufadd(path)

    vim.fn.bufload(buffer)
    vim.api.nvim_buf_call(buffer, function()
        vim.cmd("noautocmd setlocal filetype=" .. filetype)
    end)

    return buffer, path
end

local function build_command(name, buffer)
    local formatter = conform.get_formatter_config(name, buffer)
    local context = runner.build_context(buffer, formatter)
    local command = runner.build_cmd(name, context, vim.tbl_extend("force", formatter, { args = {} }))
    local built = type(formatter.args) == "function" and formatter.args(formatter, context) or formatter.args or {}
    local shell = type(built) == "string" and util.shell_build_argv("") or nil
    local args = vim.tbl_map(function(e)
        return (tostring(e):gsub(vim.pesc(context.filename), "$FILENAME"):gsub(vim.pesc(context.dirname), "$DIRNAME"))
    end, shell and { built } or built)

    return command[1], args, shell and vim.list_slice(shell, 1, #shell - 1)
end

local folders = 0

local function probe_folder(name, buffer, filetype, files)
    local eventignore = vim.o.eventignore

    folders = folders + 1

    local directory = vim.fs.joinpath(probe, "folders", tostring(folders))
    local path = vim.fs.joinpath(directory, "inner", "probe." .. (extensions[filetype] or filetype))

    vim.fn.mkdir(vim.fs.dirname(path), "p")

    for file, content in pairs(files) do
        vim.fn.writefile({ content }, vim.fs.joinpath(directory, file))
    end

    vim.o.eventignore = "all"

    local ok, info = pcall(function()
        vim.api.nvim_buf_set_name(buffer, path)

        return conform.get_formatter_info(name, buffer)
    end)

    vim.o.eventignore = eventignore

    return ok and info.cwd or nil, directory
end

local function list_candidates(name, formatter)
    local ok, builtin = pcall(require, "conform.formatters." .. name)
    local sources = { formatter.cwd, ok and type(builtin) == "table" and type(builtin.cwd) == "function" and builtin.cwd or nil }
    local candidates = {}

    for _, source in pairs(sources) do
        for index = 1, math.huge do
            local key, value = debug.getupvalue(source, index)

            if key == nil then
                break
            end

            vim.list_extend(candidates, type(value) == "table" and value or {})
        end

        local dumped, chunk = pcall(string.dump, source, true)

        for candidate in (dumped and chunk or ""):gmatch("[%w%._%-]+") do
            table.insert(candidates, candidate)
        end
    end

    for _, files in pairs(markers) do
        vim.list_extend(candidates, files)
    end

    return candidates
end

local function precedes(name, buffer, filetype, outer, inner)
    local files = vim.deepcopy(outer.files)

    for file, content in pairs(inner.files) do
        files["inner/" .. file] = content
    end

    local cwd, directory = probe_folder(name, buffer, filetype, files)

    return cwd ~= nil and cwd == directory
end

local function order_markers(name, buffer, filetype, found)
    local stages = {}

    for _, marker in ipairs(found) do
        local index = 1

        while index <= #stages and precedes(name, buffer, filetype, stages[index][1], marker) do
            index = index + 1
        end

        if index <= #stages and not precedes(name, buffer, filetype, marker, stages[index][1]) then
            table.insert(stages[index], marker)
        else
            table.insert(stages, index, { marker })
        end
    end

    return vim.tbl_map(function(stage)
        return vim.tbl_map(function(e)
            return e.label
        end, stage)
    end, stages)
end

local function describe_folder(name, filetype, formatter)
    local buffer = open_probe("folder", filetype)
    local found, seen = {}, {}

    if probe_folder(name, buffer, filetype, {}) ~= nil then
        return nil, nil, nil
    end

    for _, candidate in ipairs(list_candidates(name, formatter)) do
        if type(candidate) == "string" and candidate:match("^[^/]+$") and candidate:match("%w") and candidate ~= "package.json" and not seen[candidate] then
            local cwd, directory = probe_folder(name, buffer, filetype, { [candidate] = "" })

            seen[candidate] = true

            if cwd ~= nil and cwd == directory then
                table.insert(found, { label = candidate, files = { [candidate] = "" } })
            end
        end
    end

    local keyed, directory = probe_folder(name, buffer, filetype, { ["package.json"] = '{ "' .. name .. '": {} }' })
    local plain = probe_folder(name, buffer, filetype, { ["package.json"] = "{}" })

    if plain ~= nil then
        table.insert(found, { label = "package.json", files = { ["package.json"] = "{}" } })
    elseif keyed ~= nil and keyed == directory then
        table.insert(found, { label = "package.json:" .. name, files = { ["package.json"] = '{ "' .. name .. '": {} }' } })
    end

    local stages = order_markers(name, buffer, filetype, found)
    local first = vim.tbl_filter(function(e)
        return e ~= "package.json:" .. name
    end, stages[1] or {})

    return #first > 0 and first or nil, #first < #(stages[1] or {}) and name or nil, #stages > 1 and vim.list_slice(stages, 2) or nil
end

local function describe_formatter(name, filetype)
    local buffer = open_probe("plain", filetype)
    local formatter = conform.get_formatter_config(name, buffer)

    if formatter == nil then
        table.insert(notes, "Formatter `" .. name .. "` of `" .. filetype .. "` is unknown to conform")

        return nil
    end

    if formatter.format ~= nil and (name == "trim_whitespace" or name == "trim_newlines") then
        return { builtin = name }
    end

    if formatter.format ~= nil then
        return { inside = true }
    end

    local context = runner.build_context(buffer, formatter)
    local command, args, shell = build_command(name, buffer)
    local described = { command = { command }, args = args, shell = shell, cwd = markers[formatter.cwd], require_cwd = formatter.require_cwd or nil, exit_codes = formatter.exit_codes, condition = formatter.condition ~= nil or nil }

    described.env = type(formatter.env) == "function" and formatter.env(formatter, context) or formatter.env

    if formatter.stdin == false then
        described.tmpfile = formatter.tmpfile_format or ".conform.$RANDOM.$FILENAME"
    end

    if formatter.cwd ~= nil and described.cwd == nil then
        described.cwd, described.package, described.fallback = describe_folder(name, filetype, formatter)
    end

    if formatter.cwd ~= nil and described.cwd == nil and described.package == nil then
        table.insert(notes, "Formatter `" .. name .. "` picks its folder with its own function, so the hook runs it in the project root")
    end

    local executable = "node_modules/.bin/" .. vim.fs.basename(command)
    local modules_buffer, modules_path = open_probe("modules", filetype, { [executable] = { content = "#!/bin/sh", mode = "rwxr-xr-x" } })

    if build_command(name, modules_buffer) == vim.fs.joinpath(vim.fs.dirname(modules_path), executable) then
        described.command = { executable, command }
    end

    local editorconfig_buffer = open_probe("editorconfig", filetype, { [".editorconfig"] = { content = "root = true", mode = "rw-r--r--" } })
    local _, editorconfig_args = build_command(name, editorconfig_buffer)

    if not vim.deep_equal(editorconfig_args, args) then
        described.editorconfig = editorconfig_args
    end

    if filetype == "rust" then
        local cargo_buffer = open_probe("cargo", filetype, { ["Cargo.toml"] = { content = 'edition = "9999"', mode = "rw-r--r--" } })
        local _, cargo_args = build_command(name, cargo_buffer)

        if not vim.deep_equal(cargo_args, args) then
            described.cargo = vim.tbl_map(function(e)
                return (e:gsub("9999", "$EDITION"))
            end, cargo_args)
        end
    end

    return described
end

local function describe_ruff(server)
    local settings = vim.tbl_get(server, "init_options", "settings") or vim.tbl_get(server, "settings") or {}
    local args = {}

    for key, flag in pairs({ ignore = "--ignore", select = "--select", extendSelect = "--extend-select" }) do
        local rules = vim.tbl_get(settings, "lint", key)

        if rules ~= nil then
            vim.list_extend(args, { flag, table.concat(rules, ",") })
        end
    end

    if settings.lineLength ~= nil then
        vim.list_extend(args, { "--line-length", tostring(settings.lineLength) })
    end

    for _, key in ipairs({ "configuration", "configurationPreference", "exclude" }) do
        if settings[key] ~= nil then
            table.insert(notes, "ruff's editor setting `" .. key .. "` has no flag in the table yet")
        end
    end

    return { command = vim.fn.exepath("ruff"), args = args }
end

local function describe_cargo(server)
    local settings = vim.tbl_get(server, "settings", "rust-analyzer") or {}
    local check = settings.check or {}
    local args = {}

    if check.workspace ~= false then
        table.insert(args, "--workspace")
    end

    if check.allTargets ~= false then
        table.insert(args, "--all-targets")
    end

    for key in pairs(check) do
        if not vim.tbl_contains({ "command", "workspace", "allTargets", "extraArgs" }, key) then
            table.insert(notes, "rust-analyzer's setting `check." .. key .. "` has no flag in the table yet")
        end
    end

    if settings.cargo ~= nil then
        table.insert(notes, "rust-analyzer's `cargo` settings have no flags in the table yet")
    end

    return { command = vim.fn.exepath("cargo"), subcommand = check.command or "check", args = vim.list_extend(args, check.extraArgs or {}) }
end

local function find_upvalue(source, name)
    for index = 1, math.huge do
        local key, value = debug.getupvalue(source, index)

        if key == nil or key == name then
            return value
        end
    end
end

local function is_builtin(live, builtin)
    if live == builtin or type(live) ~= type(builtin) then
        return live == builtin
    end

    if type(live) == "function" then
        local a, b = debug.getinfo(live, "S"), debug.getinfo(builtin, "S")

        return a.source:find("vim/filetype", 1, true) ~= nil and a.linedefined == b.linedefined and a.lastlinedefined == b.lastlinedefined
    end

    if type(live) ~= "table" then
        return false
    end

    for key in pairs(vim.tbl_extend("force", {}, live, builtin)) do
        if not is_builtin(live[key], builtin[key]) then
            return false
        end
    end

    return true
end

local function describe_detection()
    local builtin = dofile(vim.fs.joinpath(vim.env.VIMRUNTIME, "lua", "vim", "filetype.lua"))
    local added = {}
    local kinds = {
        extension = { find_upvalue(vim.filetype.add, "extension"), find_upvalue(builtin.add, "extension") },
        filename = { find_upvalue(vim.filetype.add, "filename"), find_upvalue(builtin.add, "filename") },
        pattern = { find_upvalue(vim.filetype.add, "pattern")[""], find_upvalue(builtin.add, "pattern")[""] },
    }

    for kind, tables in pairs(kinds) do
        for key, value in pairs(tables[1]) do
            local name = kind == "pattern" and key:sub(2, -2) or key

            if not is_builtin(value, tables[2][key]) then
                if type(type(value) == "table" and value[1] or value) == "string" then
                    added[kind] = added[kind] or {}
                    added[kind][name] = value
                else
                    table.insert(notes, "Your config picks the filetype for the " .. kind .. " `" .. name .. "` with a function, which the hook doesn't follow")
                end
            end
        end
    end

    local detected = vim.tbl_filter(function(e)
        return not vim.startswith(e, vim.env.VIMRUNTIME)
    end, vim.api.nvim_get_runtime_file("ftdetect/*", true))

    if #detected > 0 then
        table.insert(notes, "Plugins set filetypes in `ftdetect` files, which the hook doesn't follow: " .. table.concat(detected, ", "))
    end

    return added
end

local formatters = {}
local filetypes = {}
local formatting = {}
local checks = {}
local linters = {}
local tools = {}

local shared = conform.formatters_by_ft["*"]
local listed = vim.tbl_extend("keep", conform.formatters_by_ft, shared ~= nil and { ["_"] = {} } or {})

listed["*"] = nil

local function find_mode(options)
    local mode = options.lsp_format or conform.default_format_opts.lsp_format

    return mode ~= "never" and mode or nil
end

local function list_names(names, filetype)
    if type(names) ~= "function" then
        return names or {}
    end

    local ok, found = pcall(names, (open_probe("plain", filetype)))

    return ok and type(found) == "table" and found or {}
end

local function describe_filetype(filetype, names)
    local kind = filetype == "_" and "text" or filetype
    local own = list_names(names, kind)
    local reasons = (type(names) == "function" or type(shared) == "function") and { "their list comes from a function" } or {}
    local entry = { format = {}, first = vim.F.if_nil(own.stop_after_first, conform.default_format_opts.stop_after_first) or nil, lsp_format = find_mode(own) or type(names) == "function" and "varies" or nil }

    for _, name in ipairs(vim.list_extend(vim.list_slice(own), list_names(shared, kind))) do
        tools[name] = true
        formatters[name] = formatters[name] or describe_formatter(name, kind)

        if formatters[name] ~= nil and not vim.list_contains(entry.format, name) then
            table.insert(entry.format, name)

            if formatters[name].inside or formatters[name].condition then
                table.insert(reasons, "`" .. name .. "` " .. (formatters[name].inside and "runs inside Neovim" or "has a condition"))
            end
        end
    end

    if #reasons > 0 then
        entry.lookup = true
        table.insert(notes, "The hook starts Neovim at every check of `" .. filetype .. "` files to run or choose their formatters: " .. table.concat(reasons, ", "))
    end

    return entry
end

for filetype, names in pairs(listed) do
    if type(names) == "function" and filetype ~= "_" and not vim.list_contains(vim.fn.getcompletion(filetype, "filetype"), filetype) then
        table.insert(notes, "Only your config makes a file `" .. filetype .. "`, so the hook doesn't use the formatters its function gives")
    elseif type(names) == "function" or filetype == "_" or next(names) ~= nil then
        filetypes[filetype] = describe_filetype(filetype, names)
    end
end

local servers = vim.lsp.get_configs({ enabled = true })

table.sort(servers, function(a, b)
    return a.name < b.name
end)

local function find_entry(filetype)
    local names = vim.list_extend({ filetype }, vim.fn.reverse(vim.split(filetype, ".", { plain = true })))
    local name = vim.iter(names):find(function(e)
        return filetypes[e] ~= nil
    end)

    return filetypes[name or "_"] or { format = {}, lsp_format = find_mode({}) }
end

local function is_served(filetype)
    local entry = find_entry(filetype)

    if entry.lsp_format ~= "fallback" or entry.lookup then
        return entry.lsp_format ~= nil
    end

    local varies = vim.iter(entry.format):any(function(e)
        return formatters[e].require_cwd
    end)

    return varies or #conform.list_formatters_to_run((open_probe("plain", filetype == "_" and "text" or filetype))) == 0
end

local function list_labels(names)
    local labels = vim.tbl_map(function(e)
        return e == "_" and "other" or "`" .. e .. "`"
    end, names)

    return table.concat(labels, ", ")
end

local function is_ready(server)
    return #vim.lsp.get_clients({ id = server.id, bufnr = server.buffer, method = "textDocument/formatting" }) > 0
end

local function probe_servers()
    local started = {}

    local function is_settled(server)
        local client = vim.lsp.get_client_by_id(server.id)

        return client == nil or client.initialized
    end

    for _, server in ipairs(servers) do
        local served = vim.fn.uniq(vim.fn.sort(vim.tbl_filter(is_served, server.filetypes or vim.list_extend(vim.tbl_keys(filetypes), { "_" }))))

        if #served > 0 then
            local buffer, path = open_probe("server", served[1] == "_" and "text" or served[1])

            table.insert(started, { name = server.name, served = served, filetypes = server.filetypes and served or { "*" }, buffer = buffer, id = start(vim.tbl_extend("force", server, { root_dir = vim.fs.dirname(path) }), { bufnr = buffer }) or 0 })
        end
    end

    vim.wait(10000, function()
        return vim.iter(started):all(is_settled)
    end, 5)
    vim.wait(1000, function()
        return vim.iter(started):all(is_ready)
    end, 5)

    for _, server in ipairs(started) do
        local client = vim.lsp.get_client_by_id(server.id)

        if client == nil or not client.initialized then
            table.insert(notes, "The language server `" .. server.name .. "` didn't start in the sandbox, so the hook can't tell whether it formats " .. list_labels(server.served) .. " files")
        elseif is_ready(server) then
            for _, filetype in ipairs(server.filetypes) do
                formatting[filetype] = vim.list_extend(formatting[filetype] or {}, { server.name })
            end

            for spared, text in pairs({ [false] = "every check of %s files", [true] = "a check of %s files that no formatter runs on" }) do
                local names = vim.tbl_filter(function(e)
                    local mode = find_entry(e).lsp_format

                    return mode ~= "varies" and (mode == "fallback") == spared
                end, server.served)

                if #names > 0 then
                    table.insert(notes, ("The hook starts Neovim at " .. text .. ", since the language server `%s` formats them"):format(list_labels(names), server.name))
                end
            end
        end
    end
end

probe_servers()

local function add_check(filetype, stage, name)
    local fallback = filetypes["_"] or { format = {}, lsp_format = find_mode({}) }

    filetypes[filetype] = filetypes[filetype] or { format = fallback.format, first = fallback.first, lookup = fallback.lookup, lsp_format = fallback.lsp_format }
    filetypes[filetype][stage] = filetypes[filetype][stage] or {}
    table.insert(filetypes[filetype][stage], name)
end

local function add_linter(filetype, name)
    tools[name] = true
    linters[filetype] = linters[filetype] or {}

    if not vim.list_contains(linters[filetype], name) then
        table.insert(linters[filetype], name)
    end
end

for _, server in ipairs(servers) do
    tools[server.name] = true

    if server.name == "ruff" then
        checks.ruff = describe_ruff(server)
        add_check("python", "edit", "ruff")
    elseif server.name == "ty" then
        checks.ty = { command = vim.fn.exepath("ty") }
        add_check("python", "edit", "ty")
    elseif server.name == "pyright" then
        checks.pyright = { command = vim.fn.exepath("pyright") }
        add_check("python", "commit", "pyright")
    elseif server.name == "rust_analyzer" then
        checks.cargo = describe_cargo(server)
        add_check("rust", "commit", "cargo")
    elseif server.name == "ts_ls" then
        checks.tsc = { command = { "node_modules/.bin/tsc" } }
        add_check("typescript", "commit", "tsc")
        add_check("typescriptreact", "commit", "tsc")
    else
        for _, filetype in ipairs(server.filetypes or { "*" }) do
            add_linter(filetype, server.name)
        end
    end
end

local loaded, lint = pcall(require, "lint")

for filetype, names in pairs(loaded and lint.linters_by_ft or {}) do
    for _, name in ipairs(names) do
        add_linter(filetype, name)
    end
end

add_check("python", "edit", "style")
add_check("_", "edit", "comments")

for _, filetype in ipairs(vim.tbl_keys(filetypes)) do
    if filetype ~= "_" and not vim.tbl_contains(filetypes[filetype].edit or {}, "style") then
        add_check(filetype, "edit", "comments")

        if not vim.treesitter.language.add(vim.treesitter.language.get_lang(filetype) or filetype) then
            table.insert(notes, "Filetype `" .. filetype .. "` has no tree-sitter parser, so comments in it, also when embedded in another file, aren't checked")
        end
    end
end

local probes = {}
local buffers = {}
local compared = {}

local function probe_file(project, name, filetype, path)
    local eventignore = vim.o.eventignore

    buffers[filetype] = buffers[filetype] or open_probe("compare", filetype)
    vim.o.eventignore = "all"

    local ok, info, command, args = pcall(function()
        vim.api.nvim_buf_set_name(buffers[filetype], path)

        return conform.get_formatter_info(name, buffers[filetype]), build_command(name, buffers[filetype])
    end)

    vim.o.eventignore = eventignore

    if not ok then
        return { project = project, path = path, formatter = name, error = tostring(info) }
    end

    return { project = project, path = path, formatter = name, command = command, args = args, cwd = info.cwd, skipped = not info.available and info.available_msg or nil }
end

local function compare_project(project)
    local listed = vim.system({ "git", "-C", project, "ls-files", "-z" }, { text = true }):wait()
    local seen = {}

    if listed.code ~= 0 then
        table.insert(notes, "Can't list the files of `" .. project .. "` (" .. vim.split(vim.trim(listed.stderr), "\n")[1] .. "), so its formatters aren't compared with Neovim")

        return false
    end

    for _, name in ipairs(vim.split(listed.stdout, "\0", { trimempty = true })) do
        local path = vim.fs.joinpath(project, name)
        local filetype = vim.fn.filereadable(path) == 1 and vim.filetype.match({ filename = path, contents = vim.fn.readfile(path, "", 100) }) or ""

        for _, formatter in ipairs((filetypes[filetype] or filetypes["_"] or {}).format or {}) do
            local key = formatter .. "\0" .. vim.fs.dirname(path)

            if formatters[formatter].command ~= nil and not seen[key] then
                seen[key] = true
                table.insert(probes, probe_file(project, formatter, filetype ~= "" and filetype or "text", path))
            end
        end
    end

    return true
end

for _, project in ipairs(vim.split(os.getenv("INSPECT_PROJECTS") or "", "\n", { trimempty = true })) do
    if vim.fn.isdirectory(project) == 0 then
        table.insert(notes, "Listed project `" .. project .. "` doesn't exist, so its formatters aren't compared with Neovim")
    elseif compare_project(project) then
        table.insert(compared, project)
    end
end

local files = { vim.fs.joinpath(config, "init.lua") }

for name, kind in vim.fs.dir(vim.fs.joinpath(config, "lua"), { depth = 4 }) do
    local path = vim.fs.joinpath(config, "lua", name)

    if kind == "file" and name:match("%.lua$") then
        local text = table.concat(vim.fn.readfile(path), "\n")

        if text:find('"stevearc/conform.nvim"', 1, true) or text:find('"mason-org/mason', 1, true) or text:find('"neovim/nvim-lspconfig"', 1, true) or text:find("vim.lsp.config(", 1, true) then
            table.insert(files, path)
        end
    end
end

table.sort(files)

local parser = vim.api.nvim_get_runtime_file("parser/python.so", false)[1] or ""
local read, detect = pcall(describe_detection)

if not read then
    table.insert(notes, "The filetype rules your config adds can't be read (" .. tostring(detect) .. "), so the hook can't tell which files only your config gives a filetype")
    detect = {}
end

local diagnostics = {
    nvim = vim.v.progpath,
    treesitter = { parsers = vim.fs.dirname(vim.fs.dirname(parser)), plugin = require("lazy.core.config").plugins["nvim-treesitter"].dir },
    fingerprint = { files = files, plugins = { "conform.nvim" }, lock = vim.fs.joinpath(config, "lazy-lock.json"), mason = vim.fs.joinpath(vim.fn.stdpath("data"), "mason", "packages"), digest = "" },
    options = { shiftwidth = vim.o.shiftwidth, expandtab = vim.o.expandtab },
    detect = detect,
    formatters = formatters,
    filetypes = filetypes,
    servers = formatting,
    checks = checks,
    linters = linters,
    projects = compared,
}

table.sort(notes)
for index, problem in ipairs(problems) do
    table.insert(notes, index, "Neovim's config meets a problem in the sandbox, so what depends on it may be missing here (" .. problem .. ")")
end

vim.fn.writefile({ vim.json.encode({ table = diagnostics, notes = notes, tools = vim.fn.sort(vim.tbl_keys(tools)), probes = probes }) }, output)
