-- Rex config, migrated from Ghostty and iTerm2.

-- cmd+k clears the terminal, as in Terminal.app, iTerm2 and Ghostty.
rex.bind("cmd+k", "com.superlogical.terminal.clear")
-- The session picker moves from cmd+k to shift+cmd+k.
rex.bind("shift+cmd+k", "session.switch")

-- ---------------------------------------------------------------------------
-- Zed-like Cmd shortcuts inside Neovim
--
-- When the focused pane is running nvim, these keys are forwarded as
-- kitty-protocol (CSI u) sequences that nvim reads as <D-…> keys
-- (see ~/.config/nvim/init.lua). Anywhere else Rex does exactly what its
-- default shortcut for that key does.
--
-- Each key is bound to a custom action rather than a Lua function, because
-- only actions can hand a client action (copy, paste, split, …) back to the
-- app with rex.client.queue.
-- ---------------------------------------------------------------------------
local terminal = "com.superlogical.terminal"

local function in_nvim()
  local p = rex.block.call(terminal, "process", {})
  local fg = type(p) == "table" and p.foreground or nil
  return fg ~= nil and fg.name == "nvim"
end

-- { key, action name, bytes sent to nvim, Rex default (action, args) }
local nvim_keys = {
  { "cmd+c",           "nvim_cmd_c",           "\27[99;9u",  "pane.copy" },
  { "cmd+x",           "nvim_cmd_x",           "\27[120;9u", nil },
  { "cmd+v",           "nvim_cmd_v",           "\27[118;9u", "pane.paste" },
  { "cmd+a",           "nvim_cmd_a",           "\27[97;9u",  "pane.select_all" },
  { "cmd+left",        "nvim_cmd_left",        "\27[1;9D",   "pane.send_key", { key = "ctrl+a" } },
  { "cmd+right",       "nvim_cmd_right",       "\27[1;9C",   "pane.send_key", { key = "ctrl+e" } },
  { "cmd+up",          "nvim_cmd_up",          "\27[1;9A",   "client.prompt.previous" },
  { "cmd+down",        "nvim_cmd_down",        "\27[1;9B",   "client.prompt.next" },
  { "shift+cmd+left",  "nvim_shift_cmd_left",  "\27[1;10D",  "pane.split.left" },
  { "shift+cmd+right", "nvim_shift_cmd_right", "\27[1;10C",  "pane.split.right" },
}

for _, k in ipairs(nvim_keys) do
  local key, name, seq, default, default_args = k[1], k[2], k[3], k[4], k[5]
  rex.action{
    name     = name,
    title    = key .. " (nvim-aware)",
    category = "Neovim",
    run      = function(ctx)
      if in_nvim() then
        rex.block.call(terminal, "write", { data = seq })
      elseif default then
        rex.client.queue(default, default_args)
      end
    end,
  }
  rex.bind(key, name)
end
