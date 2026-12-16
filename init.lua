vim.g.mapleader = " "

vim.opt.smartindent = true
vim.opt.tabstop = 4
vim.opt.shiftwidth = 4
vim.opt.expandtab = true
vim.opt.number = true
vim.opt.mouse = "a"
vim.opt.wrap = false
vim.opt.scrolloff = 3

vim.opt.writebackup = false
vim.opt.updatetime = 100
vim.opt.shortmess:append({ c = true })

vim.opt.signcolumn = "yes"
vim.opt.cursorline = true

vim.opt.foldcolumn = "1"
vim.opt.foldlevel = 99
vim.opt.foldlevelstart = 99
vim.opt.fillchars = [[eob: ,fold: ,foldopen:,foldsep: ,foldclose:]]

vim.opt.laststatus = 3
vim.opt.winborder = "rounded"

vim.opt.splitright = true
vim.opt.splitbelow = true

vim.keymap.set("i", "<C-h>", "<Left>")
vim.keymap.set("i", "<C-j>", "<Down>")
vim.keymap.set("i", "<C-k>", "<Up>")
vim.keymap.set("i", "<C-l>", "<Right>")

vim.keymap.set("t", "<ESC>", "<ESC><C-\\><C-n>")

for _, key in ipairs({ "grn", "grr", "grx", "gO", "gcc", "[b", "]b", "<C-l>" }) do
    vim.keymap.set("n", key, "")
    vim.keymap.del("n", key)
end

vim.keymap.set({ "n", "x" }, "gra", "")
vim.keymap.del({ "n", "x" }, "gra")

vim.keymap.set({ "n", "x", "o" }, "gc", "")
vim.keymap.del({ "n", "x", "o" }, "gc")

vim.api.nvim_create_autocmd("FileType", {
    pattern = "help",
    callback = function()
        if vim.bo.buftype == "help" then
            local buf = vim.api.nvim_get_current_buf()

            vim.api.nvim_win_close(0, false)

            vim.api.nvim_open_win(buf, true, {
                relative = "editor",
                width = math.floor(vim.o.columns * 0.8),
                height = math.floor(vim.o.lines * 0.8),
                col = math.floor(vim.o.columns * 0.1),
                row = math.floor(vim.o.lines * 0.1),
                style = "minimal",
            })

            vim.opt_local.winbar = ""
        end
    end,
})

local function no_paste()
    return function()
        return vim.split(vim.fn.getreg('"'), "\n")
    end
end

local function tmux_paste()
    return function()
        local out = vim.system({ "tmux", "save-buffer", "-" }, { text = true }):wait()

        return out.code == 0 and vim.split(out.stdout, "\n") or {}
    end
end

vim.opt.clipboard:append("unnamedplus")

if vim.env.TMUX then
    vim.g.clipboard = {
        name = "tmux",
        copy = {
            ["+"] = { "tmux", "load-buffer", "-w", "-" },
            ["*"] = { "tmux", "load-buffer", "-w", "-" },
        },
        paste = {
            ["+"] = tmux_paste(),
            ["*"] = tmux_paste(),
        },
    }
else
    vim.g.clipboard = {
        name = "OSC 52",
        copy = {
            ["+"] = require("vim.ui.clipboard.osc52").copy("+"),
            ["*"] = require("vim.ui.clipboard.osc52").copy("*"),
        },
        paste = {
            ["+"] = no_paste(),
            ["*"] = no_paste(),
        },
    }
end

local lazypath = vim.fn.stdpath("data") .. "/lazy/lazy.nvim"

if not vim.uv.fs_stat(lazypath) then
    vim.fn.system({ "git", "clone", "--filter=blob:none", "https://github.com/folke/lazy.nvim.git", "--branch=stable", lazypath })
end

vim.opt.rtp:prepend(lazypath)

require("lazy").setup({
    spec = {
        { import = "plugins" },
    },
    install = {
        colorscheme = { "onedark" },
    },
    ui = {
        border = "rounded",
    },
    git = {
        timeout = 600,
    },
})
