-- set background to transparent
vim.cmd [[
  highlight Normal guibg=none
  highlight NonText guibg=none
  highlight Normal ctermbg=none
  highlight NonText ctermbg=none
]]

-- Sync clipboard between OS and Neovim.
-- Locally nvim uses pbcopy/pbpaste on its own (Rex doesn't answer OSC 52
-- paste requests, so reading the clipboard over OSC 52 hangs and returns
-- nothing). OSC 52 is only used over SSH, where pbcopy isn't reachable.
if vim.env.SSH_TTY then
    vim.g.clipboard = {
        name = 'OSC 52',
        copy = {
            ['+'] = require('vim.ui.clipboard.osc52').copy('+'),
            ['*'] = require('vim.ui.clipboard.osc52').copy('*'),
        },
        paste = {
            ['+'] = require('vim.ui.clipboard.osc52').paste('+'),
            ['*'] = require('vim.ui.clipboard.osc52').paste('*'),
        },
    }
end

vim.opt.clipboard = "unnamedplus"
vim.schedule(function() vim.o.clipboard = 'unnamedplus' end)

-- Convert tabs to spaces
vim.opt.expandtab = true

-- Set the tab width to 4 spaces
vim.opt.tabstop = 4

-- Set the shift width (indentation) to 4 spaces
vim.opt.shiftwidth = 4

-- Set the soft tab width (for editing operations) to 4 spaces
vim.opt.softtabstop = 4

-- kikstart config

-- Leader
vim.g.mapleader = ' '
vim.g.maplocalleader = ' '

-- Make line numbers default
vim.o.number = true

-- Enable mouse mode, can be useful for resizing splits for example!
vim.o.mouse = 'a'

-- Enable break indent
vim.o.breakindent = true

-- Enable undo/redo changes even after closing and reopening a file
vim.o.undofile = true

-- Case-insensitive searching UNLESS \C or one or more capital letters in the search term
vim.o.ignorecase = true
vim.o.smartcase = true

-- Keep signcolumn on by default
vim.o.signcolumn = 'yes'

-- Decrease update time
vim.o.updatetime = 250

-- Decrease mapped sequence wait time
vim.o.timeoutlen = 300

-- Configure how new splits should be opened
vim.o.splitright = true
vim.o.splitbelow = true

-- Show which line your cursor is on
vim.o.cursorline = true

-- Minimal number of screen lines to keep above and below the cursor.
vim.o.scrolloff = 10

-- if performing an operation that would fail due to unsaved changes in the buffer (like `:q`),
vim.o.confirm = true

-- [[ Basic Keymaps ]]
--  See `:help vim.keymap.set()`

-- Clear highlights on search when pressing <Esc> in normal mode
--  See `:help hlsearch`
vim.keymap.set('n', '<Esc>', '<cmd>nohlsearch<CR>')

-- [[ Zed-like keymaps ]]
-- Rex forwards Cmd+… to nvim as <D-…> keys (see ~/.config/rex/init.lua).
local map = vim.keymap.set
local nx = { 'n', 'x' }

-- Copy / cut / paste with the system clipboard.
-- With nothing selected, Cmd+C / Cmd+X act on the whole line, like Zed.
map('x', '<D-c>', '"+y', { desc = 'Copy selection' })
map('n', '<D-c>', '"+yy', { desc = 'Copy line' })
map('i', '<D-c>', '<C-o>"+yy', { desc = 'Copy line' })
map('x', '<D-x>', '"+d', { desc = 'Cut selection' })
map('n', '<D-x>', '"+dd', { desc = 'Cut line' })
map('i', '<D-x>', '<C-o>"+dd', { desc = 'Cut line' })
map(nx, '<D-v>', '"+P', { desc = 'Paste' })
map('i', '<D-v>', '<C-r><C-o>+', { desc = 'Paste' })
map('c', '<D-v>', '<C-r>+', { desc = 'Paste' })

-- Cmd+A: select all
map(nx, '<D-a>', '<Esc>ggVG', { desc = 'Select all' })
map('i', '<D-a>', '<Esc>ggVG', { desc = 'Select all' })

-- Cmd+Left / Cmd+Right: start (first non-blank) / end of line
map('n', '<D-Left>', '^', { desc = 'Line start' })
map('x', '<D-Left>', '^', { desc = 'Line start' })
map('i', '<D-Left>', '<C-o>^', { desc = 'Line start' })
map('n', '<D-Right>', '$', { desc = 'Line end' })
map('x', '<D-Right>', 'g_', { desc = 'Line end' })
map('i', '<D-Right>', '<End>', { desc = 'Line end' })

-- Cmd+Up / Cmd+Down: start / end of document
map(nx, '<D-Up>', 'gg', { desc = 'Document start' })
map('i', '<D-Up>', '<C-Home>', { desc = 'Document start' })
map(nx, '<D-Down>', 'G', { desc = 'Document end' })
map('i', '<D-Down>', '<C-End>', { desc = 'Document end' })

-- Cmd+Shift+Left / Cmd+Shift+Right: select to start / end of line
map('n', '<S-D-Left>', 'v^', { desc = 'Select to line start' })
map('x', '<S-D-Left>', '^', { desc = 'Select to line start' })
map('i', '<S-D-Left>', '<Left><C-o>v^', { desc = 'Select to line start' })
map('n', '<S-D-Right>', 'vg_', { desc = 'Select to line end' })
map('x', '<S-D-Right>', 'g_', { desc = 'Select to line end' })
map('i', '<S-D-Right>', '<C-o>vg_', { desc = 'Select to line end' })

-- Option+Left / Option+Right: previous word start / next word end.
-- Rex may send these as Alt+arrow or as Esc-b / Esc-f, so map both.
for _, k in ipairs({ '<M-Left>', '<M-b>' }) do
  map(nx, k, 'b', { desc = 'Previous word start' })
  map('i', k, '<C-Left>', { desc = 'Previous word start' })
end
for _, k in ipairs({ '<M-Right>', '<M-f>' }) do
  map(nx, k, 'e', { desc = 'Next word end' })
  map('i', k, '<C-o>e<Right>', { desc = 'Next word end' })
end

-- r in visual mode: redo
map('x', 'r', '<Esc><C-r>', { desc = 'Redo' })


-- [[ Basic Autocommands ]]
--  See `:help lua-guide-autocommands`

-- Highlight when yanking (copying) text
--  Try it with `yap` in normal mode
--  See `:help vim.hl.on_yank()`
vim.api.nvim_create_autocmd('TextYankPost', {
  desc = 'Highlight when yanking (copying) text',
  group = vim.api.nvim_create_augroup('kickstart-highlight-yank', { clear = true }),
  callback = function() vim.hl.on_yank() end,
})



-- PLUGIN
vim.pack.add({
  'https://github.com/neovim/nvim-lspconfig',
  'https://github.com/nvim-treesitter/nvim-treesitter',
  'https://github.com/nvim-lua/plenary.nvim',
  'https://github.com/nvim-telescope/telescope.nvim',
})

vim.lsp.enable({'lua_ls'})
