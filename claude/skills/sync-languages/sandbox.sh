#!/bin/bash

function show_help()
{
    echo "Usage: sandbox.sh [-h | --help] OUTPUT [CONFIG]"
    echo
    echo "Start Neovim with CONFIG (default: ~/.config/nvim) in a sandbox without network,"
    echo "with Neovim's data folder behind an overlay and the listed projects read-only,"
    echo "or with everything read-only where the system forbids namespaces,"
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
    if unshare -Urm mount -t tmpfs tmpfs "$RUNTIME" 2> /dev/null; then
        export LAYERED=yes
    elif ! /usr/bin/python3 "$CONFINER" -- true; then
        echo "Nothing was read: ask the user how to go on" >&2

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

function mount_layers()
{
    LOWER=$(sed 's/[\\:,]/\\&/g' <<< "$DATA")

    mount -t tmpfs tmpfs "$SCRATCH" || return 1
    mkdir "$SCRATCH"/{upper,work} || return 1
    mount -t overlay overlay -o "lowerdir=$LOWER,upperdir=$SCRATCH/upper,workdir=$SCRATCH/work" "$DATA" || return 1
    protect_projects || return 1
    cd "$PWD"
}

function start_neovim()
{
    if [[ -n $LAYERED ]]; then
        mount_layers || return 1
    fi

    mkdir -p "$SCRATCH"/{config/nvim,state,cache,probe,run,tmp} || return 1
    cp -RP "$INSPECT_CONFIG/." "$SCRATCH/config/nvim" || return 1
    unset TMUX TMUX_PANE
    export INSPECT_PROBE=$SCRATCH/probe XDG_CONFIG_HOME=$SCRATCH/config XDG_STATE_HOME=$SCRATCH/state XDG_CACHE_HOME=$SCRATCH/cache XDG_RUNTIME_DIR=$SCRATCH/run TMPDIR=$SCRATCH/tmp
    export http_proxy=$NOWHERE https_proxy=$NOWHERE all_proxy=$NOWHERE

    nvim --headless -i NONE -n --cmd 'set modeline' '+lua dofile(vim.env.STARTER)'
}

function run_inspect()
{
    OUTPUT=$(realpath "$1")
    export INSPECT_CONFIG=$(realpath -m "$2")
    export INSPECT_PROJECTS=$(list_projects "${CLAUDE_DIAGNOSTICS:-$HOME/.claude/diagnostics}/projects")
    export DATA=${XDG_DATA_HOME:-$HOME/.local/share}/nvim
    RUNTIME=${XDG_RUNTIME_DIR:-${TMPDIR:-/tmp}}
    [[ -w $RUNTIME ]] || RUNTIME=${TMPDIR:-/tmp}

    check_system || return 1

    SANDBOX=$(mktemp -d -p "$RUNTIME" claude-diagnostics.inspect.XXXXXXXX)
    ENCLOSURE=(/usr/bin/python3 "$CONFINER" --offline "$SANDBOX" --)
    export SCRATCH=$SANDBOX/scratch INSPECT_OUTPUT=$SANDBOX/inspect.json

    if [[ -n $LAYERED ]]; then
        ENCLOSURE=(unshare -Urmnpf --mount-proc --kill-child)
    fi

    mkdir "$SCRATCH"

    setpriv --pdeathsig KILL "${ENCLOSURE[@]}" bash -c start_neovim < /dev/null > "$SANDBOX/nvim.log" 2>&1
    STATUS=$?

    if [[ $STATUS == 0 && -s $INSPECT_OUTPUT ]]; then
        cat "$INSPECT_OUTPUT" > "$OUTPUT"
    else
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
export -f protect_project protect_projects mount_layers start_neovim
CONFINER=$(realpath "$DIRECTORY/../../hooks/confine.py")

case $1 in
    -h | --help | "")
        show_help
        ;;
    *)
        run_inspect "$1" "${2:-${XDG_CONFIG_HOME:-$HOME/.config}/nvim}"
        ;;
esac
