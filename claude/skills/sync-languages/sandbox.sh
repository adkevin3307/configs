#!/bin/bash

function show_help()
{
    echo "Usage: sandbox.sh [-h | --help] OUTPUT [CONFIG]"
    echo
    echo "Start Neovim with CONFIG (default: ~/.config/nvim) in a sandbox without network,"
    echo "with Neovim's data folder behind an overlay and the listed projects read-only,"
    echo "and write what inspect.lua finds to OUTPUT"
}

function list_projects()
{
    if [[ -f $1 ]]; then
        while read -r LINE || [[ -n $LINE ]]; do
            if [[ -n $LINE ]]; then
                realpath -m "${LINE/#\~/$HOME}"
            fi
        done < "$1"
    fi
}

function check_system()
{
    if ! unshare -Urm true 2> /dev/null; then
        echo "This system lets nobody but root open a sandbox (\`unshare -Urm true\` fails), so nothing was read; Ubuntu 23.10 and later forbid it through AppArmor: ask the user how to go on" >&2

        return 1
    fi

    for FOLDER in "$INSPECT_CONFIG" "$DATA"; do
        if [[ ! -d $FOLDER ]]; then
            echo "Cannot find Neovim's folder \`$FOLDER\`: open Neovim once so it finishes its install" >&2

            return 1
        fi
    done
}

function protect_project()
{
    mount --bind "$1" "$1" && mount -o remount,bind,ro "$1"
}

function protect_projects()
{
    while read -r PROJECT; do
        if [[ -d $PROJECT ]] && ! protect_project "$PROJECT" 2> /dev/null; then
            mount -o rbind,ro=recursive "$PROJECT" "$PROJECT" || return 1
        fi
    done <<< "$INSPECT_PROJECTS"
}

function start_neovim()
{
    LOWER=$(sed 's/[\\:,]/\\&/g' <<< "$DATA")

    mount -t tmpfs tmpfs "$SCRATCH" || return 1
    mkdir -p "$SCRATCH"/{upper,work,config/nvim,state,cache,probe,tmp} || return 1
    cp -RP "$INSPECT_CONFIG/." "$SCRATCH/config/nvim" || return 1
    mount -t overlay overlay -o "lowerdir=$LOWER,upperdir=$SCRATCH/upper,workdir=$SCRATCH/work" "$DATA" || return 1
    protect_projects || return 1
    cd "$PWD" || return 1
    unset TMUX TMUX_PANE

    INSPECT_PROBE=$SCRATCH/probe XDG_CONFIG_HOME=$SCRATCH/config XDG_STATE_HOME=$SCRATCH/state XDG_CACHE_HOME=$SCRATCH/cache TMPDIR=$SCRATCH/tmp http_proxy=$NOWHERE https_proxy=$NOWHERE all_proxy=$NOWHERE nvim --headless -i NONE -n --cmd 'set modeline' '+lua dofile(vim.env.STARTER)'
}

function run_inspect()
{
    export INSPECT_OUTPUT=$(realpath "$1")
    export INSPECT_CONFIG=$(realpath -m "$2")
    export INSPECT_PROJECTS=$(list_projects "${CLAUDE_DIAGNOSTICS:-$HOME/.claude/diagnostics}/projects")
    export DATA=${XDG_DATA_HOME:-$HOME/.local/share}/nvim
    RUNTIME=${XDG_RUNTIME_DIR:-${TMPDIR:-/tmp}}

    check_system || return 1

    [[ -w $RUNTIME ]] || RUNTIME=${TMPDIR:-/tmp}
    SANDBOX=$(mktemp -d -p "$RUNTIME" claude-diagnostics.inspect.XXXXXXXX)
    export SCRATCH=$SANDBOX/scratch

    mkdir "$SCRATCH"

    setpriv --pdeathsig KILL unshare -Urmnpf --mount-proc --kill-child bash -c start_neovim < /dev/null > "$SANDBOX/nvim.log" 2>&1
    STATUS=$?

    if [[ $STATUS != 0 || ! -s $INSPECT_OUTPUT ]]; then
        cat "$SANDBOX/nvim.log" >&2
        STATUS=1
    fi

    rm -rf "$SANDBOX"

    return $STATUS
}

DIRECTORY=$(dirname "$(realpath "$0")")

export START_SCRIPT=$DIRECTORY/inspect.lua
export STARTER=$(realpath "$DIRECTORY/../../hooks/start.lua")
export NOWHERE=http://127.0.0.1:9
export -f protect_project protect_projects start_neovim

case $1 in
    -h | --help | "")
        show_help
        ;;
    *)
        run_inspect "$1" "${2:-${XDG_CONFIG_HOME:-$HOME/.config}/nvim}"
        ;;
esac
