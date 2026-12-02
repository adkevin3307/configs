return {
    {
        "aserowy/tmux.nvim",
        opts = {
            copy_sync = {
                sync_registers_keymap_put = false,
            },
            navigation = {
                enable_default_keybindings = false,
            },
            resize = {
                enable_default_keybindings = false,
            },
        },
    },
    {
        "olimorris/persisted.nvim",
        lazy = false,
        opts = {
            use_git_branch = true,
            telescope = {
                mappings = {
                    copy_session = "<A-c>",
                    change_branch = "<A-b>",
                    delete_session = "<A-d>",
                },
            },
        },
        config = function(_, opts)
            local persisted = require("persisted")

            persisted.branch = function()
                local branch = vim.fn.systemlist("git branch --show-current")[1]

                return vim.v.shell_error == 0 and branch or nil
            end

            persisted.setup(opts)

            vim.api.nvim_create_autocmd("User", {
                pattern = "PersistedSavePost",
                callback = function()
                    vim.notify("Session saved")
                end,
            })

            vim.api.nvim_create_autocmd("User", {
                pattern = "PersistedLoadPost",
                callback = function()
                    vim.notify("Session loaded")
                end,
            })
        end,
        keys = {
            { "<Leader>ss", "<CMD>Persisted save<CR>", mode = { "n" }, desc = "Save session" },
        },
    },
    {
        "gbprod/yanky.nvim",
        lazy = false,
        config = true,
        keys = {
            {
                "p",
                function()
                    if vim.env.TMUX then
                        require("tmux").sync_registers()
                    end

                    return "<Plug>(YankyPutAfter)"
                end,
                mode = { "n", "x" },
                expr = true,
                remap = true,
                desc = "Put after",
            },
            {
                "P",
                function()
                    if vim.env.TMUX then
                        require("tmux").sync_registers()
                    end

                    return "<Plug>(YankyPutBefore)"
                end,
                mode = { "n", "x" },
                expr = true,
                remap = true,
                desc = "Put before",
            },
            { "<C-p>", "<Plug>(YankyPreviousEntry)", mode = { "n" }, desc = "Yank ring prev" },
            { "<C-n>", "<Plug>(YankyNextEntry)", mode = { "n" }, desc = "Yank ring next" },
        },
    },
    {
        "lewis6991/gitsigns.nvim",
        lazy = false,
        opts = {
            signs = {
                add = { text = " │" },
                change = { text = " │" },
                delete = { text = " │" },
                topdelete = { text = " │" },
                changedelete = { text = " │" },
                untracked = { text = " │" },
            },
            signs_staged = {
                add = { text = " │" },
                change = { text = " │" },
                delete = { text = " │" },
                topdelete = { text = " │" },
                changedelete = { text = " │" },
            },
            attach_to_untracked = true,
            current_line_blame = true,
            current_line_blame_opts = {
                delay = 3000,
            },
        },
        keys = {
            { "<Leader>ga", "<CMD>Gitsigns stage_hunk<CR>", mode = { "n" }, desc = "Git hunk stage" },
            { "<Leader>gu", "<CMD>Gitsigns reset_hunk<CR>", mode = { "n" }, desc = "Git hunk reset" },
            {
                "<Leader>gn",
                function()
                    require("gitsigns").nav_hunk("next", nil, function()
                        vim.cmd("normal! zz")
                    end)
                end,
                mode = { "n" },
                desc = "Git hunk next",
            },
            {
                "<Leader>gp",
                function()
                    require("gitsigns").nav_hunk("prev", nil, function()
                        vim.cmd("normal! zz")
                    end)
                end,
                mode = { "n" },
                desc = "Git hunk prev",
            },
            { "<Leader>gg", "<CMD>Gitsigns preview_hunk<CR>", mode = { "n" }, desc = "Git hunk preview" },
            {
                "ih",
                function()
                    require("gitsigns").select_hunk()
                end,
                mode = { "o", "x" },
                desc = "Git hunk select",
            },
            { "<Leader>gl", "<CMD>Gitsigns blame_line<CR>", mode = { "n" }, desc = "Git blame line" },
            { "<Leader>gt", "<CMD>Gitsigns toggle_current_line_blame<CR>", mode = { "n" }, desc = "Git blame toggle" },
        },
    },
    {
        "niekdomi/conflict.nvim",
        lazy = false,
        opts = {
            default_mappings = {
                current = "<Leader>gxc",
                incoming = "<Leader>gxi",
                both = "<Leader>gxb",
                base = false,
                none = "<Leader>gxn",
            },
            disable_diagnostics = false,
        },
    },
    {
        "kevinhwang91/nvim-hlslens",
        lazy = false,
        dependencies = {
            "haya14busa/vim-asterisk",
        },
        config = true,
        keys = {
            { "n", "<CMD>execute('normal! ' . v:count1 . 'n')<CR><CMD>lua require('hlslens').start()<CR>", mode = { "n" }, desc = "Search next" },
            { "N", "<CMD>execute('normal! ' . v:count1 . 'N')<CR><CMD>lua require('hlslens').start()<CR>", mode = { "n" }, desc = "Search prev" },
            { "*", "<PLUG>(asterisk-z*)<CMD>lua require('hlslens').start()<CR>", mode = { "n", "x" }, desc = "Search" },
            { "#", "<PLUG>(asterisk-z#)<CMD>lua require('hlslens').start()<CR>", mode = { "n", "x" }, desc = "Search" },
            { "g*", "<PLUG>(asterisk-gz*)<CMD>lua require('hlslens').start()<CR>", mode = { "n", "x" }, desc = "Search" },
            { "g#", "<PLUG>(asterisk-gz#)<CMD>lua require('hlslens').start()<CR>", mode = { "n", "x" }, desc = "Search" },
            { "<Leader><ESC>", "<CMD>nohlsearch<CR>", mode = { "n" }, desc = "Disable highlight search" },
        },
    },
    {
        "kevinhwang91/nvim-ufo",
        lazy = false,
        dependencies = {
            "kevinhwang91/promise-async",
            "nvim-treesitter/nvim-treesitter",
            "luukvbaal/statuscol.nvim",
        },
        opts = {
            provider_selector = function()
                return { "treesitter", "indent" }
            end,
        },
        keys = {
            {
                "zR",
                function()
                    require("ufo").openAllFolds()
                end,
                mode = { "n" },
                desc = "Fold open all",
            },
            {
                "zM",
                function()
                    require("ufo").closeAllFolds()
                end,
                mode = { "n" },
                desc = "Fold close all",
            },
            {
                "zK",
                function()
                    require("ufo").peekFoldedLinesUnderCursor()
                end,
                mode = { "n" },
                desc = "Fold peek",
            },
        },
    },
    {
        "nvim-telescope/telescope.nvim",
        dependencies = {
            "nvim-lua/plenary.nvim",
            "nvim-telescope/telescope-file-browser.nvim",
            "olimorris/persisted.nvim",
            "stevearc/aerial.nvim",
            "gbprod/yanky.nvim",
            "folke/noice.nvim",
            "jemag/telescope-diff.nvim",
            "folke/todo-comments.nvim",
            "debugloop/telescope-undo.nvim",
            "linux-cultist/venv-selector.nvim",
        },
        config = function()
            local actions = require("telescope.actions")

            require("telescope").setup({
                defaults = {
                    mappings = {
                        i = {
                            ["<ESC>"] = actions.close,
                            ["<C-q>"] = actions.close,
                            ["<TAB>"] = actions.move_selection_next,
                            ["<S-TAB>"] = actions.move_selection_previous,
                            ["<C-k>"] = actions.preview_scrolling_up,
                            ["<C-j>"] = actions.preview_scrolling_down,
                            ["<C-h>"] = actions.preview_scrolling_left,
                            ["<C-l>"] = actions.preview_scrolling_right,
                            ["<C-u>"] = false,
                        },
                    },
                },
                pickers = {
                    git_status = {
                        use_file_path = true,
                    },
                    git_bcommits = {
                        use_file_path = true,
                    },
                },
                extensions = {
                    file_browser = {
                        mappings = {
                            i = {
                                ["<A-h>"] = require("telescope._extensions.file_browser.actions").toggle_hidden,
                                ["<C-h>"] = actions.preview_scrolling_left,
                            },
                        },
                    },
                    undo = {
                        mappings = {
                            i = {
                                ["<cr>"] = require("telescope-undo.actions").restore,
                            },
                        },
                    },
                },
            })

            require("telescope").load_extension("file_browser")
            require("telescope").load_extension("yank_history")
            require("telescope").load_extension("persisted")
            require("telescope").load_extension("aerial")
            require("telescope").load_extension("noice")
            require("telescope").load_extension("diff")
            require("telescope").load_extension("undo")
        end,
        keys = {
            { "<Leader>t*", "*<CMD>Telescope grep_string<CR>", mode = { "n" }, desc = "Telescope grep_string" },
            { "<Leader>tr", "<CMD>Telescope live_grep<CR>", mode = { "n" }, desc = "Telescope live_grep" },
            { "<Leader>to", "<CMD>Telescope aerial<CR>", mode = { "n" }, desc = "Telescope outline" },
            { "<Leader>tn", "<CMD>Telescope notify<CR>", mode = { "n" }, desc = "Telescope notify" },
            { "<Leader>ty", "<CMD>Telescope yank_history<CR>", mode = { "n" }, desc = "Telescope yank_history" },
            { "<Leader>tf", "<CMD>Telescope file_browser path=%:p:h select_buffer=true hidden=true no_ignore=true<CR>", mode = { "n" }, desc = "Telescope file_browser" },
            {
                "<Leader>tp",
                function()
                    require("telescope.builtin").buffers()
                end,
                mode = { "n" },
                desc = "Telescope buffers",
            },
            {
                "<Leader>td",
                function()
                    require("telescope.builtin").diagnostics({ bufnr = 0 })
                end,
                mode = { "n" },
                desc = "Telescope diagnostics",
            },
            {
                "<Leader>tc",
                function()
                    require("telescope").extensions.diff.diff_current({ hidden = true })
                end,
                mode = { "n" },
                desc = "Telescope diff_current",
            },
            { "<Leader>t\\", "<CMD>Telescope toggleterm_manager<CR>", mode = { "n" }, desc = "Telescope terminal" },
            { "<Leader>tt", "<CMD>TodoTelescope<CR>", mode = { "n" }, desc = "Telescope todo" },
            { "<Leader>tu", "<CMD>Telescope undo<CR>", mode = { "n" }, desc = "Telescope undo" },
            { "<Leader>tv", "<CMD>VenvSelect<CR>", mode = { "n" }, desc = "Telescope venv" },
            { "<Leader>sl", "<CMD>Telescope persisted<CR>", mode = { "n" }, desc = "Load session" },
            {
                "<Leader>gs",
                function()
                    require("gitsigns").setqflist(0, { use_location_list = true, open = false }, function()
                        require("telescope.builtin").loclist({ prompt_title = "Git hunks" })
                    end)
                end,
                mode = { "n" },
                desc = "Git status",
            },
            {
                "<Leader>gc",
                function()
                    if #require("conflict").get_conflicted_files() == 0 then
                        vim.notify("No conflicted files found", vim.log.levels.INFO)

                        return
                    end

                    require("telescope.builtin").find_files({ prompt_title = "Git conflicts", find_command = { "git", "diff", "--name-only", "--diff-filter=U" } })
                end,
                mode = { "n" },
                desc = "Git conflicts",
            },
            {
                "<Leader>gb",
                function()
                    require("telescope.builtin").git_bcommits()
                end,
                mode = { "n" },
                desc = "Git bcommits",
            },
            {
                "<F10>",
                function()
                    require("telescope.builtin").lsp_references()
                end,
                mode = { "n" },
                desc = "LSP references",
            },
            {
                "<F12>",
                function()
                    require("telescope.builtin").lsp_definitions()
                end,
                mode = { "n" },
                desc = "LSP definitions",
            },
        },
    },
    {
        "akinsho/toggleterm.nvim",
        opts = {
            open_mapping = "<C-\\>",
            insert_mappings = false,
            direction = "float",
            auto_scroll = false,
        },
        keys = {
            { "<C-\\>", mode = { "n" }, desc = "Toggle terminal" },
        },
    },
    {
        "ryanmsnyder/toggleterm-manager.nvim",
        lazy = true,
        dependencies = {
            "akinsho/toggleterm.nvim",
            "nvim-telescope/telescope.nvim",
        },
        config = function()
            local function create()
                vim.cmd("TermNew")
            end

            local actions = require("toggleterm-manager").actions

            require("toggleterm-manager").setup({
                mappings = {
                    i = {
                        ["<CR>"] = { action = actions.toggle_term, exit_on_action = true },
                        ["<A-c>"] = { action = create, exit_on_action = false },
                        ["<A-d>"] = { action = actions.delete_term, exit_on_action = false },
                        ["<A-r>"] = { action = actions.rename_term, exit_on_action = false },
                        ["<C-i>"] = { action = require("telescope.actions").move_selection_next, exit_on_action = false },
                    },
                },
            })
        end,
    },
    {
        "amitds1997/remote-nvim.nvim",
        dependencies = {
            "nvim-lua/plenary.nvim",
            "MunifTanjim/nui.nvim",
            "nvim-telescope/telescope.nvim",
        },
        opts = {
            client_callback = function(port, workspace_config)
                local tmux = os.getenv("TMUX")
                local name = ("editor_%s"):format(workspace_config.host or workspace_config.workspace_id)
                local client = ("%s --server localhost:%s --remote-ui"):format(vim.fn.shellescape(vim.v.progpath), port)
                local cmd = { "tmux", "new-session", "-d", "-s", ("%s_%s"):format(name, port), client }

                if tmux ~= nil and tmux ~= "" then
                    cmd = { "tmux", "new-window", "-n", name, client }
                end

                vim.fn.jobstart(cmd, {
                    detach = true,
                    on_exit = function(_, exit_code)
                        if exit_code ~= 0 then
                            vim.notify(("Failed to start remote client %s, exit code %s"):format(name, exit_code), vim.log.levels.ERROR)
                        elseif cmd[2] == "new-session" then
                            vim.notify(("Remote client started, run `tmux attach -t %s` to use it"):format(cmd[5]))
                        end
                    end,
                })
            end,
        },
        cmd = { "RemoteStart", "RemoteStop", "RemoteInfo", "RemoteCleanup", "RemoteConfigDel", "RemoteLog" },
    },
    {
        "folke/which-key.nvim",
        event = "VeryLazy",
        opts = {
            preset = "helix",
            keys = {
                scroll_up = "<C-k>",
                scroll_down = "<C-j>",
            },
            spec = {
                { "<Leader>a", group = "avante" },
                { "<Leader>g", group = "git" },
                { "<Leader>gx", group = "conflict" },
                { "<Leader>c", group = "code" },
                { "<Leader>b", group = "buffer" },
                { "<Leader>s", group = "session" },
                { "<Leader>t", group = "telescope" },
            },
        },
        keys = {
            {
                "<leader>?",
                function()
                    require("which-key").show({ loop = true })
                end,
                mode = { "n" },
                desc = "Help",
            },
        },
    },
}
