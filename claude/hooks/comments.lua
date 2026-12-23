local parsers, plugin, path, skipped, given, rules = arg[1], arg[2], arg[3], arg[4] or "", arg[5] ~= "" and arg[5] or nil, arg[6] or "{}"

vim.opt.runtimepath:append(parsers)
vim.cmd.source(vim.fs.joinpath(plugin, "plugin", "filetypes.lua"))
pcall(vim.cmd.edit, vim.fn.fnameescape(path))

local filetype = given or vim.bo.filetype
local source = table.concat(vim.api.nvim_buf_get_lines(0, 0, -1, false), "\n")

local function match_configured()
    local plain = vim.filetype.match({ buf = 0 })

    vim.filetype.add(vim.json.decode(rules))

    local match = vim.filetype.match({ buf = 0 })

    return match ~= plain and filetype == (plain or "") and match or nil
end

local matched, configured = pcall(match_configured)

io.write(vim.json.encode({ filetype = filetype, configured = given == nil and matched and configured or nil }) .. "\n")
io.flush()

local kinds = { hash_bang_line = "comment", attribute_item = "attribute", inner_attribute_item = "attribute" }
local unnamed = { dis_expr = true, junk = true, marginalia = true }
local found = {}
local problems = {}

local function is_example(tree, language_tree)
    local range = { tree:root():range() }
    local parent = language_tree:parent()

    while parent ~= nil do
        local node = parent:lang() == "markdown" and parent:named_node_for_range(range) or nil

        while node ~= nil and node:type() ~= "fenced_code_block" and node:type() ~= "indented_code_block" do
            node = node:parent()
        end

        if node ~= nil then
            return true
        end

        parent = parent:parent()
    end

    return false
end

local function add_node(node, kind)
    local start_row, start_col, end_row, end_col = node:range()

    table.insert(found, { start_row, start_col, end_row, end_col, kind, vim.treesitter.get_node_text(node, source) })
end

local function find_kinds(language)
    local queries = {}

    for _, name in ipairs(vim.fn.sort(vim.tbl_keys(kinds))) do
        local ok, query = pcall(vim.treesitter.query.parse, language, "(" .. name .. ") @node")

        if ok then
            table.insert(queries, { query, kinds[name] })
        end
    end

    return queries
end

local function keep_comments(query)
    local needed = {}

    for _, predicates in pairs(query.info.patterns) do
        for _, predicate in ipairs(predicates) do
            for _, argument in ipairs(predicate) do
                if type(argument) == "number" then
                    needed[argument] = true
                end
            end
        end
    end

    for id, name in ipairs(query.captures) do
        if not needed[id] and name ~= "comment" and not name:match("^comment%.") then
            query.query:disable_capture(name)
        end
    end
end

local function is_quoted(node)
    if vim.treesitter.get_node_text(node, source):match("^<!%-%-") == nil then
        return false
    end

    local parent = node:parent()
    local first, start, last, stop = node:range()
    local before = vim.api.nvim_buf_get_lines(0, first, first + 1, false)[1]:sub(1, start)
    local after = (vim.api.nvim_buf_get_lines(0, last, last + 1, false)[1] or ""):sub(stop + 1)

    return (parent ~= nil and parent:type() == "quoted_attribute_value") or (before:match("{{[^}]*$") ~= nil and after:match("^[^{]*}}") ~= nil)
end

local function is_note(capture, node)
    local kind = node:type():lower()

    if capture == "comment.documentation" then
        return kind ~= "boolean"
    end

    return (capture == "comment" or capture:match("^comment%.") ~= nil) and (kind:match("comment") ~= nil or unnamed[kind] ~= nil)
end

local function read_tree(tree, language_tree)
    if is_example(tree, language_tree) then
        return
    end

    local ok, query = pcall(vim.treesitter.query.get, language_tree:lang(), "highlights")

    if not ok then
        problems["Neovim's highlights query for `" .. language_tree:lang() .. "` failed: " .. vim.split(tostring(query), "\n")[1]] = true

        return
    end

    if query == nil then
        problems["Neovim has no highlights query for `" .. language_tree:lang() .. "`"] = true

        return
    end

    if query.query.disable_capture ~= nil then
        keep_comments(query)
    end

    local captured, problem = pcall(function()
        for id, node in query:iter_captures(tree:root(), source) do
            if is_note(query.captures[id], node) and not is_quoted(node) then
                add_node(node, "comment")
            end
        end
    end)

    if not captured then
        problems["Neovim's highlights query for `" .. language_tree:lang() .. "` failed: " .. vim.split(tostring(problem), "\n")[1]] = true
    end

    for _, entry in ipairs(find_kinds(language_tree:lang())) do
        for _, node in entry[1]:iter_captures(tree:root(), source) do
            add_node(node, entry[2])
        end
    end
end

local function keep_outermost()
    local order = {}
    local kept = {}
    local reach = { -1, -1 }

    for index = 1, #found do
        table.insert(order, index)
    end

    table.sort(order, function(x, y)
        local first, second = found[x], found[y]

        if first[1] ~= second[1] or first[2] ~= second[2] then
            return first[1] < second[1] or (first[1] == second[1] and first[2] < second[2])
        end

        if first[3] ~= second[3] or first[4] ~= second[4] then
            return first[3] > second[3] or (first[3] == second[3] and first[4] > second[4])
        end

        return x < y
    end)

    for _, index in ipairs(order) do
        local entry = found[index]

        if reach[1] < entry[3] or (reach[1] == entry[3] and reach[2] < entry[4]) then
            table.insert(kept, entry)
            reach = { entry[3], entry[4] }
        end
    end

    return vim.tbl_map(function(e)
        return { e[1] + 1, e[3] + 1, e[2] + 1, e[5] == "comment" and vim.split(e[6], "\n")[1] or (e[6]:gsub("%s+", " ")), e[5] }
    end, kept)
end

local comments = vim.NIL

if filetype ~= "" and not vim.tbl_contains(vim.split(skipped, ",", { trimempty = true }), filetype) then
    local ok, parser = pcall(vim.treesitter.get_string_parser, source, vim.treesitter.language.get_lang(filetype) or filetype)

    if ok then
        parser:parse(true)
        parser:for_each_tree(read_tree)
        comments = keep_outermost()
    end
end

io.write(vim.json.encode({ comments = comments, problems = vim.fn.sort(vim.tbl_keys(problems)) }))
