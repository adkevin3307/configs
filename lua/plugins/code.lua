return {
    {
        "nvim-treesitter/nvim-treesitter",
        lazy = false,
        build = ":TSUpdate",
    },
    {
        "MeanderingProgrammer/treesitter-modules.nvim",
        dependencies = {
            "nvim-treesitter/nvim-treesitter",
        },
        opts = {
            ensure_installed = { "c", "cpp", "lua", "vim", "bash", "yaml", "regex", "vimdoc", "python", "markdown", "vue", "html", "css", "javascript", "typescript", "dockerfile", "rust", "toml" },
            auto_install = true,
            highlight = {
                enable = true,
            },
        },
    },
    {
        "mason-org/mason.nvim",
        opts = {
            ui = {
                height = 0.8,
            },
        },
        config = function(_, opts)
            require("mason").setup(opts)

            vim.api.nvim_create_autocmd("FileType", {
                pattern = "mason",
                callback = function()
                    vim.opt_local.cursorline = false
                end,
            })
        end,
    },
    {
        "neovim/nvim-lspconfig",
        lazy = false,
        config = function()
            vim.api.nvim_create_autocmd("LspAttach", {
                callback = function(ev)
                    vim.keymap.set("n", "?", vim.lsp.buf.hover, { buffer = ev.buf, desc = "LSP hover" })
                    vim.keymap.set("n", "<F2>", vim.lsp.buf.rename, { buffer = ev.buf, desc = "LSP rename" })

                    vim.keymap.set("n", "K", "", { buffer = ev.buf })
                    vim.keymap.del("n", "K", { buffer = ev.buf })
                end,
            })

            vim.diagnostic.config({
                signs = {
                    text = {
                        [vim.diagnostic.severity.ERROR] = "",
                        [vim.diagnostic.severity.WARN] = "",
                        [vim.diagnostic.severity.INFO] = "",
                        [vim.diagnostic.severity.HINT] = "",
                    },
                    linehl = {
                        [vim.diagnostic.severity.ERROR] = "",
                        [vim.diagnostic.severity.WARN] = "",
                        [vim.diagnostic.severity.INFO] = "",
                        [vim.diagnostic.severity.HINT] = "",
                    },
                    numhl = {
                        [vim.diagnostic.severity.ERROR] = "DiagnosticSignError",
                        [vim.diagnostic.severity.WARN] = "DiagnosticSignWarn",
                        [vim.diagnostic.severity.INFO] = "DiagnosticSignInfo",
                        [vim.diagnostic.severity.HINT] = "DiagnosticSignHint",
                    },
                },
            })

            vim.lsp.config("rust_analyzer", {
                settings = {
                    ["rust-analyzer"] = {
                        check = {
                            command = "clippy",
                        },
                    },
                },
            })

            vim.lsp.config("ts_ls", {
                init_options = {
                    plugins = {
                        {
                            name = "@vue/typescript-plugin",
                            location = vim.fn.stdpath("data") .. "/mason/packages/vue-language-server/node_modules/@vue/language-server",
                            languages = { "vue" },
                            configNamespace = "typescript",
                        },
                    },
                },
                filetypes = { "javascript", "javascriptreact", "typescript", "typescriptreact", "vue" },
            })

            vim.lsp.config("pyright", {
                on_init = function(client)
                    for name in pairs(client.server_capabilities) do
                        if name:match("Provider$") and name ~= "diagnosticProvider" then
                            client.server_capabilities[name] = false
                        end
                    end
                end,
            })

            vim.lsp.config("ruff", {
                init_options = {
                    settings = {
                        lint = {
                            ignore = { "I001" },
                        },
                    },
                },
            })
        end,
    },
    {
        "mason-org/mason-lspconfig.nvim",
        dependencies = {
            "mason-org/mason.nvim",
            "neovim/nvim-lspconfig",
        },
        opts = {
            ensure_installed = { "clangd", "yamlls", "jsonls", "bashls", "lua_ls", "pyright", "ruff", "ty", "ts_ls", "vue_ls", "rust_analyzer" },
            automatic_enable = {
                exclude = { "stylua" },
            },
        },
    },
    {
        "stevearc/conform.nvim",
        opts = {
            formatters_by_ft = {
                sh = { "shfmt" },
                lua = { "stylua" },
                json = { "prettier" },
                jsonc = { "prettier" },
                yaml = { "yamlfmt" },
                python = { "ruff_format" },
                c = { "clang-format" },
                cpp = { "clang-format" },
                rust = { "rustfmt" },
                vue = { "prettier" },
                css = { "prettier" },
                scss = { "prettier" },
                html = { "prettier" },
                markdown = { "prettier" },
                javascript = { "prettier" },
                javascriptreact = { "prettier" },
                typescript = { "prettier" },
                typescriptreact = { "prettier" },
                nginx = { "nginxfmt" },
                ["_"] = { "trim_whitespace", lsp_format = "first" },
                bigfile = function(buffer)
                    local formatters = require("conform").formatters_by_ft

                    return formatters[vim.filetype.match({ buf = buffer }) or ""] or formatters["_"]
                end,
            },
            formatters = {
                shfmt = {
                    prepend_args = { "-fn", "-ci", "-sr" },
                    args = function(_, ctx)
                        return vim.list_extend({ "-filename", "$FILENAME" }, vim.bo[ctx.buf].expandtab and { "-i", ctx.shiftwidth } or {})
                    end,
                },
                stylua = {
                    prepend_args = { "--column-width", "250", "--indent-type", "Spaces" },
                },
                ruff_format = {
                    prepend_args = { "--config", "line-length = 250", "--config", "format.quote-style = 'preserve'" },
                },
                prettier = {
                    prepend_args = { "--print-width", "250", "--tab-width", "4", "--vue-indent-script-and-style", "true" },
                    cwd = function(self, ctx)
                        return require("conform.formatters.prettier").cwd(self, ctx) or vim.fs.root(ctx.dirname, { ".prettierignore", ".git" })
                    end,
                },
                yamlfmt = {
                    prepend_args = { "-formatter", "retain_line_breaks_single=true" },
                },
            },
        },
        keys = {
            {
                "<F4>",
                function()
                    require("conform").format({ async = true })
                end,
                mode = { "n", "v" },
                desc = "LSP format",
            },
        },
    },
    {
        "WhoIsSethDaniel/mason-tool-installer.nvim",
        dependencies = {
            "mason-org/mason.nvim",
        },
        opts = {
            ensure_installed = { "shfmt", "stylua", "prettier", "yamlfmt", "clang-format", "nginx-config-formatter" },
        },
    },
    {
        "folke/lazydev.nvim",
        ft = "lua",
        config = true,
    },
    {
        "saghen/blink.cmp",
        dependencies = {
            "saghen/blink.lib",

            "folke/lazydev.nvim",
            "folke/noice.nvim",

            "rafamadriz/friendly-snippets",
            "Kaiser-Yang/blink-cmp-avante",
        },
        build = function()
            local cmp = require("blink.cmp")
            local native = require("blink.lib.native")

            if not cmp.build():pwait() then
                return
            end

            local root = cmp.get_repo_root()
            local library = native.library_path(root, cmp.get_library_name(), native.try_git_commit(root))
            local prefix = vim.fs.basename(native.library_path(root, cmp.get_library_name())) .. "."

            for name in vim.fs.dir(vim.fs.dirname(library)) do
                if vim.startswith(name, prefix) and name ~= vim.fs.basename(library) then
                    vim.fs.rm(vim.fs.joinpath(vim.fs.dirname(library), name))
                end
            end
        end,
        opts = {
            keymap = {
                preset = "none",
                ["<TAB>"] = {
                    function(cmp)
                        local has_words_before = function()
                            local unpack = unpack or table.unpack
                            local line, col = unpack(vim.api.nvim_win_get_cursor(0))

                            return col ~= 0 and vim.api.nvim_buf_get_lines(0, line - 1, line, true)[1]:sub(col, col):match("%s") == nil
                        end

                        if not cmp.is_visible() and has_words_before() then
                            return cmp.show()
                        end

                        return cmp.select_next()
                    end,
                    "fallback",
                },
                ["<S-TAB>"] = {
                    function(cmp)
                        local has_words_before = function()
                            local unpack = unpack or table.unpack
                            local line, col = unpack(vim.api.nvim_win_get_cursor(0))

                            return col ~= 0 and vim.api.nvim_buf_get_lines(0, line - 1, line, true)[1]:sub(col, col):match("%s") == nil
                        end

                        if not cmp.is_visible() and has_words_before() then
                            return cmp.show()
                        end

                        return cmp.select_prev()
                    end,
                    "fallback",
                },
                ["<CR>"] = { "accept", "fallback" },
                ["<C-j>"] = { "scroll_documentation_down", "scroll_signature_down", "fallback" },
                ["<C-k>"] = { "scroll_documentation_up", "scroll_signature_up", "fallback" },
                ["<C-n>"] = { "snippet_forward", "fallback" },
                ["<C-p>"] = { "snippet_backward", "fallback" },
                ["<C-space>"] = { "show", "show_documentation", "hide_documentation" },
                ["<C-e>"] = { "hide", "hide_signature", "fallback" },
            },
            completion = {
                list = {
                    selection = {
                        preselect = false,
                    },
                },
                menu = {
                    max_height = vim.o.lines + 1,
                    draw = {
                        columns = {
                            { "kind_icon" },
                            { "label", "label_description", gap = 1 },
                            { "kind" },
                            { "source_id" },
                        },
                    },
                },
                documentation = {
                    auto_show = true,
                    auto_show_delay_ms = 10,
                    window = {
                        max_height = math.floor(vim.o.lines * 0.6),
                    },
                    draw = function(opts)
                        local detail = opts.item.detail
                        local overloads = opts.item.client_name == "ty" and type(detail) == "string" and detail:match("^Overload%[(.*)%]$") or nil

                        if overloads ~= nil then
                            local function scan(text, start, callback)
                                local depth, quote = 0, nil

                                for index = start, #text do
                                    local char = text:sub(index, index)

                                    if quote ~= nil then
                                        if char == quote and text:sub(index - 1, index - 1) ~= "\\" then
                                            quote = nil
                                        end
                                    elseif char == '"' or char == "'" then
                                        quote = char
                                    else
                                        depth = depth + (char:match("[%(%[{]") and 1 or char:match("[%)%]}]") and -1 or 0)

                                        if callback(index, char, depth) then
                                            return index
                                        end
                                    end
                                end
                            end

                            local function close(text, start)
                                return scan(text, start, function(_, _, depth)
                                    return depth == 0
                                end)
                            end

                            local function split(text)
                                local parts, start = {}, 1

                                scan(text, 1, function(index, char, depth)
                                    if char == "," and depth == 0 then
                                        table.insert(parts, vim.trim(text:sub(start, index - 1)))
                                        start = index + 1
                                    end
                                end)

                                return vim.list_extend(parts, vim.trim(text:sub(start)) ~= "" and { vim.trim(text:sub(start)) } or {})
                            end

                            local ok, formatted = pcall(function()
                                local lines = {}

                                for _, signature in ipairs(split(overloads)) do
                                    local generics = signature:sub(1, 1) == "[" and signature:sub(1, close(signature, 1)) or ""
                                    local finish = close(signature, #generics + 1)
                                    local parameters = split(signature:sub(#generics + 2, finish - 1))

                                    if #parameters <= 1 then
                                        table.insert(lines, "def " .. opts.item.label .. signature .. ": ...")
                                    else
                                        table.insert(lines, "def " .. opts.item.label .. generics .. "(")

                                        for index, parameter in ipairs(parameters) do
                                            table.insert(lines, "    " .. parameter .. (index < #parameters and "," or ""))
                                        end

                                        table.insert(lines, ")" .. signature:sub(finish + 1) .. ": ...")
                                    end
                                end

                                return table.concat(lines, "\n")
                            end)

                            detail = ok and formatted or detail
                        end

                        opts.default_implementation({ detail = detail })
                    end,
                },
            },
            signature = {
                enabled = true,
                trigger = {
                    show_on_insert = true,
                    show_on_keyword = true,
                },
                window = {
                    max_height = math.floor(vim.o.lines * 0.6),
                    show_documentation = true,
                },
            },
            cmdline = {
                enabled = false,
            },
            term = {
                enabled = false,
            },
            sources = {
                default = { "lsp", "path", "buffer", "snippets" },
                per_filetype = {
                    lua = { inherit_defaults = true, "lazydev" },
                    AvanteInput = { inherit_defaults = true, "avante" },
                },
                providers = {
                    lazydev = {
                        name = "LazyDev",
                        module = "lazydev.integrations.blink",
                        score_offset = 100,
                    },
                    avante = {
                        module = "blink-cmp-avante",
                        name = "Avante",
                    },
                },
            },
        },
        config = function(_, opts)
            local cmp = require("blink.cmp")

            cmp.setup(opts)

            local function highlight()
                vim.api.nvim_set_hl(0, "BlinkCmpLabel", { bg = "none" })
                vim.api.nvim_set_hl(0, "BlinkCmpLabelDetail", { bg = "none" })
                vim.api.nvim_set_hl(0, "BlinkCmpLabelDescription", { bg = "none", fg = "#5f5f5f" })

                vim.api.nvim_set_hl(0, "BlinkCmpSource", { bg = "none", fg = "#5f5f5f" })

                vim.api.nvim_set_hl(0, "BlinkCmpMenu", { bg = "none" })
                vim.api.nvim_set_hl(0, "BlinkCmpMenuBorder", { bg = "none", fg = "#626262" })

                vim.api.nvim_set_hl(0, "BlinkCmpDoc", { bg = "none" })
                vim.api.nvim_set_hl(0, "BlinkCmpDocBorder", { bg = "none", fg = "#626262" })
                vim.api.nvim_set_hl(0, "BlinkCmpDocSeparator", { bg = "none", fg = "#626262" })

                vim.api.nvim_set_hl(0, "BlinkCmpSignatureHelp", { bg = "none" })
                vim.api.nvim_set_hl(0, "BlinkCmpSignatureHelpBorder", { bg = "none", fg = "#626262" })
            end

            highlight()

            vim.api.nvim_create_autocmd("ColorScheme", {
                pattern = "*",
                callback = highlight,
            })

            vim.api.nvim_create_autocmd("CursorMovedI", {
                pattern = "*",
                callback = function()
                    if not cmp.is_signature_visible() then
                        cmp.show_signature()
                    end
                end,
            })
        end,
    },
    {
        "rachartier/tiny-inline-diagnostic.nvim",
        lazy = false,
        config = function()
            require("tiny-inline-diagnostic").setup({
                options = {
                    show_diags_only_under_cursor = true,
                    show_source = {
                        enabled = true,
                    },
                },
            })
        end,
        keys = {
            { "<F3>", "<CMD>TinyInlineDiag toggle<CR>", mode = { "n" }, desc = "Toggle diagnostic" },
        },
    },
    {
        "RRethy/vim-illuminate",
        lazy = false,
        opts = {
            delay = 200,
            large_file_cutoff = 2000,
            large_file_overrides = {
                delay = 200,
                providers = { "lsp" },
            },
        },
        config = function(_, opts)
            require("illuminate").configure(opts)
        end,
    },
    {
        "stevearc/aerial.nvim",
        dependencies = {
            "nvim-treesitter/nvim-treesitter",
            "nvim-tree/nvim-web-devicons",
        },
        config = true,
    },
    {
        "numToStr/Comment.nvim",
        opts = {
            ignore = "^$",
            mappings = false,
        },
        keys = {
            {
                "<Leader>cc",
                function()
                    return vim.v.count == 0 and "<Plug>(comment_toggle_linewise_current)" or "<Plug>(comment_toggle_linewise_count)"
                end,
                mode = { "n" },
                expr = true,
                desc = "Comment toggle",
            },
            { "<Leader>cc", "<Plug>(comment_toggle_linewise_visual)", mode = { "x" }, desc = "Comment toggle" },
        },
    },
    {
        "folke/todo-comments.nvim",
        dependencies = {
            "nvim-lua/plenary.nvim",
        },
        opts = {
            signs = false,
            gui_style = {
                bg = "NONE",
            },
        },
    },
    {
        "linux-cultist/venv-selector.nvim",
        opts = {
            options = {
                enable_cached_venvs = false,
                cached_venv_automatic_activation = false,
                notify_user_on_venv_activation = true,
                override_notify = false,
            },
            search = {
                uv = {
                    command = "$FD /bin/python$ ~/.cache/uv/virtualenvs --full-path",
                },
            },
        },
        cmd = { "VenvSelect" },
    },
}
