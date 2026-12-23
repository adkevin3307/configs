local start = ...
local output, request = os.getenv("RESOLVE_OUTPUT"), vim.json.decode(vim.fn.readblob(os.getenv("RESOLVE_REQUEST")))

require("lazy").load({ plugins = { "conform.nvim" } })

local conform = require("conform")
local runner = require("conform.runner")
local lsp_format = require("conform.lsp_format")
local buffers = {}
local resolved = {}

local function find_options(buffer)
    local filetype = vim.bo[buffer].filetype
    local names = vim.list_extend({ filetype }, vim.fn.reverse(vim.split(filetype, ".", { plain = true })))

    for _, name in ipairs(vim.list_extend(names, { "_" })) do
        local listed = conform.formatters_by_ft[name]

        if type(listed) == "function" or next(listed or {}) ~= nil then
            return vim.tbl_extend("keep", type(listed) == "function" and listed(buffer) or listed, conform.default_format_opts)
        end
    end

    return conform.default_format_opts
end

local function describe_problem(problem)
    while type(problem) == "table" do
        problem = problem.message
    end

    return problem or ""
end

local function split_text(text)
    local ending = text:match("\n$") or ""

    return vim.split(text:sub(1, #text - #ending), "\n", { plain = true }), ending
end

local function run_texts(buffer, texts, format)
    local original = vim.api.nvim_buf_get_lines(buffer, 0, -1, false)
    local results = {}

    for _, text in ipairs(texts) do
        local lines, ending = split_text(text)

        vim.api.nvim_buf_set_lines(buffer, 0, -1, false, lines)

        local problem, formatted, kept = format(lines)
        local usable = formatted ~= nil and (problem == nil or kept)

        table.insert(results, { usable and table.concat(formatted, "\n") .. ending or text, describe_problem(problem), kept or false })

        if problem == nil and results[1][2] == "" and results[#results][1] == text then
            break
        end
    end

    vim.api.nvim_buf_set_lines(buffer, 0, -1, false, original)

    return results
end

local function run_inside(buffer, name, texts)
    local config, override = conform.get_formatter_config(name, buffer), conform.formatters[name]
    local settings = override
    local kept

    if type(override) == "function" then
        settings = override(buffer)
    end

    conform.formatters[name] = vim.tbl_extend("force", settings or {}, {
        format = function(self, context, lines, callback)
            config.format(self, context, lines, function(problem, formatted)
                kept = problem ~= nil and formatted ~= nil
                callback(problem, formatted)
            end)
        end,
    })

    local results = run_texts(buffer, texts, function(lines)
        kept = false

        local problem, formatted = conform.format_lines({ name }, lines, { bufnr = buffer, timeout_ms = 10000, quiet = true })

        return problem, formatted, kept
    end)

    conform.formatters[name] = override

    return results
end

local function run_server(buffer, client)
    local request = client.request_sync
    local problem

    client.request_sync = function(...)
        local answer, reason = request(...)

        if answer ~= nil and answer.err ~= nil then
            answer.err = answer.err.message
        end

        return answer, reason
    end

    conform.format({ bufnr = buffer, formatters = {}, id = client.id, lsp_format = "prefer", timeout_ms = 10000, quiet = true }, function(e)
        problem = e
    end)

    client.request_sync = request

    return problem, vim.api.nvim_buf_get_lines(buffer, 0, -1, false)
end

local function is_ready(server)
    return #vim.lsp.get_clients({ id = server.id, bufnr = server.buffer, method = "textDocument/formatting" }) > 0
end

local function find_servers(index, file)
    local wanted = {}
    local mode = #file.servers > 0 and find_options(buffers[index]).lsp_format or "never"

    if mode ~= "never" and (mode ~= "fallback" or #conform.list_formatters_to_run(buffers[index]) == 0) then
        for _, name in ipairs(vim.tbl_filter(vim.lsp.is_enabled, file.servers)) do
            local config = vim.lsp.config[name]
            local program = type(config.cmd) == "table" and config.cmd[1] or nil
            local missing = program ~= nil and vim.fn.executable(program) == 0 and "`" .. program .. "` isn't installed" or nil

            table.insert(wanted, { name = name, buffer = buffers[index], missing = missing, settled = missing ~= nil or type(config.root_dir) ~= "function" })
        end
    end

    return wanted
end

local function start_server(config, options)
    local notify = vim.notify
    local problem

    vim.notify = function(message)
        problem = message
    end

    local id = start(config, options)

    vim.notify = notify

    return id, id == nil and problem or nil
end

local function start_servers()
    local servers, names = {}, {}

    for index, file in ipairs(request.files) do
        for _, server in ipairs(find_servers(index, file)) do
            names[server.name] = true
            table.insert(servers, server)
        end
    end

    if #servers == 0 then
        return servers
    end

    vim.lsp.start = function(config, options)
        for _, server in ipairs(servers) do
            if server.buffer == options.bufnr and server.name == config.name then
                server.id, server.missing = start_server(config, options)
                server.settled = true
            end
        end
    end

    vim.lsp.enable(vim.tbl_keys(names))
    vim.wait(1000, function()
        return vim.iter(servers):all(function(e)
            return e.settled
        end)
    end, 1)
    vim.wait(10000, function()
        return vim.iter(servers):all(function(e)
            return e.id == nil or vim.lsp.get_client_by_id(e.id) == nil or is_ready(e)
        end)
    end, 5)

    vim.lsp.start = function() end

    return servers
end

local function describe_file(buffer, file, servers)
    local options = find_options(buffer)
    local listed, uses_server = conform.list_formatters_to_run(buffer)
    local formatters, steps = {}, {}

    for _, info in ipairs(listed) do
        local config = conform.get_formatter_config(info.name, buffer)

        if info.name == "trim_whitespace" or info.name == "trim_newlines" then
            table.insert(formatters, { name = info.name, builtin = true })
        elseif config.format ~= nil then
            table.insert(formatters, { name = info.name, results = run_inside(buffer, info.name, file.texts) })
        else
            local context = runner.build_context(buffer, config)
            local command = vim.tbl_map(tostring, runner.build_cmd(info.name, context, config))
            local env = type(config.env) == "function" and config.env(config, context) or config.env

            table.insert(formatters, { name = info.name, command = command, cwd = info.cwd or vim.fn.getcwd(), stdin = config.stdin ~= false, filename = context.filename, exit_codes = config.exit_codes, env = env })
        end
    end

    if (#listed == 0 and not uses_server) or (#listed > 0 and not options.stop_after_first) then
        for _, name in ipairs(conform.list_formatters_for_buffer(buffer)) do
            local config, info = conform.get_formatter_config(name, buffer), conform.get_formatter_info(name, buffer)

            if config == nil or (config.format == nil and vim.fn.executable(info.command) == 0) then
                table.insert(formatters, { name = name, missing = info.available_msg })
            end
        end
    end

    for _, client in ipairs(uses_server and lsp_format.get_format_clients({ bufnr = buffer, name = options.name, id = options.id, filter = options.filter }) or {}) do
        local results = run_texts(buffer, file.texts, function()
            return run_server(buffer, client)
        end)

        table.insert(steps, { name = client.name, results = results })
    end

    for _, server in ipairs(servers) do
        if server.buffer == buffer and (server.missing ~= nil or (server.id ~= nil and not is_ready(server))) then
            table.insert(steps, { name = server.name, missing = server.missing or "the language server doesn't answer" })
        end
    end

    return options.lsp_format == "last" and vim.list_extend(formatters, steps) or vim.list_extend(steps, formatters)
end

if request.own then
    vim.o.modeline = false
    vim.g.editorconfig = false
end

for _, file in ipairs(request.files) do
    vim.cmd("hide edit " .. vim.fn.fnameescape(file.path))

    local buffer = vim.api.nvim_get_current_buf()

    if vim.fn.filereadable(file.path) == 0 then
        vim.api.nvim_buf_set_lines(buffer, 0, -1, false, (split_text(file.texts[1])))
    end

    if request.own and vim.bo[buffer].filetype ~= file.filetype then
        vim.bo[buffer].filetype = file.filetype
    end

    table.insert(buffers, buffer)
end

local servers = start_servers()

for index, file in ipairs(request.files) do
    vim.api.nvim_set_current_buf(buffers[index])

    local ok, found = pcall(describe_file, buffers[index], file, servers)

    table.insert(resolved, ok and found or { { name = "conform", missing = describe_problem(found) } })
end

vim.fn.writefile({ vim.json.encode(resolved) }, output)
