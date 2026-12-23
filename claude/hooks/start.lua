local start = vim.lsp.start

vim.lsp.start = function() end

vim.api.nvim_create_autocmd("VimEnter", {
    once = true,
    callback = function()
        vim.schedule(function()
            pcall(vim.api.nvim_exec_autocmds, "UIEnter", {})
            vim.wait(5000, function()
                return vim.g.lazy_did_setup ~= true or vim.g.did_very_lazy == true
            end, 1)

            local ok, problem = pcall(function()
                assert(loadfile(os.getenv("START_SCRIPT")))(start)
            end)

            if not ok then
                io.stderr:write(vim.split(tostring(problem), "\n")[1] .. "\n")
                vim.cmd.cquit({ mods = { emsg_silent = true } })
            end

            vim.cmd.quitall({ bang = true, mods = { emsg_silent = true } })
        end)
    end,
})
