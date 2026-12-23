local start = vim.lsp.start
local util = package.loaded["lazy.core.util"]
local problems = {}

vim.lsp.start = function() end

local function report(message)
    local lines = vim.tbl_filter(function(e)
        return vim.trim(e) ~= ""
    end, vim.split(message, "\n"))

    table.insert(problems, table.concat(vim.list_slice(lines, 1, 2), " "))
end

if util ~= nil then
    local show = util.error

    util.error = function(message, ...)
        report(message)

        return show(message, ...)
    end

    for name, plugin in vim.spairs(require("lazy.core.config").plugins) do
        if not plugin._.installed then
            report(("plugin `%s` isn't installed yet"):format(name))
        end
    end
end

if vim.v.errmsg:find("^E5113") then
    report(vim.split(vim.v.errmsg, "\n")[1])
end

vim.api.nvim_create_autocmd("VimEnter", {
    once = true,
    callback = function()
        vim.schedule(function()
            pcall(vim.api.nvim_exec_autocmds, "UIEnter", {})

            local ready = vim.wait(5000, function()
                return vim.g.lazy_did_setup ~= true or vim.g.did_very_lazy == true
            end, 1)

            local ok, problem = pcall(function()
                if not ready then
                    error("Neovim's config stopped before its plugins were set up, so open Neovim once and let it finish: " .. table.concat(problems, "; "), 0)
                end

                assert(loadfile(os.getenv("START_SCRIPT")))(start, problems)
            end)

            if not ok then
                io.stderr:write("\n" .. vim.split(tostring(problem), "\n")[1] .. "\n")
                vim.cmd.cquit({ mods = { emsg_silent = true } })
            end

            vim.cmd.quitall({ bang = true, mods = { emsg_silent = true } })
        end)
    end,
})
