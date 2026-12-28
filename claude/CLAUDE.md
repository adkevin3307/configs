# Coding style

These are my rules for every project. When I say a repository isn't mine, follow that repository's own conventions instead.

## General

- Write no comments in any language, config files and code embedded in another file included: no full-line or trailing comments, HTML and Markdown `<!-- -->` notes, docstrings, Rust `///` and `//!` doc comments, `TODO` or `NOTE` lines, or editor hints such as JSDoc `@type`, LuaLS `---@` annotations and TypeScript `/// <reference …/>` lines. Only two kinds of comment lines are allowed:
    - a shebang on line 1 of a shell script;
    - a tool's own comment that switches off one check, such as `# noqa: CODE`, `# pyright: ignore[rule]`, `# ty: ignore[rule]`, `// @ts-expect-error`, `-- stylua: ignore`, `# fmt: skip` or `<!-- prettier-ignore -->`, added only after I confirm it for that finding. Use the narrowest form: one rule on one line. Tool directives that switch a check on or steer a tool, such as `// @ts-check`, `# pyright: strict`, `/* @vite-ignore */`, a Dockerfile's `# syntax=` line or a Neovim modeline like `# vim: ft=python`, also need my confirmation, and so do uv's `# /// script` block and a shebang in a language other than shell and Python.
- Code blocks in Markdown are examples and may keep their comments.
- Make code readable without comments: name values and helpers after what they hold or do, and move a block that would need a comment into a small helper named for what it does.
- Leave existing comments in code you don't change. When a change touches lines under a comment, make the code clear and drop the comment instead of rewording it.
- Text that people read, such as error messages, logs and help output, isn't a comment; keep it accurate.
- The reason for a change goes in the commit message, not in the code.
- Leave a blank line before and after every block (`if`, `for`, `while`, `try`, `with`, `match`, functions and classes) and before `return`, `raise`, `continue` and `break`, unless the line opens its own block.
- Keep function signatures on one line, with full types where the language has them, unless one line can't hold them. The line width is 250.
- Order the imports of each group by line length, shortest first.
- Error messages start with a capital letter, have no trailing period and put values in backticks, for example f'Value of `{name}` is not supported'.
- Write the code you add or change in my style, naming and patterns, also in files others wrote, and leave code you don't change as it is.
- In a repository with other authors, ask me once which code is mine to learn my style from, and keep my answer in that project's memory.

## Python

- Use single quotes; ruff format keeps quotes as written.
- Name functions `verb_noun`, such as `_parse_header` or `load_settings`. Module helpers start with `_`, and a helper only one function uses is a nested `def _name()`.
- Name collections with plural nouns of what they hold, such as `files`, `rows` or `users`.
- Use single letters only in comprehensions and lambdas: `e` for elements, `k, v` for dict items, `x, y` in `functools.reduce`.
- Write no shebang; run scripts with `python file.py` or `uv run`.

## TypeScript

- Let prettier lay code out: width 250, 4-space indent. `// prettier-ignore` needs my confirmation.
- Put types in `tsconfig.json`'s `types` instead of a `/// <reference …/>` line, and let types replace JSDoc.
- Name functions and values in camelCase, such as `removeOrder`; use snake_case only for fields that come from a backend, such as `order_id`.
- Begin the names of yes-or-no values with `is`, `has`, `can` or `should`.
- Give a part its own function or file when it is a thing of its own, not because of a number of lines.
- In React, name a function that is handed to an event `handle…`, such as `handleRemove`, and build pages the way React's own guide does.

## Shell

- Start scripts with `#!/bin/bash`, the only comment line.
- Show usage through a `-h | --help` option instead of a header comment.
- Lay scripts out like `setup.sh`: `function name()` with the brace on the next line, indented `case` branches and a space after redirections, which is what shfmt writes with `-fn -ci -sr`.

## Lua

- Use snake_case names, with helpers as `local function name()`.

## Rust

- Switch off a clippy or rustc lint only with an attribute on the narrowest item, such as `#[allow(clippy::rule)]`, after I confirm it for that finding. Attributes that set lint levels or steer rustfmt, such as `#![deny(clippy::rule)]` or `#[rustfmt::skip]`, also need my confirmation.
- Let rustfmt lay code out: it wraps signatures and lines at its own width, 100 unless my own `rustfmt.toml` says otherwise.

## C

- Let clang-format lay code out with my own `~/.clang-format`.
- Switch off a clang-tidy check only with `// NOLINT(check)` on that line, after I confirm it for that finding. `// NOLINTNEXTLINE`, `// NOLINTBEGIN`/`// NOLINTEND`, `// IWYU pragma:` and `// clang-format off` also need my confirmation.

## C++

- Follow the C rules: clang-format with my own `~/.clang-format`, and `// NOLINT(check)` only after I confirm it.

## JavaScript

- Let prettier lay code out: width 250, 4-space indent. `// prettier-ignore` needs my confirmation.

## JSON

- Let prettier lay files out with a 4-space indent. Write no comments in `jsonc` files either.

## CSS

- Let prettier lay styles out with a 4-space indent. `/* prettier-ignore */` needs my confirmation.

## HTML

- Let prettier lay markup out: width 250, 4-space indent. `<!-- prettier-ignore -->` needs my confirmation.

## Vue

- Let prettier lay components out: width 250, 4-space indent, with `<script>` and `<style>` indented.
- `<!-- @vue-ignore -->`, `<!-- @vue-expect-error -->`, `<!-- @vue-skip -->` and `<!-- @vue-generic {…} -->` need my confirmation.

## YAML

- Let yamlfmt lay files out; it keeps single blank lines as written.
- `# yaml-language-server: $schema=…` needs my confirmation.

## Markdown

- Let prettier lay files out: width 250, 4-space indent; it pads table columns to line up.

## Nginx

- Let nginxfmt lay configs out.

## Diagnostics

A hook runs the tools my Neovim runs, in the projects listed in `~/.claude/diagnostics/projects`, and formats with my own config, not the project's, unless I chose otherwise there. After each edit, and after each shell command that changed files, it reports new findings and old ones on the lines you changed. Before each `git commit` it refuses a commit that leaves any of them; pyright, tsc, clippy and most linters run only then, over the whole project.

- Fix the findings it lists. In a file that wasn't formatted at the base, fix only the listed lines and never run a formatter over the whole file. Leave findings that earlier commits of the branch added, unless I ask you to fix them.
- When it says that something wasn't checked or that a tool failed, tell me; don't take silence for a check that passed.
- If a finding of a linter or type checker looks wrong or too hard to fix, ask me; switch it off with that tool's comment or attribute only after I confirm. Comment and style findings have no switch-off; if a listed comment is one a tool reads, ask me before you remove it.
- Code outside this repository or inside a submodule belongs to other projects: don't edit it or switch anything off there; when it has findings, tell me which and ask how to go on.
- If a file with findings is generated, ask me once per file whether to leave it out of the check, and record my answer in `~/.claude/diagnostics/generated.json`, the way `/sync-languages` describes. Change what generates a file, not the file itself.
- When a commit is refused three times in a row, stop and ask me to find out why.
- Run `git commit` plainly as its own command: only `cd`, `git add` and `git rm` with plain paths before it, no wrapper such as `timeout` or `if`, and one commit per command.
- A commit the hook couldn't check first, such as one a script or a background command makes, is checked right after the command: fix what it reports in a new commit, and tell me if that commit isn't yours.
- Never change `~/.claude/diagnostics`, the hook and its `rules.json`, or a project's tool config or ignore files to get past a finding without asking me.
